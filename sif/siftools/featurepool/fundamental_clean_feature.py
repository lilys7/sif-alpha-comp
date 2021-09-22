from copy import deepcopy
from typing import Dict, Iterable, List, Set, Tuple

import fundamental_raw_feature
import pandas as pd
from configs.config import Key, Value
from siftools.abstractfeature import AbstractFeature, AbstractFrameFeature

import sif.siftools.data_utils as du

USD_COLS = {'ebitdausd', 'ev', 'debtusd', 'cashnequsd', 'dps', 'marketcap', 'sps', 'equityusd', 'ebitusd',
            'price', 'epsusd', 'netinccmnusd', 'revenueusd'}


def convert_database_to_df(cols: List[str], response: List[Tuple]) -> List[pd.DataFrame]:
    """
    Converts data taken from the database to a DataFrame.
    Args:
        cols: List of column names
        response: List of tuples, with each corresponding to a table row sorted by reportperiod descending.

    Returns:
        List of dataframes, with each corresponding to a single fiscal quarter and indexed by permaticker.
    """
    df_format = {}
    for i in cols:
        df_format[i] = []

    cal_index = cols.index(du.DATE_COL)
    permaticker_index = cols.index(du.PERMATICKER_COL)
    # Go through and group the data by quarter
    data = []
    curr_report_period = response[0][cal_index]
    period_data = deepcopy(df_format)
    included_tickers = []
    for d in response:
        if d[cal_index] != curr_report_period:
            # We're moving on to a new fiscal quarter
            data.append(pd.DataFrame(
                period_data).set_index(du.PERMATICKER_COL))
            period_data = deepcopy(df_format)
            curr_report_period = d[cal_index]
            included_tickers = []
        # Make sure this isn't a duplicate entry
        # TODO(b/58): Check if we should handle duplicates differently.
        # See https://gitlab.com/sif_quant_team/sif/-/issues/58 for more information.
        if d[permaticker_index] not in included_tickers:
            included_tickers.append(d[permaticker_index])
            for i in range(0, len(cols)):
                period_data[cols[i]].append(d[i])
    data.append(pd.DataFrame(period_data).set_index(du.PERMATICKER_COL))
    return data


def convert_to_usd(df: pd.DataFrame):
    """
    Converts factors in df to usd by dividing by fxusd.
    Args:
        df: Dataframe with statement information.
    """
    fx = df['fxusd'].copy(deep=True)
    non_usd_cols = list(set(df.select_dtypes('number').columns) - USD_COLS)
    df[non_usd_cols] = df[non_usd_cols] / fx


def calculate_all_factors(data: List[pd.DataFrame], rolling_period=4):
    """
    Calculates all factors from the given data.
    Args:
        data: List of dataframes, each corresponding to a single period (fiscal quarter) and indexed by ticker.
        rolling_period: Number of quarters to calculate average factors with. Default is 4 (full year).
    """
    for i in range(0, len(data)):
        quarter = data[i]
        tickers = set(quarter.index)
        convert_to_usd(quarter)
        quarter.eval(
            "invcap = debt + assets - intangibles - cashneq - liabilitiesc", inplace=True)
        # Calculate average factors
        if i < rolling_period:
            data_subset = data[0:i]
        else:
            data_subset = data[i - rolling_period + 1:i]
        quarter.loc[:, 'equityavg'] = quarter['equity'].copy()
        quarter.loc[:, 'assetsavg'] = quarter['assets'].copy()
        quarter.loc[:, 'invcapavg'] = quarter['invcap'].copy()
        # Get the number of times the tickers are present in the given subset so we average correctly.
        # To start everything in this quarter appears once.
        ticker_frequency = pd.Series(index=quarter.index, dtype=int) + 1
        for q in data_subset:
            # Only want to index tickers in q that are also in quarter.
            shared_tickers = tickers.intersection(set(q.index))
            quarter.loc[:, 'equityavg'] = quarter['equityavg'].add(
                q.loc[shared_tickers, 'equity'], fill_value=0)
            quarter.loc[:, 'assetsavg'] = quarter['assetsavg'].add(
                q.loc[shared_tickers, 'assets'], fill_value=0)
            quarter.loc[:, 'invcapavg'] = quarter['invcapavg'].add(
                q.loc[shared_tickers, 'invcap'], fill_value=0)
            ticker_frequency += ticker_frequency.index.isin(q.index)
        quarter.loc[:, 'equityavg'] = quarter.loc[:,
                                                  'equityavg'] / ticker_frequency
        quarter.loc[:, 'assetsavg'] = quarter.loc[:,
                                                  'assetsavg'] / ticker_frequency
        quarter.loc[:, 'invcapavg'] = quarter.loc[:,
                                                  'invcapavg'] / ticker_frequency

        # Calculate rest of factors
        quarter.eval("ebt = taxexp + netinc", inplace=True)
        quarter.eval("ebitda = ebt + depamor", inplace=True)
        quarter.eval("ebitdausd = ebitda", inplace=True)
        quarter.eval(
            "marketcap = price * sharefactor * sharesbas", inplace=True)
        quarter.eval("ev = marketcap + debtusd - cashnequsd", inplace=True)
        quarter.eval("tangibles = assets - intangibles", inplace=True)
        quarter.eval("roe = netinccmn / equityavg", inplace=True)
        quarter.eval("roa = netinccmn / assetsavg", inplace=True)
        quarter.eval("fcf = ncfo - capex", inplace=True)
        quarter.eval("roic = ebit / invcapavg", inplace=True)
        quarter.eval("grossmargin = gp / revenue", inplace=True)
        quarter.eval("netmargin = netinccmn / revenue", inplace=True)
        quarter.eval("ebitdamargin = ebitda / revenue", inplace=True)
        quarter.eval("ros = ebit / revenue", inplace=True)
        quarter.eval("assetturnover = revenue / assetsavg", inplace=True)
        quarter.eval("payoutratio = dps / epsusd", inplace=True)
        quarter.eval("evebitda = ev / ebitdausd", inplace=True)
        quarter.eval("evebit = ev / ebitusd", inplace=True)
        quarter.eval("pe = marketcap / netinccmnusd", inplace=True)
        quarter.eval("pe1 = price / epsusd", inplace=True)
        quarter.eval("sps = sharefactor * revenueusd / shareswa", inplace=True)
        quarter.eval("ps1 = price / sps", inplace=True)
        quarter.eval("ps = marketcap / revenueusd", inplace=True)
        quarter.eval("pb = marketcap / equityusd", inplace=True)
        quarter.eval("de = liabilities / equity", inplace=True)
        quarter.eval("divyield = dps / price", inplace=True)
        quarter.eval("currentratio = assetsc / liabilitiesc", inplace=True)
        quarter.eval("workingcapital = assetsc - liabilitiesc", inplace=True)
        quarter.eval("fcfps = fcf / (shareswa * sharefactor)", inplace=True)
        quarter.eval("bvps = sharefactor * equity / shareswa", inplace=True)
        quarter.eval(
            "tbvps = sharefactor * tangibles / shareswa", inplace=True)


class FundamentalClean(AbstractFrameFeature):
    """
    Processes data from Quandl to calculate our own basic fundamental metrics.
    """

    @property
    def names(self) -> List[str]:
        return ['invcap', 'equityavg', 'assetsavg', 'invcapavg', 'ebt', 'ebitda', 'ebitdausd', 'marketcap', 'ev',
                'tangibles', 'roe', 'roa', 'fcf', 'roic', 'grossmargin', 'netmargin', 'ebitdamargin', 'ros',
                'assetturnover', 'payoutratio', 'evebitda', 'evebit', 'pe', 'pe1', 'sps', 'ps1', 'ps', 'pb', 'de',
                'divyield', 'currentratio', 'workingcapital', 'fcfps', 'bvps', 'tbvps']

    @property
    def types(self) -> List[type]:
        return [float for _ in self.names]

    @property
    def feature_dependencies(self) -> Set['AbstractFeature']:
        return {fundamental_raw_feature.FundamentalRaw()}

    def generate_data(self, key: Key) -> Dict[str, Value]:
        permaticker, day = key
        # Get the data for the last four quarters, if available.
        query = f"SELECT * FROM {du.DataType.FRAME.table} WHERE {du.PERMATICKER_COL}=%s AND {du.DATE_COL} <= %s" \
                f"ORDER BY {du.DATE_COL} DESC LIMIT 4"
        cols, results = du.execute_query(query, (permaticker, day))

        if len(results):
            # We expect data to be provided in ascending order, so reverse.
            results.reverse()
            data = convert_database_to_df(cols, results)
            calculate_all_factors(data)
            # Only return the most recent quarter.
            data = data[-1]
            return {col: data[permaticker][col] for col in self.names}

        return {col: None for col in self.names}

    def generate_chunk(self, keys: Iterable[Key]) -> Dict[Key, Dict[str, Value]]:
        queries = []
        for permaticker, day in keys:
            # To calculate rolling averages, we need data for the preceding 4 quarters, but since this is a bulk
            # operation, we'll just retrieve all the data from before this date since limiting to 4 quarters would
            # entail lots of database calls.
            queries.append(
                f"{du.PERMATICKER_COL}={permaticker} AND {du.DATE_COL} <= %s")

        query = f"SELECT * FROM {du.DataType.FRAME.table} WHERE {' OR '.join(queries)} " \
                f"ORDER BY {du.DATE_COL} ASC"
        cols, results = du.execute_query(query, (day for _, day in keys))

        out_dict = {}
        if len(results):
            data = convert_database_to_df(cols, results)
            calculate_all_factors(data)
            dates = [d.iloc[0].date for d in data]
            for key in keys:
                permaticker, day = key
                quarter = data[dates.index(day)]
                out_dict[key] = {col: quarter[permaticker][col]
                                 for col in self.names}

        # Null out any keys for which we have no data
        empty_entry = {col: None for col in self.names}
        for key in set(keys) - out_dict.keys():
            out_dict[key] = empty_entry.copy()

        return out_dict
