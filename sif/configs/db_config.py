import os

# Maps portfolio ID to public and secret API keys
portfolio_alpaca_api_keys = {
    1: {
        'public': 'PKAURHAV5BFYUQY5UMF6D5WVNL',
        'secret': 'eaUGoTSgUHVVcBMyGV17tqAM82LN3R31PGXDtQMb2hj'
    },
    2: {
        'public': '',
        'secret': ''
    }
}

sharadar_api_key = os.environ.get("QUANDLKEY", "VvF64esGKS-rCotVUGoz")

CONNECTION_PARAMS = {
    "database": os.environ.get("SIFDB", "sif_infra"),
    "user": os.environ.get("SIFUSER", "backtesting"),
    "password": os.environ.get("SIFSECRET", "SIF_Research_Backtesting"),
    "host": os.environ.get("SIFHOST", "142.93.116.14"),
    "port": os.environ.get("SIFPORT", "5431"),
}

# DB info used by update_table
table_info = {
    "sf1": {
        # 'table_name': 'quandl_sharadar_core_us_fundamentals_sf1',
        "table_name": "fundamental_raw",
        "quandl_api_name": "SHARADAR/SF1",
        "columns": [
            "ticker", "dimension", "calendardate", "datekey", "reportperiod", "lastupdated", "accoci", "assets",
            "assetsavg", "assetsc", "assetsnc", "assetturnover", "bvps", "capex", "cashneq", "cashnequsd", "cor",
            "consolinc", "currentratio", "de", "debt", "debtc", "debtnc", "debtusd", "deferredrev", "depamor",
            "deposits", "divyield", "dps", "ebit", "ebitda", "ebitdamargin", "ebitdausd", "ebitusd", "ebt", "eps",
            "epsdil", "epsusd", "equity", "equityavg", "equityusd", "ev", "evebit", "evebitda", "fcf", "fcfps", "fxusd",
            "gp", "grossmargin", "intangibles", "intexp", "invcap", "invcapavg", "inventory", "investments",
            "investmentsc", "investmentsnc", "liabilities", "liabilitiesc", "liabilitiesnc", "marketcap", "ncf",
            "ncfbus", "ncfcommon", "ncfdebt", "ncfdiv", "ncff", "ncfi", "ncfinv", "ncfo", "ncfx", "netinc", "netinccmn",
            "netinccmnusd", "netincdis", "netincnci", "netmargin", "opex", "opinc", "payables", "payoutratio", "pb",
            "pe", "pe1", "ppnenet", "prefdivis", "price", "ps", "ps1", "receivables", "retearn", "revenue",
            "revenueusd", "rnd", "roa", "roe", "roic", "ros", "sbcomp", "sgna", "sharefactor", "sharesbas", "shareswa",
            "shareswadil", "sps", "tangibles", "taxassets", "taxexp", "taxliabilities", "tbvps", "workingcapital"
        ],
        "prime_keys": ["ticker", "dimension", "datekey", "reportperiod"]
    },
    "tickers": {
        "table_name": "metadata",
        "quandl_api_name": "SHARADAR/TICKERS",
        "columns": [
            '"table"', "permaticker", "ticker", "name", "exchange", "isdelisted", "category", "cusips", "siccode",
            "sicsector", "sicindustry", "famasector", "famaindustry", "sector", "industry", "scalemarketcap",
            "scalerevenue", "relatedtickers", "currency", "location", "lastupdated", "firstadded", "firstpricedate",
            "lastpricedate", "firstquarter", "lastquarter", "secfilings", "companysite"
        ],
        "prime_keys": ['"table"', "permaticker", "ticker"]
    },
    "sep": {
        "table_name": "equity_raw",
        "quandl_api_name": "SHARADAR/SEP",
        "columns": [
            "ticker", "date", "open", "high", "low", "close", "volume", "dividends", "closeunadj", "lastupdated"
        ],
        "prime_keys": ["ticker", "date"]
    },
    "fundamental_clean": {
        "table_name": "fundamental_clean",
        "columns": [
            "ticker", "dimension", "calendardate", "datekey", "reportperiod", "lastupdated", "accoci", "assets",
            "assetsavg", "assetsc", "assetsnc", "assetturnover", "bvps", "capex", "cashneq", "cashnequsd", "cor",
            "consolinc", "currentratio", "de", "debt", "debtc", "debtnc", "debtusd", "deferredrev", "depamor",
            "deposits", "divyield", "dps", "ebit", "ebitda", "ebitdamargin", "ebitdausd", "ebitusd", "ebt", "eps",
            "epsdil", "epsusd", "equity", "equityavg", "equityusd", "ev", "evebit", "evebitda", "fcf", "fcfps", "fxusd",
            "gp", "grossmargin", "intangibles", "intexp", "invcap", "invcapavg", "inventory", "investments",
            "investmentsc", "investmentsnc", "liabilities", "liabilitiesc", "liabilitiesnc", "marketcap", "ncf",
            "ncfbus", "ncfcommon", "ncfdebt", "ncfdiv", "ncff", "ncfi", "ncfinv", "ncfo", "ncfx", "netinc", "netinccmn",
            "netinccmnusd", "netincdis", "netincnci", "netmargin", "opex", "opinc", "payables", "payoutratio", "pb",
            "pe", "pe1", "ppnenet", "prefdivis", "price", "ps", "ps1", "receivables", "retearn", "revenue",
            "revenueusd", "rnd", "roa", "roe", "roic", "ros", "sbcomp", "sgna", "sharefactor", "sharesbas", "shareswa",
            "shareswadil", "sps", "tangibles", "taxassets", "taxexp", "taxliabilities", "tbvps", "workingcapital"
        ],
        "prime_keys": ["ticker", "datekey", "reportperiod"]
    }

}

PERMA_INFO = ('ticker', 'first_date', 'last_date', 'exchange')
DATE_INFO = ('is_trading',)

FR, TI, SER = TYPES = ('frame', 'ticker', 'series')
FR_TABLE, TI_TABLE, SER_TABLE = TABLES = ('frame_data', 'ticker_data', 'series_data')
FEATURE_TABLE = 'feature_meta'
TABLE_META = 'table_meta'
DATE_COL = "date"
PERMATICKER_COL = "permaticker"

TABLE_INFO = {
    'fundamental_raw':
        {
            'factors':
                {
                    'revenue', 'cor', 'sgna', 'rnd', 'opex', 'intexp', 'taxexp', 'netincdis', 'consolinc', 'netincnci',
                    'netinc', 'prefdivis', 'netinccmn', 'eps', 'epsdil', 'shareswa', 'shareswadil', 'capex', 'ncfbus',
                    'ncfinv', 'ncff', 'ncfdebt', 'ncfcommon', 'ncfdiv', 'ncfi', 'ncfo', 'ncfx', 'ncf', 'sbcomp',
                    'depamor', 'assets', 'cashneq', 'investments', 'investmentsc', 'investmentsnc', 'deferredrev',
                    'deposits', 'ppnenet', 'inventory', 'taxassets', 'receivables', 'payables', 'intangibles',
                    'liabilities', 'equity', 'retearn', 'accoci', 'assetsc', 'assetsnc', 'liabilitiesc',
                    'liabilitiesnc', 'taxliabilities', 'debt', 'debtc', 'debtnc', 'ebt', 'ebit', 'ebitda', 'fxusd',
                    'equityusd', 'epsusd', 'revenueusd', 'netinccmnusd', 'cashnequsd', 'debtusd', 'ebitusd',
                    'ebitdausd', 'sharesbas', 'dps', 'sharefactor', 'marketcap', 'ev', 'invcap', 'equityavg',
                    'assetsavg', 'invcapavg', 'tangibles', 'roe', 'roa', 'fcf', 'roic', 'gp', 'opinc', 'grossmargin',
                    'netmargin', 'ebitdamargin', 'ros', 'assetturnover', 'payoutratio', 'evebitda', 'evebit', 'pe',
                    'pe1', 'sps', 'ps1', 'ps', 'pb', 'de', 'divyield', 'currentratio', 'workingcapital', 'fcfps',
                    'bvps', 'tbvps', 'price'
                },
            'data_type': 'frame',
            'date_col': 'datekey',
            'custom_load': None,
            'kwargs_map':
                {
                    'factors': 'attributes', 'start_date': 'start_date', 'end_date': 'end_date', 'tickers': 'tickers'
                }
        },
    'equity_raw':
        {
            'factors': {'open', 'high', 'low', 'close', 'volume', 'dividends', 'closeunadj'},
            'data_type': 'frame',
            'date_col': 'date',
            'custom_load': None,
            'kwargs_map': None
        },
    'metadata':
        {
            'factors':
                {
                    'name', 'exchange', 'isdelisted', 'category', 'cusips', 'siccode', 'sicsector', 'sicindustry',
                    'famasector', 'famaindustry', 'sector', 'industry', 'scalemarketcap', 'scalerevenue',
                    'relatedtickers', 'currency', 'location', 'secfilings', 'companysite'
                },
            'data_type': 'ticker',
            'date_col': None,
            'custom_load': None,
            'kwargs_map': None
        },
    'fund_prices':
        {
            'factors': {
                'fund_open', 'fund_high', 'fund_low', 'fund_close', 'fund_volume', 'fund_dividends', 'fund_closeunadj'
            },
            'data_type': 'frame',
            'date_col': 'date',
            'custom_load': None,
            'kwargs_map': None
        }
}

CUSTOM_KWARGS = ('factors', 'start_date', 'end_date', 'tickers')

ALL_FACTORS = set()
NUM_FACTORS = 0
FACTOR_TYPES = {}
for table in TABLE_INFO.values():
    FACTOR_TYPES.update({factor: table['data_type'] for factor in table['factors']})
    ALL_FACTORS = ALL_FACTORS.union(table['factors'])
    NUM_FACTORS += len(table['factors'])

assert len(ALL_FACTORS) == NUM_FACTORS
