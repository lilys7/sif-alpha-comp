# SIFTools: Processing data, computing features, and backtesting strategies

## What is it?

**SIFTools** is the core of the **sif** package. This subpackage provides researchers the ability to easily ingest data 
quickly compute complex features that can be backtested using the class-based signal construction system. This framework
provides a natural environment for researching, testing, and tuning systematic trading strategies by employing a syntax
that mimics typical mathematical operations, and utilizes the built-in python syntax. Through this system we are able to
provide researchers with innumerable tools for researching by continuously expanding the supported operations for 
strategy operations. Further, the class structure gives the researcher complete freedom to build their on tools on top of
what is already supported, and utilize class properties such as parent methods, attributes, etc.

## Motivation

Eliminate the low level complexity of implementing systematic, or algorithmic, trading strategies by providing researchers
with the tools to quickly test ideas and get immediate feedback to further investigate possible strategies. While the 
researcher focuses on exploring novel ideas and formulating viable strategies, **SIFTools** responsibility is to allow
the researcher to go from idea to implementation very easily.

## Main Features

**SIFTools** is currently divided into 4 main subpackages:
* **metrics** - portfolio performance analysis toolkit
* **operators** - premade operations for safe computation of features styled for inline usage
* **abstractalpha** - base class that frameworks the alpha strategy design and provides helper functionality
* **backtesters** - Object API for backtesting alpha strategies. Currently focuses on two API strategies, the first 
  (Full) loads all necessary data at initialization which is memory expensive, but extremely fast at backtesting. The 
  second (Chunked) loads the data incrementally while running the backtest, this allows the system to save on memory but
  the individual backtest runs are interrupted with multiple API calls. Each API supports a `Single` and 
  `MultipleBacktester` which allows you to backtest a *single* alpha or a list of *multiple* alphas respectively.
  

## Usage

```python
import datetime
from sif.sifinfra.backtesters import full_backtesters as fb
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

View `examples/new_alpha_research.ipynb` and `examples/full_backtester_demo.ipynb` for more in-depth starter guides.