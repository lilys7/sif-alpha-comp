from typing import List, Dict, Union, Any, Callable
import logging
import itertools

import numpy as np
import pandas as pd

from infrastructure.backtesters import abstractbacktester as ab


class GridSearch:
    def __init__(
            self,
            backtester: ab.AbstractBacktester,
            alpha_mod,
            param_grid: Dict[str, List[Any]],
            score: Union[str, Callable] = 'return'
    ):
        """Performs exhaustive search over given parameters to find the best Alpha as evaluated
        by the score parameter

        Args:
            alpha_mod: Uninitialized alpha class
            param_grid: dictionary of parameters and lists of options
            score: scoring function for evaluation. Can specify string or pass custom callable func.
                   Currently supports:
                       'return': highest cumulative return

        Returns:
            Dictionary of parameters with single values corresponding to best parameters
        """
        self.backtester = backtester
        self.alpha_mod = alpha_mod

        params = param_grid.keys()
        options = param_grid.values()
        grid_iter = itertools.product(*options)
        self.grids = [dict(zip(params, i)) for i in grid_iter]
        self.alphas = [alpha_mod(**grid) for grid in self.grids]

        if isinstance(score, str):
            if score.casefold() == 'return':
                self.scorer = GridSearch.returns_eval
            else:
                raise NotImplementedError("score paramater currently only supports 'return'")
        elif callable(score):
            self.scorer = score
        else:
            raise AttributeError(f"score parameter must be string or callable, got {type(score)}. "
                                 f"Check documentation for additional details")

        self.grid_results = None
        self.best_param = None
        self.best_alpha = None

    @staticmethod
    def returns_eval(returns: pd.DataFrame, holdings: List[pd.DataFrame]) -> List:
        scores = returns.sum().values
        return scores

    def eval(self):
        logging.info('Getting returns and holdings for alphas')
        returns, holdings = self.backtester.backtest(self.alphas)
        scores = self.scorer(returns, holdings)
        best = int(np.argmax(scores))
        self.best_param = self.grids[best]
        self.best_alpha = self.alpha_mod(**self.best_param)

        self.grid_results = pd.DataFrame(self.grids)
        self.grid_results.columns = [f"param_{param}" for param in self.grid_results.columns]
        self.grid_results['params'] = self.grids
        self.grid_results['score'] = scores
