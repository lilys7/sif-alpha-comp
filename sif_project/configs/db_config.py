sharadar_api_key = "hBQpsg7yfjdY1VBY26Jc"

CONNECTION_PARAMS = {
    "database": "sif_infra",
    "user": "backtesting",
    "password": "SIF_Research_Backtesting",
    "host": "142.93.116.14",
    "port": "5431",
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
