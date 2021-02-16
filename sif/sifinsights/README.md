# SIFInsights: Leveraging machine learning and numerical methods for advanced strategy design

## What is it?

**SIFInsights** is a package that builds on top of sif's pre-existing infrastructure to offer addditional, more advanced
tooling for researchers when designing, tuning, and testing Alpha strategies. **SIFInsights** differs from other
research tools as it focuses on machine learning applications in finance. Similar to `siftools.operators`, insights aims
to provide these tools in a way that can be easily leveraged through the typically research process, and within the
`AbstractAlpha` strategy itself by making powerful ML operations available through intuitive function calls.

## Motivation

Continue to expand the capabilities of the research environment by providing high-level machine learning tools that 
supplement the current infrastructure. Machine learning is growing in popularity and value in the financial space with 
more and more research being devoted to this topic every year. It is our goal to allow researchers to stay on the
frontier of academia by implementing new and proven analytical methods, so that researchers can focus on experimentation
while not wasting effort reimplementing former research.

## Main Features

**SIFInsights** is currently divided into 4 main subpackages:
* **alpha_search** - Portfolio performance analysis toolkit
* **mlops** - Machine learning operations, similar to `siftools.operators`, designed to be used inline
* **More coming soon...**

## Usage

```python
import datetime
from ray import tune
from sif.sifinfra.example_alpha import Rolling_Double_Avg
from sif.siftools.backtesters import full_backtesters as fb
from sif.sifinsights import alpha_search

backtester = fb.FullMultipleBacktester(
    datetime.datetime(2013, 9, 1),
    datetime.datetime(2017, 1, 1),
    [(1, 1), (4, 1), (7, 1), (10, 1)],
    252,
    universe_size=500,
    factors=['revenueusd', 'assets', 'close', 'industry']
)

space = {
  't1': tune.randint(100, 250),
  't2': tune.sample_from(lambda spec: tune.randint(5, spec.config.t1))
}
result = alpha_search.tune_search(
  Rolling_Double_Avg, backtester, 'return', space, 8, algo='random', seed=42, verbose=1
)
print(result)
```
```
This search result contains 8 trials across 2 parameters
The best alpha achieved a score of 0.3510848039359577 on trial 6 with parameters: {'t1': 166, 't2': 115}
The following parameter importances are calculated using a relative weights analysis:
{'param_t1': 0.2447068573384767, 'param_t2': 0.7552931426615233}
```

View `examples/parameter_optimization_demo.ipynb` for more in-depth starter guides.