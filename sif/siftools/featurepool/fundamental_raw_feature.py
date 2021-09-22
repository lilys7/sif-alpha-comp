from datetime import date
from typing import Dict, Iterable, List

import siftools.data_utils as du
from configs.config import Key, Value
from siftools.abstractfeature import AbstractFrameFeature


class FundamentalRaw(AbstractFrameFeature):
    """
    For now, just ports data over from the old fundamental_raw table to a set of new frame features
    """

    @property
    def names(self) -> List[str]:
        return ['calendardate', 'reportperiod', 'lastupdated', 'accoci', 'assets', 'assetsc', 'assetsnc', 'capex',
                'cashneq', 'cashnequsd', 'cor', 'consolinc', 'debt', 'debtc', 'debtnc', 'debtusd', 'deferredrev',
                'depamor', 'deposits', 'dps', 'ebit', 'ebitusd', 'eps', 'epsdil', 'epsusd', 'equity', 'equityusd',
                'fxusd', 'gp', 'intangibles', 'intexp', 'inventory', 'investments', 'investmentsc', 'investmentsnc',
                'liabilities', 'liabilitiesc', 'liabilitiesnc', 'ncf', 'ncfbus', 'ncfcommon', 'ncfdebt', 'ncfdiv',
                'ncff', 'ncfi', 'ncfinv', 'ncfo', 'ncfx', 'netinc', 'netinccmn', 'netinccmnusd', 'netincdis',
                'netincnci', 'opex', 'opinc', 'payables', 'ppnenet', 'prefdivis', 'price', 'receivables', 'retearn',
                'revenue', 'revenueusd', 'rnd', 'sbcomp', 'sgna', 'sharefactor', 'sharesbas', 'shareswa',
                'shareswadil', 'taxassets', 'taxexp', 'taxliabilities']

    @property
    def types(self) -> List[type]:
        return [date, date, date] + [float for _ in self.names[3:]]

    @property
    def names_to_index(self) -> Dict[str, int]:
        return {col: self.names.index(col) for col in self.names}

    def generate_data(self, key: Key) -> Dict[str, Value]:
        permaticker, day = key
        ticker = du.permaticker_to_ticker(permaticker)
        query = f"SELECT {','.join(self.names)} FROM fundamental_raw WHERE dimension='ARQ' " \
            f"AND datekey=%s AND ticker='{ticker}'"
        cols, results = du.execute_query(query, (day,))
        if len(results):
            return {col: results[0][self.names_to_index[col]] for col in self.names}
        else:
            return {col: None for col in self.names}

    def generate_chunk(self, keys: Iterable[Key]) -> Dict[Key, Dict[str, Value]]:
        or_groups = []
        ticker_date_to_key = {}
        tickers = du.permatickers_to_tickers([p for p, _ in keys])
        for permaticker, day in keys:
            ticker = tickers[permaticker]
            ticker_date_to_key[(ticker, day)] = (permaticker, day)
            or_groups.append(
                f"datekey=%s AND ticker='{ticker}'")
        query = f"SELECT * FROM fundamental_raw WHERE dimension='ARQ' AND ({' OR '.join(or_groups)})"
        cols, data = du.execute_query(query, (day for _, day in keys))

        day_i = cols.index('datekey')
        ticker_i = cols.index('ticker')
        out_dict = {}
        for row in data:
            key = ticker_date_to_key[(row[ticker_i], row[day_i])]
            out_dict[key] = {col: row[self.names_to_index[col]] for col in self.names}

        # Null out any keys for which we have no data
        for key in set(keys) - out_dict.keys():
            out_dict[key] = {col: None for col in self.names}

        return out_dict
