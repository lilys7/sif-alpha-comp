import datetime
from typing import Dict, List, Tuple, Union

import pandas as pd

table_columns = {'fundamental': ['ticker', 'dimension', 'calendardate', 'datekey', 'reportperiod',
                                 'lastupdated', 'accoci', 'assets', 'assetsavg', 'assetsc',
                                 'assetsnc', 'assetturnover', 'bvps', 'capex', 'cashneq',
                                 'cashnequsd', 'cor', 'consolinc', 'currentratio', 'de', 'debt',
                                 'debtc', 'debtnc', 'debtusd', 'deferredrev', 'depamor', 'deposits',
                                 'divyield', 'dps', 'ebit', 'ebitda', 'ebitdamargin', 'ebitdausd',
                                 'ebitusd', 'ebt', 'eps', 'epsdil', 'epsusd', 'equity', 'equityavg',
                                 'equityusd', 'ev', 'evebit', 'evebitda', 'fcf', 'fcfps', 'fxusd',
                                 'gp', 'grossmargin', 'intangibles', 'intexp', 'invcap',
                                 'invcapavg', 'inventory', 'investments', 'investmentsc',
                                 'investmentsnc', 'liabilities', 'liabilitiesc', 'liabilitiesnc',
                                 'marketcap', 'ncf', 'ncfbus', 'ncfcommon', 'ncfdebt', 'ncfdiv',
                                 'ncff', 'ncfi', 'ncfinv', 'ncfo', 'ncfx', 'netinc', 'netinccmn',
                                 'netinccmnusd', 'netincdis', 'netincnci', 'netmargin', 'opex',
                                 'opinc', 'payables', 'payoutratio', 'pb', 'pe', 'pe1', 'ppnenet',
                                 'prefdivis', 'price', 'ps', 'ps1', 'receivables', 'retearn',
                                 'revenue', 'revenueusd', 'rnd', 'roa', 'roe', 'roic', 'ros',
                                 'sbcomp', 'sgna', 'sharefactor', 'sharesbas', 'shareswa',
                                 'shareswadil', 'sps', 'tangibles', 'taxassets', 'taxexp',
                                 'taxliabilities', 'tbvps', 'workingcapital'],
                 'equity': ['ticker', 'date', 'open', 'high', 'low', 'close', 'volume', 'dividends',
                            'closeunadj', 'lastupdated'],
                 'metadata': ['table', 'permaticker', 'ticker', 'name', 'exchange', 'isdelisted',
                              'category', 'cusips',  'siccode', 'sicsector', 'sicindustry',
                              'famasector', 'famaindustry', 'sector', 'industry', 'scalemarketcap',
                              'scalerevenue', 'relatedtickers', 'currency', 'location',
                              'lastupdated', 'firstadded', 'firstpricedate', 'lastpricedate',
                              'firstquarter', 'lastquarter', 'secfilings', 'companysite']
                 }

all_factors = set(
    table_columns['fundamental'] + table_columns['equity'] + table_columns['metadata']
)

settings = {'start_date': datetime.datetime(day=1, month=1, year=2007),
            'end_date': datetime.datetime(day=1, month=1, year=2017),
            'universe_rebalance_dates': [(1, 1), (4, 1), (7, 1), (10, 1)],  # (Month, Day)
            'universe_size': 3000,
            'max_lookback': 1000,
            'factors': ['accoci', 'assets', 'assetsavg', 'assetsc', 'assetsnc', 'assetturnover',
                        'bvps', 'capex', 'cashneq', 'cashnequsd', 'category', 'close', 'closeunadj',
                        'companysite', 'consolinc', 'cor', 'currency', 'currentratio', 'cusips',
                        'de', 'debt', 'debtc', 'debtnc', 'debtusd', 'deferredrev', 'depamor',
                        'deposits', 'dividends', 'divyield', 'dps', 'ebit', 'ebitda',
                        'ebitdamargin', 'ebitdausd', 'ebitusd', 'ebt', 'eps', 'epsdil', 'epsusd',
                        'equity', 'equityavg', 'equityusd', 'ev', 'evebit', 'evebitda', 'exchange',
                        'famaindustry', 'famasector', 'fcf', 'fcfps', 'fxusd',  'gp', 'grossmargin',
                        'high', 'industry', 'intangibles', 'intexp', 'invcap', 'invcapavg',
                        'inventory', 'investments', 'investmentsc', 'investmentsnc', 'liabilities',
                        'liabilitiesc', 'liabilitiesnc', 'location', 'low', 'marketcap', 'name',
                        'ncf', 'ncfbus', 'ncfcommon', 'ncfdebt', 'ncfdiv', 'ncff', 'ncfi', 'ncfinv',
                        'ncfo', 'ncfx', 'netinc', 'netinccmn', 'netinccmnusd', 'netincdis',
                        'netincnci', 'netmargin', 'open', 'opex', 'opinc', 'payables',
                        'payoutratio', 'pb', 'pe', 'pe1', 'permaticker', 'ppnenet', 'prefdivis',
                        'price', 'ps', 'ps1', 'receivables', 'relatedtickers', 'retearn', 'revenue',
                        'revenueusd', 'rnd', 'roa', 'roe',  'roic', 'ros', 'sbcomp',
                        'scalemarketcap', 'scalerevenue', 'sector', 'sgna', 'sharefactor',
                        'sharesbas', 'shareswa', 'shareswadil', 'siccode', 'sicindustry',
                        'sicsector', 'sps', 'tangibles', 'taxassets', 'taxexp', 'taxliabilities',
                        'tbvps', 'volume', 'workingcapital']
            }


# SIF Data Types
Date = Union[datetime.datetime, datetime.date]
DataStruct = Dict[str, Union[pd.Series, pd.DataFrame]]
SBT_RESULT = Tuple[pd.Series, pd.DataFrame]  # Single backtester result
MBT_RESULT = Tuple[pd.DataFrame, List[pd.DataFrame]]  # Multiple backtester result

Value = Union[int, float, bool, str]  # Possible abstract feature values
Key = Union[int, Date, Tuple[int, Date]]  # Primary key data structure for abstract feature database
