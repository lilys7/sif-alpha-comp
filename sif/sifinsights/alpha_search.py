"""This module provides functionality for applying more hyperparameter search for Alpha classes"""
import itertools
import json
import os
import random
from collections import defaultdict
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple, Union

import hyperopt
import numpy as np
import pandas as pd
from ray import tune
from tqdm import tqdm

from sif.siftools import abstractalpha, metrics
from sif.siftools.backtesters import full_backtesters as fb

SCORE_COL = 'score'
PARAMS_COL = 'params'
PARAM_PREFIX = 'param_'

AlphaGen = Callable[..., abstractalpha.AbstractAlpha]


def apply_metric_func(
        func: Callable[[pd.Series, pd.DataFrame], List[float]],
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


# Basic functions converted to support results from FullMultipleBacktester
EVAL_FUNCS: Dict[str, Callable[[pd.DataFrame, List[pd.DataFrame]], List[float]]] = {
    'return': apply_metric_func(np.sum, ('a', None)),
    'sharpe': apply_metric_func(metrics.sharpe_ratio, ('daily_returns', None)),
    'sortino': apply_metric_func(metrics.sortino_ratio, ('daily_returns', None)),
    'calmar': apply_metric_func(metrics.calmar_ratio, ('daily_returns', None)),
    'drawdown': apply_metric_func(metrics.max_drawdown, ('daily_returns', None))
}
# Dictionary of supported hyperopt algorithms
HYPEROPT_ALGOS: Dict[str, hyperopt.pyll.base.Apply] = {
    'anneal': hyperopt.anneal.suggest,
    'atpe': hyperopt.atpe.suggest,
    'rand': hyperopt.rand.suggest,
    'tpe': hyperopt.tpe.suggest
}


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
    """Attempts to map a string name to a default scoring function provided in the alpha_search
    module

    Args:
        score_str: name of scoring function

    Returns:
        scoring function associated with name

    Raises:
        KeyError: If function name is not a function provided by alpha_search, KeyError will raise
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


class SearchResult:
    """Object for storing and processing results from hyperparameter search optimization. Generalizes input from
    various packages for ease of use
    """
    def __init__(
        self,
        search_data: pd.DataFrame,
        alpha_mod: AlphaGen,
        maximize: bool,
        *,
        returns: Optional[pd.DataFrame] = None,
        holdings: Optional[List[pd.DataFrame]] = None
    ):
        """Accepts dataframe as input which contains score in SCORE_COL
        and parameters in columns prefixed by PARAM_PREFIX

        Stores data and computes basic statistics

        Args:
            search_data: dataframe of hyperparameter search results
            alpha_mod: Uninitialized alpha class
            maximize: The objective of the search. True if best was high, False if best was low.
        """
        self.results = search_data.dropna(subset=[SCORE_COL])
        self.maximize = maximize
        self.param_cols = self.results.columns[self.results.columns.str.startswith(PARAM_PREFIX)].tolist()
        self.best_trial = search_data[SCORE_COL].argmax() if maximize else search_data[SCORE_COL].argmin()
        self.best_params = search_data[PARAMS_COL][self.best_trial]
        self.alpha = alpha_mod
        self.best_alpha = alpha_mod(**self.best_params)
        self.alpha_returns = returns
        self.alpha_holdings = holdings

        if self.alpha_returns is not None:
            self.alpha_returns.columns = self.results[PARAMS_COL].astype(str).tolist()

    def parameter_importance(self) -> Dict[str, float]:
        """Computes relative weight analysis across parameters and score

        Returns: Weight contributions of each parameter to score computed with weight analysis
        """
        return rwa(self.results, self.param_cols, SCORE_COL)

    def top_n_results(self, n) -> pd.DataFrame:
        """Gets the top N rows from the SearchResult

        Args:
            n: Number of result rows to return

        Returns:
            Returns a dataframe containing the rows of the top n results
        """
        return self.results.sort_values(SCORE_COL, ascending=False).iloc[:n]

    def top_n_params(self, n) -> List[Dict[str, Any]]:
        """Gets the top N dictionaries of hyperparameters from the SearchResult

        Args:
            n: Number of trial's hyperparameters to return

        Returns:
            Returns a list of n hyperparameter dictionaries corresponding to the the top n scoring hyperparameters
        """
        top_n_params = self.top_n_results(n)[self.param_cols]
        top_n_params.columns = [col[len(PARAM_PREFIX):] for col in top_n_params.columns]
        top_n_params = top_n_params.to_dict(orient='records')
        return top_n_params

    def top_n_alphas(self, n) -> List[abstractalpha.AbstractAlpha]:
        """Gets the top N alphas from the SearchResult

        Args:
            n: Number of alphas to return

        Returns:
            Returns a list of n self.alpha objects, AbstractAlpha, using the top n scoring hyperparameters
        """
        return [self.alpha(**params) for params in self.top_n_params(n)]

    def bot_n_results(self, n) -> pd.DataFrame:
        """Gets the bottom N rows from the SearchResult

        Args:
            n: Number of result rows to return

        Returns:
            Returns a dataframe containing the rows of the bottom n results
        """
        return self.results.sort_values(SCORE_COL, ascending=True).iloc[:n]

    def bot_n_params(self, n) -> List[Dict[str, Any]]:
        """Gets the bottom N dictionaries of hyperparameters from the SearchResult

        Args:
            n: Number of trial's hyperparameters to return

        Returns:
            Returns a list of n hyperparameter dictionaries corresponding to the the top n scoring hyperparameters
        """
        bot_n_params = self.bot_n_results(n)[self.param_cols]
        bot_n_params.columns = [col[len(PARAM_PREFIX):] for col in bot_n_params.columns]
        bot_n_params = bot_n_params.to_dict(orient='records')
        return bot_n_params

    def bot_n_alphas(self, n) -> List[abstractalpha.AbstractAlpha]:
        """Gets the bottom N alphas from the SearchResult

        Args:
            n: Number of alphas to return

        Returns:
            Returns a list of n self.alpha objects, AbstractAlpha, using the bottom n scoring hyperparameters
        """
        return [self.alpha(**params) for params in self.bot_n_params(n)]

    @classmethod
    def from_hyperopt_trials(
            cls, trials: List[hyperopt.Trials], alpha_mod: AlphaGen, maximize: bool, **kwargs
    ) -> 'SearchResult':
        """Converts hyperopt trials to SearchResult

        Args:
            trials: Trials as the result of running hyperopt search with trial instance
            alpha_mod: Uninitialized alpha class
            maximize: The objective of the search. True if best was high, False if best was low.

        Returns:
            Instance of SearchResult from processed hyperopt Trials
        """
        # Create search data DataFrame
        params_unrolled = defaultdict(list)
        params_list = []
        scores = []
        for trial in trials:
            vals = {k: v[0] for k, v in trial['misc']['vals'].items()}  # Unpack list values - Why are these lists???
            params_list.append(vals)
            for param, val in vals.items():  # Add param vals to list
                params_unrolled[f"{PARAM_PREFIX}{param}"].append(val)
            scores.append(trial['result']['loss'])  # Add score/result
        search_data = pd.DataFrame({**params_unrolled, PARAMS_COL: params_list, SCORE_COL: scores})
        if maximize:  # If maximizing, need to invert data
            search_data[SCORE_COL] *= -1

        return SearchResult(search_data, alpha_mod, maximize, **kwargs)

    @classmethod
    def from_tune_experiment_analysis(
            cls, analysis: tune.ExperimentAnalysis, alpha_mod: AlphaGen, maximize: bool, **kwargs
    ) -> 'SearchResult':
        """Converts tune ExperimentAnalysis to SearchResult

        Args:
            analysis: ExperimentAnalysis instance from a tune.run search
            alpha_mod: Uninitialized alpha class
            maximize: The objective of the search. True if best was high, False if best was low.

        Returns:
            Instance of SearchResult from processed tune analysis
        """
        search_data = analysis.results_df

        # Drop seed, returns, and holdings columns
        search_data = search_data[
            search_data.columns[~search_data.columns.isin(['config.seed', '_returns', '_holdings'])]
        ]
        search_data.rename(  # config.[param_name] columns to [PARAM_PREFIX][param_name]
            dict(zip(search_data.columns, search_data.columns.str.replace(r"config\.", f"{PARAM_PREFIX}"))),
            axis=1, inplace=True
        )

        # Add aggregate param column that is a dictionary of the given parameters for that trial
        params_df = search_data[search_data.columns[search_data.columns.str.startswith(PARAM_PREFIX)]]
        params_df.rename(
            dict(zip(params_df.columns, params_df.columns.str.slice(len(PARAM_PREFIX)))), axis=1, inplace=True
        )
        search_data[PARAMS_COL] = params_df.to_dict(orient='row')
        return SearchResult(search_data, alpha_mod, maximize, **kwargs)

    @classmethod
    def from_tune_checkpoint(cls, local_dir: str, alpha_mod: AlphaGen, maximize: bool) -> 'SearchResult':
        """Loads data tune.run data from local checkpoint directory

        Must also pass AlphaGen and maximize from original analysis for SearchResult initialization

        Args:
            local_dir: path to local directory of checkpoints from tune.run search
            alpha_mod: Uninitialized alpha class
            maximize: The objective of the search. True if best was high, False if best was low.

        Returns:
            Instance of SearchResult from loaded tune checkpoints
        """
        result_dirs = next(os.walk(local_dir))[1]
        results = [SearchResult._get_tune_result(local_dir, result_dir) for result_dir in result_dirs]

        search_data = []
        for params, result in results:
            if result is None:
                continue
            params.pop('seed', None)
            for param, val in params.items():
                result[f"{PARAM_PREFIX}{param}"] = val
            result[PARAMS_COL] = params
            search_data.append(result)
        search_data = pd.DataFrame(search_data)

        return SearchResult(search_data, alpha_mod, maximize)

    @staticmethod
    def _get_tune_result(local_dir: str, result_dir: str) -> Tuple[Optional[Dict[str, Any]], Optional[Dict[str, Any]]]:
        """Helper function to load result from tune checkpoint

        Args:
            local_dir: path to local tune checkpoint directory
            result_dir: result name

        Returns:
            Tuple of param and result dictionaries. Defaults to None if failed to load
        """
        with open(os.path.join(local_dir, result_dir, "params.json"), 'r') as f:
            try:
                params = json.load(f)
            except json.JSONDecodeError:
                params = None
        with open(os.path.join(local_dir, result_dir, "result.json"), 'r') as f:
            try:
                return params, json.load(f)
            except json.JSONDecodeError:
                return params, None

    def __add__(self, other):
        """Combines results from consecutive trials on the same parameters

        Args:
            other: Other instance of SearchResult

        Returns:
            results are concatenated and other attributes are updated
        """
        if set(self.param_cols) != set(other.param_cols):
            raise ValueError(
                f"Parameter columns must be the same when combining search results."
                f"\nGot: {other.param_cols}\nExpected: {self.param_cols}"
            )
        elif self.alpha != other.alpha:
            raise ValueError("SearchResults use different Alpha classes, cannot safely combine results")
        elif self.maximize != other.maximize:
            raise ValueError("SearchResults use different maximize parameters, cannot safely combine results")

        combined_results = pd.concat([self.results, other.results])
        if self.alpha_returns is not None and other.alpha_returns is not None:
            returns = pd.concat([self.alpha_returns, other.alpha_returns], axis=1)
        elif self.alpha_returns is not None:
            other_returns = pd.DataFrame(np.full((self.alpha_returns.shape[0], other.results.shape[0]), np.nan))
            returns = pd.concat([self.alpha_returns, other_returns], axis=1)
        elif other.alpha_returns is not None:
            self_returns = pd.DataFrame(np.full((other.alpha_returns.shape[0], self.results.shape[0]), np.nan))
            returns = pd.concat([self_returns, other.alpha_returns], axis=1)
        else:
            returns = None
        if self.alpha_holdings is not None and other.alpha_holdings is not None:
            holdings = self.alpha_holdings + other.alpha_holdings
        elif self.alpha_holdings is not None:
            holdings = self.alpha_holdings + [None] * other.results.shape[0]
        elif other.alpha_holdings is not None:
            holdings = [None] * self.results.shape[0] + other.alpha_holdings
        else:
            holdings = None
        return SearchResult(combined_results, self.alpha, self.maximize, returns=returns, holdings=holdings)

    def __str__(self):
        return f"This search result contains {self.results.shape[0]} trials across {len(self.param_cols)} parameters" \
               f"\nThe best alpha achieved a score of {self.results[SCORE_COL].values[self.best_trial]} on trial " \
               f"{self.best_trial} with parameters: {self.best_params}\nThe following parameter importances are " \
               f"calculated using a relative weights analysis:\n{self.parameter_importance()}"


def grid_search(
        alpha_mod: AlphaGen,
        backtester: fb.FullMultipleBacktester,
        scorer: Union[str, Callable, Dict[Union[str, Callable], float]],
        param_grid: Union[Dict[str, Iterable], List[Dict[str, Any]]],
        n_trials: Optional[int] = None,
        maximize: Optional[bool] = True,
        store_results: bool = True,
        seed: Optional[int] = None,
        processes: Optional[int] = None
) -> SearchResult:
    """Performs exhaustive grid search over all permutations of an disctrete (iterable) space

    Args:
        alpha_mod: Uninitialized alpha class
        backtester: FullMultipleBacktester used to backtest the given alpha
        scorer: Scoring function for evaluation. Can specify string or pass custom callable function that takes
                MultipleBacktester returns and holdings as parameters respectively and returns list of scores.
                Additionally a Dictionary of str/callables with weights can be passed to use a weighted score, using
                multiple different scoring methods. See alpha_search.get_scorer for more details.
        param_grid: Dictionary of parameters with an iterable of discrete values to test for the respective parameter
                    Can also be a list of dictionaries where each dictionary is the kwargs for a single trial
        n_trials: Optionally set the maximum number of trials to test. If provided, the trials are selected at random.
                  Otherwise the entire parameter space with be exhausted
        maximize: Needed for SearchResult, flag that determines if scorer is supposed to be maximized or minimized
        store_results: Flag that determines if results from backtests are stored and passed to the final result
        seed: If n_trials is set, this seed can be used for the random choice of parameters. If n_trials is not set,
              this parameter will have no effect
        processes: Number of CPUs to use for backtesting strategies.
                   Default 0: uses all available CPUs
                   If None: Does not use multiprocessing, runs single-threaded

    Returns:
        SearchResult object containing the results from the trials
    """
    np.random.seed(seed)

    if isinstance(param_grid, dict):
        params = param_grid.keys()
        options = param_grid.values()
        grid_iter = itertools.product(*options)  # Get parameter combinations
        grids = [dict(zip(params, i)) for i in grid_iter]  # Create settings kwargs
    elif isinstance(param_grid, list):
        grids = param_grid
    else:
        raise AttributeError(
            f"param_grid must either be a list of dictionaries (kwargs) for each iteration, or a dictionary of "
            f"iterables representing the options for each parameter to create the combinations for.\n"
            f"Got type: {type(param_grid)}"
        )
    if n_trials is not None:  # If limited number of trials, select random grids from list of grids
        grids = [grids[idx] for idx in np.random.choice(range(len(grids)), n_trials, replace=False)]

    alphas = [alpha_mod(**grid) for grid in grids]
    scorer = get_scorer(scorer)

    if store_results:
        returns, holdings = backtester.backtest(alphas, processes=processes)
        scores = scorer(returns, holdings)
    else:
        scores = []
        if processes is not None:
            from multiprocessing import cpu_count
            step = processes if processes != 0 else cpu_count()
        else:
            step = 1
        for idx in (pbar := tqdm(range(0, len(alphas), step), total=len(alphas))):
            ret, hold = backtester.backtest(alphas[idx:idx+step], processes=processes, progress_bar=False)
            scores.extend(scorer(ret, hold))
            pbar.update(len(alphas[idx:idx+step]))
        returns, holdings = None, None

    results = pd.DataFrame(grids)
    results.columns = [f"{PARAM_PREFIX}{param}" for param in results.columns]
    results[PARAMS_COL] = grids
    results[SCORE_COL] = scores
    return SearchResult(results, alpha_mod, maximize, returns=returns, holdings=holdings)


def hyperopt_search(
        alpha_mod: AlphaGen,
        backtester: fb.FullMultipleBacktester,
        scorer: Union[str, Callable, Dict[Union[str, Callable], float]],
        space: Dict[str, hyperopt.pyll.base.Apply],
        n_trials: int,
        algo: str = 'rand',
        maximize: bool = True,
        store_results: bool = True,
        seed: Optional[int] = None
) -> SearchResult:
    """Wrapper for hyperopt package that uses multiple algorithms to optimize parameters for best score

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
        store_results: Flag that determines if results from backtests are stored and passed to the final result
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

    if store_results:
        returns, holdings = [], []  # Store backtest results
    else:
        returns, holdings = None, None

    def objective(params):
        ret, hold = backtester.backtest([alpha_mod(**params)], progress_bar=False)
        result = scorer(ret, hold)[0]
        if store_results:
            returns.append(ret.iloc[:, 0])
            holdings.append(hold[0])
        return -result if maximize else result

    trials = hyperopt.Trials()
    hyperopt.fmin(
        objective, space=space, algo=sampler, max_evals=n_trials, trials=trials, rstate=np.random.RandomState(seed)
    )

    if store_results:
        returns = pd.DataFrame(returns).T
    return SearchResult.from_hyperopt_trials(trials, alpha_mod, maximize, returns=returns, holdings=holdings)


def tune_search(
        alpha_mod: AlphaGen,
        backtester: fb.FullMultipleBacktester,
        scorer: Union[str, Callable, Dict[Union[str, Callable], float]],
        space: Dict[str, Any],  # Ray Tune sampler space
        n_trials: int,
        algo: str = 'random',
        maximize: bool = True,
        store_results: bool = True,
        seed: Optional[int] = None,
        resources: Optional[Dict[str, int]] = None,
        search_kwargs: Optional[Dict[str, Any]] = None,
        **run_kwargs
) -> SearchResult:
    """Wraps ray.tune package for algorithmic search of hyperparameter space. Tune itself implements many other packages
    including hyperopt, optuna, bayesopt, and more. It is highly recommended to learn about the tune package at least
    at a basic level before using this function. You will need to understand how tune Samplers work to define the
    hyperparameter search space.

    Args:
        alpha_mod: Uninitialized alpha class
        backtester: FullMultipleBacktester used to backtest the given alpha
        scorer: Scoring function for evaluation. Can specify string or pass custom callable function that takes
                MultipleBacktester returns and holdings as parameters respectively and returns list of scores.
                Additionally a Dictionary of str/callables with weights can be passed to use a weighted score, using
                multiple different scoring methods. See alpha_eval.get_scorer for more details.
        space:
        n_trials: Number of trials to run
        algo: search algorithms supported by tune.create_searcher, includes:
        `['random', 'ax', 'dragonfly', 'skopt, 'hyperopt', 'bayesopt', 'bohb', 'nevergrad', 'zoopt', sigopt']`
        Uses `tune.create_searcher` to get search algorithm. See tune for most up to date support.
        maximize: boolean flag for signaling to maximize or minimize the the value returned by `scorer`
        store_results: Flag that determines if results from backtests are stored and passed to the final result
        seed: Optional seed for search algorithms that use randomization (many). If provided, will seed the trials and
              search algorithm to allow for reproducible results
        resources: Dictionary of "cpu" and "gpu" instances available for the run, defaults to all available CPU.
        search_kwargs: Additional keyword arguments to provide when creating the
                       instance of Search from `tune.create_searcher`
        **run_kwargs: Additional keyword arguments to provide the run of the tune search, `tune.run`

    Returns:
        SearchResult object containing the results from the trials
    """
    mode = 'max' if maximize else 'min'
    scorer = get_scorer(scorer)

    if search_kwargs is None:
        search_kwargs = {}
    search = tune.create_searcher(
        algo.casefold(),
        metric='score',
        mode=mode,
        seed=seed,  random_state=seed, random_state_seed=seed,  # Seed/state keyword varies depending on search alg
        **search_kwargs
    )
    space['seed'] = seed

    # We only need to run 1 iteration per trial since 1 iteration is an entire backtest
    # TODO: Honestly not entirely sure what the difference between a trial and an iteration is, or why you would have
    # multiple iterations, should look into more
    stop = run_kwargs.pop('stop', None)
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
            ret, hold = backtester.backtest([alpha_mod(**self.params)], processes=None, progress_bar=False)
            score = scorer(ret, hold)[0]
            if store_results:
                ret = ret.iloc[:, 0]
                hold = hold[0]
            else:
                ret, hold = None, None
            return {SCORE_COL: score, '_returns': ret, '_holdings': hold}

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

    if store_results:
        returns = pd.DataFrame(analysis.results_df['_returns'].tolist()).T
        holdings = analysis.results_df['_holdings'].tolist()
    else:
        returns, holdings = None, None
    return SearchResult.from_tune_experiment_analysis(analysis, alpha_mod, maximize, returns=returns, holdings=holdings)


# TODO: Move to feature importance specific module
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

    if apply_signs:  # If apply_signs is True, make weights match the sign of the beta for the respective feature
        rescaled_weights *= (beta >= 0) * 2 - 1
    return dict(zip(features, rescaled_weights))
