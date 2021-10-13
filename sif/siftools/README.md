# SIFTools: Processing data, computing features, and backtesting strategies

## What is it?

**SIFTools** is the core of the **sif** package. This subpackage provides researchers with the ability to easily ingest data 
quickly compute complex features that can be backtested using the class-based signal construction system. This framework
provides a natural environment for researching, testing, and tuning systematic trading strategies by employing a syntax
that mimics typical mathematical operations, and utilizes the built-in python syntax. Through this system we are able to
provide researchers with innumerable tools for researching by continuously expanding the supported operations for 
strategies. Further, the class structure gives the researcher complete freedom to build their own tools on top of
what is already supported, and utilize class properties such as parent methods, attributes, etc.

## Motivation

Eliminate the low level complexity of implementing systematic, or algorithmic, trading strategies by providing researchers
with the tools to quickly test ideas and get immediate feedback to further investigate possible strategies. While the 
researcher focuses on exploring novel ideas and formulating viable strategies, **SIFTools** responsibility is to allow
the researcher to go from idea to implementation very easily.

## Main Features

**SIFTools** is currently divided into 4 main subpackages:
* **metrics** - Portfolio performance analysis toolkit
* **operators** - Premade operations for safe computation of features styled for inline usage
* **abstractalpha** - Base class that frameworks the alpha strategy design and provides helper functionality
* **backtesters** - Object API for backtesting alpha strategies. Currently focuses on two API strategies, the first 
  (Full) loads all necessary data at initialization which is memory expensive, but extremely fast at backtesting. The 
  second (Chunked) loads the data incrementally while running the backtest, this allows the system to save on memory but
  the individual backtest runs are interrupted with multiple API calls. Each API supports a `Single` and 
  `MultipleBacktester` which allows you to backtest a *single* alpha or a list of *multiple* alphas respectively.
* **abstractfeature** - Base class that abstracts an API-like framework for feature engineering
* **data_utils** - Implements functionality that supports the abstractfeature framework by creating an all-in-one API
  for selecting data from the feature pool, with support for filtering. This module also provides other utilities that
  may be helpful for feature and alpha creation
* **feature_utils** - Provides backend utilities for loading abstractfeatures and generating data that is automatically
  in the database. Creates a CLI for updating local features, given some dates or permaticker primary keys. *Warning: 
  please review the documentation and code before using these utilities in production, due to the dependency structure
  of features, updating features can have unforeseen side effects*
  

## Alpha Pool Example Usage 

```python
import datetime
from sif.siftools.backtesters import full_backtesters as fb
from sif.siftools.abstractalpha import AbstractAlpha
from sif.siftools import operators as op

backtester = fb.FullSingleBacktester(
  start_date=datetime.datetime(year=2014, month=1, day=1),
  end_date=datetime.datetime(year=2017, month=1, day=1),
  universe_rebalance_dates=[(1, 1), (4, 1), (7, 1), (10, 1)],
  max_lookback=252,
  universe_size=500,
  factors=['netinc', 'equity', 'sector']
)


class Alpha(AbstractAlpha):
  """
  Signal that is bullish on high ROE stocks given they also have a high ROE increase. Bearish on opposite
  """

  def __init__(self):
    self.name = 'RoeCombined'
    self.lookback = 252
    self.universe_size = 500
    self.factor_list = ['netinc', 'equity', 'sector']

  def generate_day(self, day, data):
    roe = data['netinc'] / data['equity']
    change = op.group_zscore((roe[day] / roe[day - self.lookback]) - 1, data['sector'])
    raw = op.group_zscore(roe[day], data['sector'])
    factor = op.group_zscore(change + raw, data['sector'])
    return op.weight(factor)


returns, holdings = backtester.backtest(Alpha())
```

View `examples/new_alpha_research.ipynb` and `examples/full_backtester_demo.ipynb` for more in-depth starter guides on
Alpha Pool infrastructure.

## Feature Pool Example Usage
*These features are not tested and should not be used in production*

*TODO: Replace with reasonable examples of each feature*
```python
from typing import Iterable
import requests
import pandas_datareader as pdr
import yfinance as yf
yf.pdr_override()

from sif.siftools import abstractfeature as ab, data_utils as du


class MyTickerFeature(ab.AbstractTickerFeature):
    """Simple Marketcap scale feature"""
    SCALES = [('mega', 1e10), ('large', 1e9), ('medium', 1e8), ('small', float('-inf'))]

    @property
    def names(self) -> list[str]:
        return ['mktcap_scale']
    
    @property
    def types(self) -> list[type]:
      return [str]
      
    def generate_data(self, key: int) -> dict[str, str]:
        mktcap = du.get_data('marketcap', permatickers=[key])['marketcap']
        try:  # Features should be overly safe (fail quietly), returning Null on failure
            # gets most recent marketcap for the given permaticker
            mktcap = mktcap.iloc[-1, 0]
        except:
            return {self.names[0]: None}
        for name, scale in MyTickerFeature.SCALES:
            if mktcap >= scale:
                return {self.names[0]: name}
        return {self.names[0]: None}
    
    
    def generate_chunk(self, keys: Iterable[int]) -> dict[int, dict[str, str]]:
        mktcap = du.get_data('marketcap', permatickers=list(keys))['marketcap']
        try:
            # gets the most recent marketcap for all tickers
            mktcap_dict = mktcap.iloc[-1, :].to_dict()
        except:
            return {key: {self.names[0]: None} for key in keys}
        
        out_dict = {}
        for key in keys:
            curr_mktcap = mktcap_dict[key]
            if curr_mktcap is None:
                out_dict[key] = {self.names[0]: None}
                continue
            for name, scale in MyTickerFeature.SCALES:
                if curr_mktcap >= scale:
                    out_dict[key] = {self.names[0]: name}
        
        for key in set(keys) - out_dict.keys():
            out_dict[key] = {col: None for col in self.names}
        return out_dict


class MySeriesFeature(ab.AbstractSeriesFeature):
    TICKERS = ['PG', 'JPM', 'AAPL', 'KO', 'BA']

    @property
    def names(self) -> List[str]:
        return ['is_trading']

    @property
    def types(self) -> List[type]:
        return [bool]

    def generate_data(self, key: Date) -> Dict[str, Value]:
        if isinstance(key, datetime.datetime):
            date = key.date()
        elif isinstance(key, datetime.date):
            date = key
        else:
            raise ValueError(f"Key type: {type(key)} not supported, must be datetime.datetime or datetime.date")

        if date == datetime.date.today():
            resp = requests.get("https://www.tradinghours.com/open?", headers={'User-Agent': 'Mozilla/5.0'})
            if resp.ok:
                temp = resp.text.split("<span class=\"text-open font-weight-bold\">")[1].split('/', 1)[0]
                is_trading = temp == '<u>Yes<'
                return {self.names[0]: is_trading}
            raise ValueError("Failed to get response from website storing trading hours information")
        else:
            data = map(
                lambda ticker: not pdr.get_data_yahoo(
                  ticker, start=date, end=date + datetime.timedelta(days=1), progress=False
                ).empty,
                IsTradingFeature.TICKERS
            )
            return {self.names[0]: any(data)}


class MyFrameFeature(ab.AbstractFrameFeature):
    PREFIX = 'yf_'

    @property
    def names(self) -> List[str]:
        return [MyFrameFeature.PREFIX + feat for feat in ('adjclose', 'close', 'high', 'low', 'open', 'volume')]

    @property
    def mapping(self):
        return {
            yahoo_name: name for name, yahoo_name in
            zip(self.names, ('Adj Close', 'Close', 'High', 'Low', 'Open', 'Volume'))
        }

    @property
    def types(self) -> List[type]:
        return [float, float, float, float, float, float]

    @property
    def feature_dependencies(self) -> Set[AbstractFeature]:
        return {IsTradingFeature()}

    def generate_data(self, key: Tuple[int, Date]) -> Dict[str, Value]:
        perma, date = key
        ticker = du.permaticker_to_ticker(perma)
        data = pdr.get_data_yahoo(ticker, start=date, end=date + datetime.timedelta(days=1), progress=False)
        if data.shape[0] == 0:
            raise ValueError(f"Equity data not found from finance api for key: {key}, ticker: {ticker}")
        else:
            data = data.to_dict(orient='records')[0]
            return {self.mapping[yahoo_name]: val for yahoo_name, val in data.items()}

    def generate_chunk(self, keys: Iterable[Key]) -> Dict[Key, Dict[str, Value]]:
        start_date = min((date for _, date in keys))
        end_date = max((date for _, date in keys)) + datetime.timedelta(1)
        tickers = du.get_data(factors={'ticker'}, permatickers=keys, enforce_dtype=True)['ticker'].loc[keys].tolist()

        data = pdr.get_data_yahoo(" ".join(tickers) + " FAKE_TICKER", start=start_date, end=end_date, progress=False)
        output = defaultdict(dict)
        for ticker, key in zip(tickers, keys):
            perma, date = key
            for yahoo_name, name in self.mapping.items():
                output[key][name] = data[yahoo_name][ticker].loc[date]
        return output
```