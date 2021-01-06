"""This module provides functionality for applying more advanced alpha evaluation techniques"""
import itertools
from collections import defaultdict
from typing import Any, Callable, Dict, List, Optional, Tuple, Union, Iterable

import numpy as np
import pandas as pd
import hyperopt
import random
import time
from ray import tune
from ray.tune.schedulers import ASHAScheduler

from sif.infrastructure.backtesters import full_backtesters as fb
from sif.tools import metrics, abstractalpha

SCORE_COL = 'score'
PARAMS_COL = 'params'
PARAM_PREFIX = 'param_'


def apply_metric_func(
        func: Callable,
        kwarg_struct: Optional[Tuple[Optional[str], Optional[str]]] = None
) -> Callable:
    """Decorator function that applies the multiple alpha returns data structure to functions from
    the metrics module. Can also be useful with other single Alpha functions, but must follow a
    similar format.

    Args:
        func: function to apply returns and holdings to
        kwarg_struct: ordered tuple representing the keyword parameter names for the given function,
                     corresponding to returns and holdings respectively.

    Returns:
        function that is able to process a dataframe of returns and list of holdings dataframes
        as input and produce a list of the original functions output by applying the function across
        the inputted data
    """
    def inner(returns: pd.DataFrame, holdings: List[pd.DataFrame]):
        if kwarg_struct is not None:
            kwargs = {
                k: v for k, v in zip(kwarg_struct, (returns.values.T, holdings))
                if k is not None
            }
            iter_kwargs = (dict(zip(kwargs, t)) for t in zip(*kwargs.values()))
            return [func(**kwargs_) for kwargs_ in iter_kwargs]
        else:
            return [func(ret, hold) for ret, hold in zip(returns.values.T, holdings)]
    return inner


EVAL_FUNCS = {
    'return': apply_metric_func(np.sum, ('a', None)),
    'sharpe': apply_metric_func(metrics.sharpe_ratio, ('daily_returns', None)),
    'sortino': apply_metric_func(metrics.sortino_ratio, ('daily_returns', None)),
    'calmar': apply_metric_func(metrics.calmar_ratio, ('daily_returns', None)),
    'drawdown': apply_metric_func(metrics.max_drawdown, ('daily_returns', None))
}
HYPEROPT_ALGOS = {
    'anneal': hyperopt.anneal.suggest,
    'atpe': hyperopt.atpe.suggest,
    'rand': hyperopt.rand.suggest,
    'tpe': hyperopt.tpe.suggest
}


class SearchResult:
    def __init__(self, search_data: pd.DataFrame, alpha_mod: abstractalpha.AbstractAlpha, maximize: bool):
        # self.results = search_data.dropna(subset=[SCORE_COL])
        self.results = search_data
        self.param_cols = self.results.columns[self.results.columns.str.startswith(PARAM_PREFIX)].tolist()
        self.best_trial = search_data[SCORE_COL].argmax() if maximize else search_data[SCORE_COL].argmin()
        self.best_params = search_data[PARAMS_COL][self.best_trial]
        self.best_alpha = alpha_mod(**self.best_params)

    def parameter_importance(self):
        return rwa(self.results, self.param_cols, SCORE_COL)


def create_weighted_eval(score_dict: Dict[Callable, float]):
    """Creates a weighted scorer function using a dictionary where the keys are scoring
    functions and the values are the weights associated with each

    Args:
        score_dict: dictionary of scoring functions (must take returns and holdings as args)

    Returns:
        single scorer function, which is a weighted sum of all the scoring functions given
    """
    total_weight = sum(score_dict.values())

    def weighted_eval(returns, holdings):
        total_score = np.sum(
            [weight * func(returns, holdings) for func, weight in score_dict.items()],
            axis=0
        )
        weighted_score = total_score / total_weight
        return weighted_score

    return weighted_eval


def map_score_str(score_str: str) -> Callable:
    """Attempts to map a string name to a default scoring function provided in the alpha_eval
    module

    Args:
        score_str: name of scoring function

    Returns:
        scoring function associated with name

    Raises:
        KeyError: If function name is not a function provided by alpha_eval, KeyError will raise
    """
    try:
        return EVAL_FUNCS[score_str.casefold()]
    except KeyError:
        raise AttributeError(f"{score_str} is not a supported scorer. The currently supported"
                             f" scorers are: {list(EVAL_FUNCS.keys())}")


def map_score_dict(score_dict: Dict[Union[str, Callable], float]) -> Dict[Callable, float]:
    """Transforms a dictionary of weighted scoring functions, where some may be default named
    scorers, and maps them to their appropriate callables

    Args:
        score_dict: Weighted dictionary of scoring functions

    Returns:
        score dict except all keys are callables

    Raises:
        KeyError: If any string named scorer does not have a mapping, KeyError will raise
    """
    out = {}
    for func, val in score_dict.items():
        if isinstance(func, str):
            out[map_score_str(func)] = val
        elif callable(func):
            out[func] = val
        else:
            raise AttributeError(f"Cannot map {type(func)} to scorer. Must be a "
                                 f"string or already existing callable.")
    return out


def get_scorer(scorer: Union[str, Callable, Dict[Union[str, Callable], float]]):
    """Takes in possible scoring functions and outputs a final, possibly aggregated scoring function

    Args:
        scorer: scoring function for evaluation. Can specify string or pass custom callable function that takes
                MultipleBacktester returns and holdings as parameters respectively and returns list of scores.
                Additionally a Dictionary of str/callables with weights can be passed to use a weighted score, using
                multiple different scoring methods
                By default, currently supports:
                    'return': returns list of total cumulative returns
                    'sharpe': returns list of sharpe ratios
                    'sortino': returns list of sortino ratios
                    'calmar': returns list of calmar ratios
                    'drawdown': returns list of maximum drawdowns

    Returns:
        Function that takes returns and holdings results from FullMultipleBacktester and produces a 1 x N array of
        scores, where N is the number of alphas included in the backtest
    """
    if isinstance(scorer, str):
        return map_score_str(scorer)
    elif callable(scorer):
        return scorer
    elif isinstance(scorer, dict):
        mapped_scorers = map_score_dict(scorer)
        return create_weighted_eval(mapped_scorers)
    else:
        raise AttributeError(
            f"score parameter must be string or callable, or dictionary of either with weights as values got"
            f" {type(scorer)}. Check documentation for additional details"
        )


def grid_search(
        alpha_mod,
        backtester: fb.FullMultipleBacktester,
        scorer: Union[str, Callable, Dict[Union[str, Callable], float]],
        param_grid: Dict[str, Iterable],
        n_trials: Optional[int] = None,
        maximize: Optional[bool] = True,
        seed: Optional[int] = None,
        processes: Optional[int] = None
) -> SearchResult:
    """

    Args:
        alpha_mod: Uninitialized alpha class
        backtester: FullMultipleBacktester used to backtest the given alpha
        scorer: Scoring function for evaluation. Can specify string or pass custom callable function that takes
                MultipleBacktester returns and holdings as parameters respectively and returns list of scores.
                Additionally a Dictionary of str/callables with weights can be passed to use a weighted score, using
                multiple different scoring methods. See alpha_eval.get_scorer for more details.
        param_grid: Dictionary of parameters with an iterable of discrete values to test for the respective parameter
        n_trials: Optionally set the maximum number of trials to test. If provided, the trials are selected at random.
                  Otherwise the entire parameter space with be exhausted
        maximize: Needed for SearchResult, flag that determines if scorer is supposed to be maximized or minimized
        seed: If n_trials is set, this seed can be used for the random choice of parameters. If n_trials is not set,
              this parameter will have no effect
        processes: Number of CPUs to use for backtesting strategies.
                   Default 0: uses all available CPUs
                   If None: Does not use multiprocessing, runs single-threaded

    Returns:
        SearchResult object containing the results from the trials
    """
    np.random.seed(seed)

    params = param_grid.keys()
    options = param_grid.values()

    grid_iter = itertools.product(*options)  # Get parameter combinations
    grids = [dict(zip(params, i)) for i in grid_iter]  # Create settings kwargs
    if n_trials is not None:  # If limited number of trials, select random grids from list of grids
        grids = [grids[idx] for idx in np.random.choice(range(len(grids)), n_trials, replace=False)]

    alphas = [alpha_mod(**grid) for grid in grids]
    scorer = get_scorer(scorer)

    returns, holdings = backtester.backtest(alphas, processes=processes)
    scores = scorer(returns, holdings)

    results = pd.DataFrame(grids)
    results.columns = [f"{PARAM_PREFIX}{param}" for param in results.columns]
    results[PARAMS_COL] = grids
    results[SCORE_COL] = scores
    return SearchResult(results, alpha_mod, maximize=maximize)


def hyperopt_search(
        alpha_mod,
        backtester: fb.FullMultipleBacktester,
        scorer: Union[str, Callable, Dict[Union[str, Callable], float]],
        space: Dict[str, hyperopt.pyll.base.Apply],
        n_trials: int,
        algo: str = 'tpe',
        maximize: bool = True,
        seed: Optional[int] = None
) -> SearchResult:
    """Wrapper for hyperopt (hyperparameter optimization) that uses algorithms to smartly search the parameter space for
    the best results

    Args:
        alpha_mod: Uninitialized alpha class
        backtester: FullMultipleBacktester used to backtest the given alpha
        scorer: Scoring function for evaluation. Can specify string or pass custom callable function that takes
                MultipleBacktester returns and holdings as parameters respectively and returns list of scores.
                Additionally a Dictionary of str/callables with weights can be passed to use a weighted score, using
                multiple different scoring methods. See alpha_eval.get_scorer for more details.
        space: The set of possible arguments to `alpha_mod` is the set of objects that could be created with non-zero
               probability by drawing randomly from this stochastic program involving involving hp_<xxx> nodes
               (see `hyperopt.hp` and `hyperopt.pyll_utils`).
        n_trials: Number of trials to run
        algo: search algorithm for optimizing parameters. Currently supports: ['anneal', 'rand', 'atpe', 'tpe']
        maximize: boolean flag for signaling to maximize or minimize the the value returned by `scorer`
        seed: Some search algorithms may use randomization in their sequences.
              Provide a seed to have reproducible results, if None a random seed will be used.

    Returns:
        SearchResult object containing the results from the trials
    """
    algo = algo.casefold()
    if algo not in HYPEROPT_ALGOS:
        raise AttributeError(
            f"Hyperopt supports the following algorithms: {HYPEROPT_ALGOS}\nGot unsupported algorithm: {algo}"
        )
    sampler = HYPEROPT_ALGOS[algo]
    scorer = get_scorer(scorer)

    def objective(params):
        ret, hold = backtester.backtest([alpha_mod(**params)], progress_bar=False)
        result = scorer(ret, hold)[0]
        return -result if maximize else result

    trials = hyperopt.Trials()
    hyperopt.fmin(
        objective, space=space, algo=sampler, max_evals=n_trials, trials=trials, rstate=np.random.RandomState(seed)
    )

    # Create search data DataFrame
    params_unrolled = defaultdict(list)
    params_list = []
    scores = []
    for trial in trials:
        vals = {k: v[0] for k, v in trial['misc']['vals'].items()}
        params_list.append(vals)
        for param, val in vals.items():
            params_unrolled[f"{PARAM_PREFIX}{param}"].append(val)
        scores.append(trial['result']['loss'])
    df = pd.DataFrame({**params_unrolled, PARAMS_COL: params_list, SCORE_COL: scores})
    if maximize:
        df[SCORE_COL] *= -1

    return SearchResult(df, alpha_mod, maximize=maximize)


def tune_search(
        alpha_mod,
        backtester: fb.FullMultipleBacktester,
        scorer: Union[str, Callable, Dict[Union[str, Callable], float]],
        space: Dict[str, tune.sample.Sampler],
        n_trials: int,
        algo: str = 'random',
        maximize: bool = True,
        stop: Optional[Dict[str, Any]] = None,
        seed: Optional[int] = None,
        resources: Optional[Dict[str, int]] = None,
        search_kwargs: Optional[Dict[str, Any]] = None,
        **run_kwargs
) -> SearchResult:
    mode = 'max' if maximize else 'min'
    scorer = get_scorer(scorer)

    if search_kwargs is None:
        search_kwargs = {}
    search = tune.create_searcher(
        algo.casefold(),
        metric='score',
        mode=mode,
        seed=seed,  random_state=seed, random_state_seed=seed,
        **search_kwargs
    )
    space['seed'] = seed

    if stop is None:
        stop = {'training_iteration': 1}
    elif 'training_iteration' not in stop:
        stop['training_iteration'] = 1

    class AlphaTune(tune.Trainable):
        def setup(self, config):
            s = config.pop('seed', None)
            np.random.seed(s)
            random.seed(s)
            self.params = config

        def step(self):
            ret, hold = backtester.backtest([alpha_mod(**self.params)], progress_bar=False)
            return {'score': scorer(ret, hold)[0]}

    analysis = tune.run(
        AlphaTune,
        metric='score',
        mode=mode,
        config=space,
        stop=stop,
        num_samples=n_trials,
        search_alg=search,
        resources_per_trial=resources,
        **run_kwargs
    )

    results = analysis.results_df
    results.drop(['config.seed'], axis=1, inplace=True)  # Get rid of seed
    results.rename(  # Rename config.[param_name] columns to [PARAM_PREFIX][param_name]
        dict(zip(results.columns, results.columns.str.replace(r"config\.", f"{PARAM_PREFIX}"))),
        axis=1, inplace=True
    )

    # Add aggregate param column that is a dictionary of the given parameters for that trial
    params_df = results[results.columns[results.columns.str.startswith(PARAM_PREFIX)]]
    params_df.rename(dict(zip(params_df.columns, params_df.columns.str.slice(len(PARAM_PREFIX)))), axis=1, inplace=True)
    results[PARAMS_COL] = params_df.to_dict(orient='row')
    return SearchResult(results, alpha_mod, maximize)


def rwa(df: pd.DataFrame, features: List[Any], target: Any, apply_signs: bool = False):
    """Relative Weights Analysis (RWA) implementation from Toniandel and LeBreton (2015)

    RWA is a method of calculating relative importance of predictor variables in contributing to an outcome variable.
    RWA decomposes the total variance predicted in a regression model (R2) into weights that accurately reflect the
    proportional contribution of the various predictor variables.

    Args:
        df: DataFrame containing the features and target columns to compute RWA scores for
        features: List of columns corresponding to features in the dataframe
        target: Column corresponding to the target in the dataframe
        apply_signs: Boolean flag specifying whether to show the signs of the variance contribution for each feature
                     Defaults to False

    Returns:
        Dictionary of features and their corresponding relative weights. The absolute sum of the weights equals 1
    """
    try:
        features = list(features)
    except ValueError as err:
        raise AttributeError(
            f"features parameter must be list, failed to coerce type: {type(features)} to a list!"
        ) from err
    df = df[features + [target]]  # Get relevant columns

    # Compute correlation matrix and divide between features and targets
    corr_matrix = df.corr()
    corr_feat = corr_matrix.loc[features, features]
    corr_targets = corr_matrix.loc[features, target]

    # Get eigen values from features correlation matrix and compute lambda
    eig_values, eig_vectors = np.linalg.eig(corr_feat)
    delta = np.sqrt(np.diag(eig_values))
    lam = eig_vectors @ delta @ eig_vectors.T
    lamsq = lam ** 2

    # To get partial effect of each independent variable on the dependent variable we multiply the inverse matrix on the
    # correlation matrix between dependent and independent variables
    beta = np.linalg.inv(lam) @ corr_targets
    rsquared = (beta ** 2).sum()
    weights = lamsq @ beta ** 2
    rescaled_weights = weights / rsquared

    if apply_signs:
        rescaled_weights *= (beta >= 0) * 2 - 1
    return dict(zip(features, rescaled_weights))

