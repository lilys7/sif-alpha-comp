import numpy as np
import pandas as pd
import pytest

from sif.insights import alpha_search


def test_apply_metric_func(sample_mbt):
    def sum_func(a, b):
        return a.sum() + b.sum().sum()

    ret, hold = sample_mbt
    true = [i.sum() + j.sum().sum() for i, j in zip(ret.values.T, hold)]

    func_no_kwargs = alpha_search.apply_metric_func(sum_func)
    assert func_no_kwargs(ret, hold) == true

    func_with_kwargs = alpha_search.apply_metric_func(sum_func, ('a', 'b'))
    assert func_with_kwargs(ret, hold) == true

    def single_sum(a):
        return a.sum().sum()

    func_single = alpha_search.apply_metric_func(single_sum, ('a', None))
    np.testing.assert_allclose(func_single(ret, hold), ret.sum().values)

    func_single = alpha_search.apply_metric_func(single_sum, (None, 'a'))
    assert func_single(ret, hold) == [h.sum().sum() for h in hold]


def test_map_score_str():
    for name, func in alpha_search.EVAL_FUNCS.items():
        assert alpha_search.map_score_str(name) is func

    with pytest.raises(AttributeError):
        alpha_search.map_score_str('NOT A VALID FUNCTION NAME')


def test_map_score_dict(seed):
    np.random.seed(seed)

    # Random string or callables
    functions = [i if np.random.random() > .5 else j for i, j in alpha_search.EVAL_FUNCS.items()]
    score_dict = {func: np.random.random() for func in functions}
    output = alpha_search.map_score_dict(score_dict)
    assert all(callable(func) for func in output)

    all_str = list(alpha_search.EVAL_FUNCS.keys())
    score_dict = {func: np.random.random() for func in all_str}
    output = alpha_search.map_score_dict(score_dict)
    assert all(callable(func) for func in output)

    all_callable = list(alpha_search.EVAL_FUNCS.values())
    score_dict = {func: np.random.random() for func in all_callable}
    output = alpha_search.map_score_dict(score_dict)
    assert all(callable(func) for func in output)

    bad_dict = output
    bad_dict[42] = .5
    with pytest.raises(AttributeError):
        alpha_search.map_score_dict(bad_dict)
