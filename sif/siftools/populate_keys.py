"""
Scrapes SIF's database to add keys to feature pool.
"""

from datetime import timedelta

import pandas as pd
import quandl

from sif.siftools.data_utils import execute_query

quandl.ApiConfig.api_key = 'hBQpsg7yfjdY1VBY26Jc'

ticker_data = quandl.get_table('SHARADAR/TICKERS', paginate=True)
ticker_data = ticker_data[
    ['ticker', 'exchange', 'firstpricedate', 'lastpricedate']
].dropna().reset_index(drop=True).drop_duplicates()
ticker_data = ticker_data[ticker_data['exchange'] != 'INDEX']
ticker_data.columns = ['ticker', 'exchange', 'first_date', 'last_date']
ticker_data['first_date'] = pd.to_datetime(ticker_data['first_date']).dt.date
ticker_data['last_date'] = pd.to_datetime(ticker_data['last_date']).dt.date
ticker_data = ticker_data.to_dict(orient='records')

query = "SELECT DISTINCT date from equity_raw"
cols, response = execute_query(query)
trading_days = [row[0] for row in response]
date_data = {day: {'is_trading': True} for day in trading_days}

first_day, last_day = min(trading_days), max(trading_days)
for offset in range((last_day - first_day).days + 1):
    day = first_day + timedelta(days=offset)
    if day not in trading_days:
        date_data[day] = {'is_trading': False}
