"""This module provides functionality for applying more advanced alpha evaluation techniques"""
import itertools
from collections import defaultdict
from typing import Any, Callable, Dict, List, Optional, Tuple, Union

import numpy as np
import pandas as pd
import hyperopt

from sif.infrastructure.backtesters import full_backtesters as fb
from sif.tools import metrics

SCORE_COL = 'score'
PARAMS_COL = 'params'
PARAM_PREFIX = 'param_'


def returns_eval(returns: pd.DataFrame, holdings: List[pd.DataFrame]) -> List:
    """Scores backtest results by their cumulative return over the time period

    Args:
        returns: returns from MultipleBacktester results
        holdings: holdings from MultipleBacktester results

    Returns:
        list of cumulative returns for each alpha backtested
    """
    scores = returns.sum().values
    return scores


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
                k: v for k, v in zip(
                    kwarg_struct, (returns, holdings)
                )
                if k is not None
            }
            iter_kwargs = (
                dict(zip(kwargs, (ret, hold)))
                for ret, hold in zip(returns.values.T, holdings)
            )
            return [func(**kwargs_) for kwargs_ in iter_kwargs]
        else:
            return [func(ret, hold) for ret, hold in zip(returns.values.T, holdings)]
    return inner


EVAL_FUNCS = {
    'return': returns_eval,
    'sharpe': apply_metric_func(metrics.sharpe_ratio, ('daily_returns', None)),
    'sortino': apply_metric_func(metrics.sortino_ratio, ('daily_returns', None)),
    'calmar': apply_metric_func(metrics.calmar_ratio, ('daily_returns', None)),
    'drawdown': apply_metric_func(metrics.max_drawdown, ('daily_returns', None))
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


class ParamSearch:
    """
    Performs search over given parameters to find the best Alpha as evaluated by the score parameter
    """

    def __init__(
            self,
            backtester: fb.FullMultipleBacktester,
            alpha_mod,
            param_grid: Dict[str, List[Any]],
            scorer: Union[str, Callable, Dict[Union[str, Callable], float]] = 'return',
            processes: Optional[int] = 0
    ):
        """Initializes ParamSearch instance

        Args:
            alpha_mod: Uninitialized alpha class
            param_grid: dictionary of parameters and lists of options
            scorer: scoring function for evaluation. Can specify string or pass custom callable function that takes
                    MultipleBacktester returns and holdings as parameters respectively and returns list of scores.
                    Additionally a Dictionary of str/callables with weights can be passed to use a weighted score, using
                    multiple different scoring methods. See alpha_eval.get_scorer for more details.
            processes: Number of CPUs to use for backtesting strategies.
                       Default 0: uses all available CPUs
                       If None: Does not use multiprocessing, runs single-threaded
        """
        self.backtester = backtester
        self.alpha_mod = alpha_mod
        self.processes = processes

        params = param_grid.keys()
        options = param_grid.values()
        grid_iter = itertools.product(*options)  # Get parameter combinations
        self.grids = [dict(zip(params, i)) for i in grid_iter]  # Create settings kwargs
        self.alphas = [alpha_mod(**grid) for grid in self.grids]
        self._scorer = get_scorer(scorer)

        self.alpha_returns, self.alpha_holdings = None, None
        self.param_results = None
        self.best_index = None
        self.best_param = None
        self.best_alpha = None

    def exhaustive_search(self, **bt_params):
        """
        Performs exhaustive search across all grid combinations

        Args:
            bt_params: additional parameters to be used in backtest
        """
        self.alpha_returns, self.alpha_holdings = self.backtester.backtest(
            self.alphas, processes=self.processes, **bt_params
        )
        self._update_results(self.grids)

    def random_search(self, n_iter: int, seed: Optional[int] = None, **bt_params):
        """Selects a random subset of grid settings to perform parameter search on

        Args:
            n_iter: number of grids/alphas to use in search
            seed: If seed is set, this method will have reproducible results
            bt_params: additional parameters to be used in backtest
        """
        if seed is not None:
            np.random.seed(seed)

        sample = np.random.choice(range(len(self.alphas)), n_iter, replace=False)
        sample_alphas = [self.alphas[i] for i in sample]
        sample_grids = [self.grids[i] for i in sample]

        self.alpha_returns, self.alpha_holdings = self.backtester.backtest(
            sample_alphas, processes=self.processes, **bt_params
        )
        self._update_results(sample_grids)

    def _update_results(self, grids: List[Dict[str, Any]]):
        """Updates instance variables from the most recent parameter search call

        Args:
            grids: The grid settings used in the parameter search
        """
        scores = self._scorer(self.alpha_returns, self.alpha_holdings)
        self.best_index = int(np.argmax(scores))
        self.best_param = grids[self.best_index]
        self.best_alpha = self.alpha_mod(**self.best_param)

        self.param_results = pd.DataFrame(grids)
        self.param_results.columns = [f"{PARAM_PREFIX}{param}" for param in self.param_results.columns]
        self.param_results[PARAMS_COL] = grids
        self.param_results[SCORE_COL] = scores


class SearchResult:
    def __init__(self, search_data: pd.DataFrame, alpha_mod: AbstractAlpha):
        self.results = search_data
        self.best_trial = search_data[SCORE_COL].argmax()
        self.best_params = search_data[PARAMS_COL][self.best_trial]
        self.best_alpha = alpha_mod(**self.best_params)


HYPEROPT_ALGOS = {
    'anneal': hyperopt.anneal.suggest,
    'atpe': hyperopt.atpe.suggest,
    'rand': hyperopt.rand.suggest,
    'tpe': hyperopt.tpe.suggest
}


def hyperopt_search(
        alpha_mod,
        backtester: fb.FullMultipleBacktester,
        scorer: Union[str, Callable, Dict[Union[str, Callable], float]],
        space: Dict[str, hyperopt.pyll.base.Apply],
        n_trials,
        algo: str = 'tpe',
        maximize: bool = True
) -> SearchResult:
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
    hyperopt.fmin(objective, space=space, algo=sampler, max_evals=n_trials, trials=trials)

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

    return SearchResult(df, alpha_mod)


import itertools
import numpy as np

from hyperopt import hp, fmin, Trials
from hyperopt.base import miscs_update_idxs_vals
from hyperopt.pyll.base import Apply


def recursiveFindNodes(root, node_type='switch'):
    nodes = []
    if isinstance(root, (list, tuple)):
        for node in root:
            nodes.extend(recursiveFindNodes(node, node_type))
    elif isinstance(root, dict):
        for node in root.values():
            nodes.extend(recursiveFindNodes(node, node_type))
    elif isinstance(root, (Apply)):
        if root.name == node_type:
            nodes.append(root)

        for node in root.pos_args:
            if node.name == node_type:
                nodes.append(node)
        for _, node in root.named_args:
            if node.name == node_type:
                nodes.append(node)
    return nodes


def parameters(space):
    # Analyze the domain instance to find parameters
    parameters = {}
    if isinstance(space, dict):
        space = list(space.values())
    for node in recursiveFindNodes(space, 'switch'):

        # Find the name of this parameter
        paramNode = node.pos_args[0]
        assert paramNode.name == 'hyperopt_param'
        paramName = paramNode.pos_args[0].obj

        # Find all possible choices for this parameter
        values = [literal.obj for literal in node.pos_args[1:]]
        parameters[paramName] = np.array(range(len(values)))
    return parameters


def spacesize(space):
    # Compute the number of possible combinations
    params = parameters(space)
    return np.prod([len(values) for values in params.values()])


def suggest(new_ids, domain, trials, seed):

    # Analyze the domain instance to find parameters
    params = parameters(domain.expr)

    # Compute all possible combinations
    s = [[(name, value) for value in values] for name, values in params.items()]
    values = list(itertools.product(*s))

    rval = []
    for _, new_id in enumerate(new_ids):
        # -- sample new specs, idxs, vals
        idxs = {name: np.array([new_id]) for name in params.keys()}
        vals = {name: np.array([value]) for name, value in values[new_id]}

        new_result = domain.new_result()
        new_misc = dict(tid=new_id, cmd=domain.cmd, workdir=domain.workdir)
        miscs_update_idxs_vals([new_misc], idxs, vals)
        rval.extend(trials.new_trial_docs([new_id],
                                          [None], [new_result], [new_misc]))
    return rval




