from typing import Callable, List, Optional, Tuple, Union

import numpy as np
import pandas as pd
import scipy.stats.mstats as mstats

np_output = Union[np.int32, np.int64, np.float32, np.float64, np.ndarray]


def rank(array: np.ndarray) -> np.ndarray:
    """Compute the ranking of a 1 x n array.
    The highest value in the array will be projected to 1.
    The lowest value in the array will be projected to 0.
    The rest of the ranking will be equally distributed between 0.0 and 1.0.

    Args:
        array: a 1 x n numpy.ndarray
    Returns:
        a 1 x n numpy.ndarray

    Examples:
        >>> rank([1,2,3,4,np.nan])
        array([0., 0.33333333, 0.66666667, 1.,nan])
        >>> rank([np.nan,np.nan])
        array([0, 0])
        >>> rank([np.nan,2,2,2,2])
        array([nan,  1.,  1.,  1.,  1.])
    """
    if np.sum(np.isnan(array)) == len(array):
        return array

    ranks = mstats.rankdata(np.ma.masked_invalid(array))
    ranks[ranks == 0] = np.nan
    if np.nanmin(ranks) != np.nanmax(ranks):
        ranks = (ranks - np.nanmin(ranks)) / (np.nanmax(ranks) - np.nanmin(ranks))
    else:
        ranks = ranks / np.nanmax(ranks)
    return ranks


def ts_rank(array: np.ndarray) -> np.ndarray:
    """Compute the ranking the row -1 in the m x n array.
    The highest value in the array will be projected to 1.
    The lowest value in the array will be projected to 0.
    The rest of the ranking will be equally distributed between 0.0 and 1.0.

    Args:
        array: a m x n numpy.ndarray

    Returns:
        a 1 x n numpy.ndarray

    Examples:
        >>> ts_rank([[1,2,3,4,5],
                     [6,7,np.nan,8,9],
                     [-1,np.nan,4,3,7]])
        array([0. , nan, 1. , 0. , 0.5])
    """
    ranks = mstats.rankdata(np.ma.masked_invalid(array), axis=0)
    ranks[ranks == 0] = np.nan
    nanmin = np.nanmin(ranks, axis=0)
    nanmax = np.nanmax(ranks, axis=0)
    ranks = np.array(
        [
            (ranks[-1, i] - nanmin[i]) / (nanmax[i] - nanmin[i])
            if nanmax[i] != nanmin[i]
            else ranks[-1, i] / nanmax[i]
            for i in range(ranks.shape[1])
        ]
    )
    return ranks


def weight(
        array: np.ndarray, universe: np.ndarray = None, clip: np.ndarray = None
) -> np.ndarray:
    """Scale values so their sum is 0 but absolute sum is 1

    Args:
        array: 1 x n numpy array of values
        universe: 1 x n numpy array of boolean values
        clip: tuple or None, representing upper and lower bound of weights,
               which values outside will clip to.
    Returns:
        1 x n array of weightings
    """
    if universe is not None:
        temp = array
        temp[~universe] = np.nan
    else:
        temp = array

    temp = temp - np.nanmin(temp)
    temp = temp - np.nanmean(temp)
    temp = temp / np.nansum(np.abs(temp))

    if clip is not None:
        temp = temp.clip(*clip)

    return np.nan_to_num(temp)


def weight_long(arr: np.ndarray, equal=False, axis=1) -> np.ndarray:
    """ By default, rescales values along axis such that the new values
    fall between 0 and 1 with a sum of 1

    If equal is enabled, all non-zero values are weighted equally such
    that they sum to 1 and all numbers below 0
    are set to 0.

    Args:
        arr: 1 x n numpy array of values
        equal: boolean parameter for scaling values
        axis: axis over to weigh values
    Returns:
        1 x n array of weightings
    """
    weighted = np.copy(arr)

    if equal:
        pos_mask = weighted > 0
        weighted[~pos_mask] = 0
        num_pos_elems = pos_mask.sum(axis=axis)
        weighted[pos_mask] = 1 / np.broadcast_to(num_pos_elems, weighted.shape)
    else:
        weighted = weighted - np.nanmin(weighted)
        total_sum = np.nansum(weighted, axis=axis)
        weighted = weighted / total_sum

    return weighted


def weight_short(arr: np.ndarray, equal=False, axis=1) -> np.ndarray:
    """By default, rescales values along axis such that the new values
    fall between -1 and 0 with a sum of -1

    If equal is enabled, all non-zero values are weighted equally such
    that they sum to -1 and all numbers above 0 are
    set to 0

    Args:
        arr: 1 x n numpy array of values
        equal: boolean parameter for scaling values
        axis: axis over to weigh values
    Returns:
        1 x n array of weightings
    """
    weighted = np.copy(arr)

    if equal:
        neg_mask = weighted < 0
        weighted[~neg_mask] = 0
        num_neg_elems = neg_mask.sum(axis=axis)
        weighted[neg_mask] = -1 / np.broadcast_to(num_neg_elems, weighted.shape)

    else:
        weighted = weighted - np.nanmin(weighted)
        total_sum = np.nansum(np.abs(weighted), axis=axis)
        weighted = np.negative(weighted / total_sum)

    return weighted


def weight_neutral(arr: np.ndarray, equal=False, axis=1) -> np.ndarray:
    """By default, rescales values along axis such that the new values
    fall between -1 and 1 with a sum of 0 and absolute sum of 1

    If equal is enabled, all positive values are weighted equally such
    that they sum to .5 and negative values are
    weighted equal to sum to -.5

    Args:
        arr: 1 x n numpy array of values
        equal: boolean parameter for scaling values
        axis: axis over to weigh values
    Returns:
        1 x n array of weightings
    """
    weighted = np.copy(arr)
    pos_mask = weighted > 0
    neg_mask = weighted < 0

    if equal:
        num_pos_elems = pos_mask.sum(axis=axis)
        num_neg_elems = neg_mask.sum(axis=axis)

        weighted[pos_mask] = 0.5 / np.broadcast_to(num_pos_elems, weighted.shape)
        weighted[neg_mask] = -0.5 / np.broadcast_to(num_neg_elems, weighted.shape)
    else:
        weighted = weighted - np.nanmin(weighted)
        weighted = weighted - np.nanmean(weighted)
        total_sum = np.nansum(np.abs(weighted), axis=axis)
        weighted = weighted / total_sum

    return weighted


def rolling_window(arr: np.ndarray, window: int) -> np.ndarray:
    """Creates 3D array from 2D array or 2D from 1D where indexes correspond to
    a rolling window from the 2D array

    Args:
        arr: m x n numpy array
        window: window size for roll
    Returns:
        (m - window + 1) x window x n numpy array

    Examples:
        >>> rolling_window([[52.95 60.63 88.42]
                            [52.93 60.31 88.01]
                            [51.92 61.99 87.07]
                            [51.83 63.21 87.07]
                            [51.74 63.39 88.33]], 3)
        array([[[52.95, 60.63, 88.42],
                [52.93, 60.31, 88.01],
                [51.92, 61.99, 87.07]],
               [[52.93, 60.31, 88.01],
                [51.92, 61.99, 87.07],
                [51.83, 63.21, 87.07]],
               [[51.92, 61.99, 87.07],
                [51.83, 63.21, 87.07],
                [51.74, 63.39, 88.33]]])
    """
    if arr.ndim == 1:
        temp = np.empty((arr.shape[0] - window + 1, window))
        for i in range(arr.shape[0] - window + 1):
            temp[i] = arr[i:i + window]
    elif arr.ndim == 2:
        temp = np.empty((arr.shape[0] - window + 1, window, arr.shape[1]))
        for i in range(arr.shape[0] - window + 1):
            temp[i] = arr[i:i + window, :]
    else:
        raise AttributeError("Only supports 1 or 2 dimensional arrays")
    return temp


def count(arr: np.ndarray, axis: int = 0) -> np_output:
    """Returns the count of non-NaN values in an array, along the specified axis

    Args:
        arr: np.ndarray, arr of values
        axis: axis to count values over
    Returns:
        1 dimension lower np.ndarray, or int
    """
    return (~np.isnan(arr)).sum(axis=axis)


def ret(arr: np.ndarray, window: int = 1, axis: int = 0) -> np.ndarray:
    """Computes return

    Args:
        arr: m x n numpy arr of values
        window: window to compute return over
        axis: axis to compute over
    Returns:
        m x n numpy array of returns where first [window] rows are nan
    """
    out = np.full_like(arr, fill_value=np.nan)
    out[window:] = np.nan_to_num(
        np.diff(arr, n=window, axis=axis) / arr[:-window]
    )
    return out


def sma(arr: np.ndarray, window: int, axis: int = 0) -> np.ndarray:
    """Computes simple moving average for array

    Args:
        arr: m x n numpy array
        window: window to compute average over
        axis: axis to roll over when computing average
    Returns:
        m x n numpy array where the first window - 1 rows are nan

    Examples:
        >>> sma([[1., 3., 4.],
                 [2., 5., 2.],
                 [3., 4., 6.],
                 [4., 7., 9.],
                 [5., 8., 2.]])
        array([[nan, nan, nan],
               [nan, nan, nan],
               [2., 4., 4.],
               [3., 5.33333, 5.66666],
               [4., 6.33333, 5.66666]])
    """
    prev = np.cumsum(arr, axis=axis)
    prev[window:] = prev[window:] - prev[:-window]
    prev[window - 1:] = prev[window - 1:] / window
    prev[:window - 1] = np.nan
    return prev


def pasteurize(
        arr: np.ndarray, universe: np.ndarray, fill_val=np.nan
) -> np.ndarray:
    """Replaces values in arr array to nan where corresponding universe value is
    false. Note that all values will be converted to floats if not already
    because nan values are of float type

    Args:
        arr: m x n numpy array of values
        universe: m x n numpy array of booleans
        fill_val: value to replace false entries with
    Returns:
         returns arr where values have been replaced by nan

    Examples:
        >>> pasteurize([[1, 2, 3],
                        [4, 5, 6],
                        [7, 8, 9]],
                       [[True, False, True],
                        [True, True, False],
                        [False, False, True]])
        array([[ 1., nan,  3.],
               [ 4.,  5., nan],
               [nan, nan,  9.]])
    """
    temp = arr.astype(float)
    temp[~universe] = fill_val
    return temp


def pasteurize_dict(
        data: dict, universe: np.ndarray, fill_val=np.nan, type_: type = float
) -> dict:
    """Pasteurizes and converts to numpy [type] array, all the dataframes in the
    data dictionary

    Args:
        data: dictionary of  m x n dataframes
        universe: m x n numpy array of booleans
        fill_val: value to replace false entries with
        type_: type to convert dataframe values to
    Returns:
        dictionary of pasteurized m x n numpy arrays of type [type_]
    """
    pasteurized = {}
    for name, table in data.items():
        pasteurized[name] = pasteurize(
            data[name].astype(type_).values, universe, fill_val
        )
    return pasteurized


def sum_(arr: np.ndarray, axis: int = 0) -> np_output:
    """Computes sum, ignoring nan values, along specified axis

    Args:
        arr: any dimensional numpy array
        axis: integer specifying axis to compute sum over
    Returns:
        1 degree lower numpy array of sum values
    """
    return np.nansum(arr, axis=axis)


def mean(arr: np.ndarray, axis: int = 0) -> np_output:
    """Computes mean, ignoring nan values, along specified axis

    Args:
        arr: any dimensional numpy array
        axis: integer specifying axis to compute mean over
    Returns:
        1 degree lower numpy array of mean values
    """
    return np.nanmean(arr, axis=axis)


def median(arr: np.ndarray, axis: int = 0) -> np_output:
    """Computes median, ignoring nan values, along specified axis

    Args:
        arr: any dimensional numpy array
        axis: integer specifying axis to compute median over
    Returns:
        1 degree lower numpy array of median values
    """
    return np.nanmedian(arr, axis=axis)


def std(arr: np.ndarray, axis: int = 0) -> np_output:
    """Computes standard deviation, ignoring nan values, along specified axis

    Args:
        arr: any dimensional numpy array
        axis: integer specifying axis to compute standard deviation over
    Returns:
        1 degree lower numpy array of standard deviation values
    """
    return np.nanstd(arr, axis=axis)


def zscore(arr: np.ndarray, axis: int = 0) -> np_output:
    """Transforms values to zscore values, along a specified axis

    Args:
        arr: any dimensional numpy array
        axis: integer specifying axis to compute zscore over
    Returns:
        1 degree lower numpy array of zscore values
    """
    std_dev = std(arr, axis)
    if isinstance(std_dev, float) and std_dev == 0:
        return np.where(np.isnan(arr), np.nan, 0)
    else:
        return (arr - mean(arr, axis)) / std_dev


def maximum(arr: np.ndarray, axis: int = 0) -> np_output:
    """Finds maximum, ignoring nan values, along a specified axis

    Args:
        arr: any dimensional numpy array
        axis: integer specifying axis to find max for
    Returns:
        1 degree lower numpy array of max values
    """
    return np.nanmax(arr, axis=axis)


def minimum(arr: np.ndarray, axis: int = 0) -> np_output:
    """Finds minimum, ignoring nan values, along a specified axis

    Args:
        arr: any dimensional numpy array
        axis: integer specifying axis to find min for
    Returns:
        1 degree lower numpy array of min values
    """
    return np.nanmin(arr, axis=axis)


def ts_mean(arr: np.ndarray, n: int) -> np.ndarray:
    """Computes mean, ignoring nan values, across time

    Args:
        arr: m x n numpy array
        n: integer value of number of days to compute mean over
    Returns:
        1 x m numpy array of mean values
    """
    return mean(arr[-n:])


def ts_median(arr: np.ndarray, n: int) -> np.ndarray:
    """Computes median, ignoring nan values, across time

    Args:
        arr: m x n numpy array
        n: integer value of number of days to compute median over
    Returns:
        1 x m numpy array of median values
    """
    return median(arr[-n:])


def ts_max(arr: np.ndarray, n: int) -> np.ndarray:
    """Finds max, ignoring nan values, across time

    Args:
        arr: m x n numpy array
        n: integer value of number of days to find max for
    Returns:
        1 x m numpy array of max values
    """
    return maximum(arr[-n:])


def ts_min(arr: np.ndarray, n: int) -> np.ndarray:
    """Finds min, ignoring nan values, across time

    Args:
        arr: m x n numpy array
        n: integer value of number of days to find min over
    Returns:
        1 x m numpy array of min values
    """
    return minimum(arr[-n:])


def group_func(
        arr: np.ndarray, group: np.ndarray, func: Callable, **kwargs
) -> np.ndarray:
    """Compute the [func] of a 1 x n array in each group.

    Args:
        arr: 1 x n numpy array of values
        group: 1 x n numpy array of corresponding groups
        func: function to apply to each group
    Returns:
        1 x n numpy array of computed values for the given function
    """
    group = np.array(group)
    values = np.empty_like(arr)
    values[pd.isnull(group)] = np.nan
    for eachgroup in np.unique(group[~pd.isnull(group)]):
        values[group == eachgroup] = func(arr[group == eachgroup], **kwargs)
    return values


def group_summarize_func(
        arr: np.ndarray, group: np.ndarray, func: Callable, **kwargs
) -> np.ndarray:
    """Computes the [func] of a 1 x n array in each group.
    Should only be used with summary functions (i.e. mean, sum, std).
    Outputs different shape than group_func.

    Args:
        arr: 1 x n numpy array of values
        group: 1 x n numpy array of corresponding groups
        func: summary function to apply to each group
    Returns:
        1 x UNIQUE_GROUPS numpy array of computed values for the given summary
        function. sorted(unique_groups) order
    """
    group = np.array(group)
    unique_groups = np.unique(group[~pd.isnull(group)])
    values = np.array([func(arr[group == eachgroup], **kwargs) for eachgroup in unique_groups])
    return values


def group_rank(arr: np.ndarray, group: np.ndarray) -> np.ndarray:
    """Compute the rank for each value in a 1 x n array in separated groups.

    Args:
        arr: 1 x n numpy array of values
        group: 1 x n numpy array of corresponding groups
    Returns:
        1 x n numpy array of mean value for each group
    """
    return group_func(arr, group, rank)


def group_sum(arr: np.ndarray, group: np.ndarray) -> np.ndarray:
    """Compute the sum of a 1 x n array in each group.

    Args:
        arr: 1 x n numpy array of values
        group: 1 x n numpy array of corresponding groups
    Returns:
        1 x n numpy array of sum value for each group
    """
    return group_func(arr, group, sum_)


def group_mean(arr: np.ndarray, group: np.ndarray) -> np.ndarray:
    """Compute the mean of a 1 x n array in each group.

    Args:
        arr: 1 x n numpy array of values
        group: 1 x n numpy array of corresponding groups
    Returns:
        1 x n numpy array of mean value for each group
    """
    return group_func(arr, group, mean)


def group_median(arr: np.ndarray, group: np.ndarray) -> np.ndarray:
    """Compute the median of a 1 x n array in each group.

    Args:
        arr: 1 x n numpy array of values
        group: 1 x n numpy array of corresponding groups
    Returns:
        1 x n numpy array of median value for each group
    """
    return group_func(arr, group, median)


def group_std(arr: np.ndarray, group: np.ndarray) -> np.ndarray:
    """Compute the standard deviation of a 1 x n array in each group.

    Args:
        arr: 1 x n numpy array of values
        group: 1 x n numpy array of corresponding groups
    Returns:
        1 x n numpy array of standard deviation value for each group
    """
    return group_func(arr, group, std)


def group_zscore(arr: np.ndarray, group: np.ndarray) -> np.ndarray:
    """Compute the Z score for each value in a 1 x n array in separated groups.

    Args:
        arr: 1 x n numpy array of values
        group: 1 x n numpy array of corresponding groups
    Returns:
        1 x n numpy array of Z score value for each group
    """
    return group_func(arr, group, zscore)


def group_max(arr: np.ndarray, group: np.ndarray) -> np.ndarray:
    """Compute the max of a 1 x n array in each group.

    Args:
        arr: 1 x n numpy array of values
        group: 1 x n numpy array of corresponding groups
    Returns:
        1 x n numpy array of max value for each group
    """
    return group_func(arr, group, maximum)


def group_min(arr: np.ndarray, group: np.ndarray) -> np.ndarray:
    """Compute the min of a 1 x n array in each group.

    Args:
        arr: 1 x n numpy array of values
        group: 1 x n numpy array of corresponding groups
    Returns:
        1 x n numpy array of min value for each group
    """
    return group_func(arr, group, minimum)


def decay_exp(arr: np.ndarray, rate: float, n: int) -> np.ndarray:
    """Computes the exponential decay of an m x n array

    Args:
        arr: m x n numpy array of values
        rate: decay rate (0, 1)
        n: number of lookback days for decay to compute over
    Returns: same shape numpy array with exponential decay values

    Examples:
        >>> decay_exp(np.array([[1, 8, 4],
                                [2, 7, -2],
                                [3, 6, 5],
                                [4, 5, 3],
                                [5, 4, -1],
                                [6, 3, 0],
                                [7, 2, 5],
                                [8, 1, 9]]))
        array([[   nan    nan    nan]
               [   nan    nan    nan]
               [ 5.049 16.902  5.796]
               [ 7.488 14.463  5.292]
               [ 9.927 12.024  5.175]
               [12.366  9.585  1.377]
               [14.805  7.146  3.771]
               [17.244  4.707 12.15 ]])
    """
    arr = arr.astype(float)
    counter = 0
    temp = np.full_like(arr.shape[1], 0)
    result = np.full_like(arr, np.nan)
    while counter < n:
        temp = temp + arr[counter]
        temp = temp * rate
        counter += 1
    result[counter - 1] = temp
    while counter < arr.shape[0]:
        temp -= rate ** n * arr[counter - n]
        temp += arr[counter]
        temp *= rate
        result[counter] = temp
        counter += 1
    return result


def beta(x: np.ndarray, y: np.ndarray, window: int) -> np.ndarray:
    """Computes rolling beta value against base_returns

    Args:
        x: n x m numpy array of [x, y] values
        y: m x 1 numpy array of y values
        window: window size to compute beta lookback for
    Returns:
        m x n numpy array of beta values where first [window] rows are computed
        using expanding rolling window (calculated on data available)
    """
    beta_dp = np.empty_like(x)
    sum_x = x[0, :]
    sum_y = y[0]
    sum_xy = x[0, :] * y[0]
    sum_x2 = x[0, :] ** 2

    for i in range(1, beta_dp.shape[0]):
        if i > window:
            sum_x = sum_x + x[i, :] - x[i - window, :]
            sum_y = sum_y + y[i] - y[i - window]
            sum_xy = sum_xy + x[i, :] * y[i] - x[i - window, :] * y[i - window]
            sum_x2 = sum_x2 + x[i, :] ** 2 - x[i - window, :] ** 2
            beta_dp[i, :] = np.divide(
                (window * sum_xy - sum_x * sum_y),
                (window * sum_x2 - sum_x ** 2),
            )
        else:
            sum_x = sum_x + x[i, :]
            sum_y = sum_y + y[i]
            sum_xy = sum_xy + x[i, :] * y[i]
            sum_x2 = sum_x2 + x[i, :] ** 2
            beta_dp[i, :] = np.divide(
                (i * sum_xy - sum_x * sum_y), (i * sum_x2 - sum_x ** 2)
            )
    return beta_dp


def bins(
        arr: np.ndarray, n: int = 10, labels: Optional[List[str]] = None
) -> np.ndarray:
    """Computes the bin for each value

    Args:
        arr: 1 x n numpy array
        n: number of bins to split group into
        labels: [optional] list of bin names
    Returns:
        1 x n numpy array with values corresponding to bins
        dtype is string if labels are given, int otherwise

    Examples:
        >>> bins([0, 10, 20, 30, 40, 50, 60, 70, 80, 90], 5)
        array([1, 1, 2, 2, 3, 3, 4, 4, 5, 5])
    """
    percentiles = np.arange(0, 100, 100 / n)
    cutoffs = np.percentile(arr, percentiles)
    out = np.digitize(arr, cutoffs)
    if labels is not None:  # convert bins to label names if labels are given
        lab_dict = dict(zip(range(1, n + 1), labels))
        return pd.Series(out).replace(lab_dict).values
    else:
        return out


def neutralize(arr: np.ndarray, axis: int = 0) -> np.ndarray:
    """Sets mean of m x n array to 0 along axis

    Args:
        arr: m x n numpy array of values
        axis: axis to neutralize over

    Returns:
        m x n numpy array
    """
    return arr - mean(arr, axis)


def group_neutralize(arr: np.ndarray, group: np.ndarray) -> np.ndarray:
    """Neutralizes the values as separated groups with means of 0 each

    Args:
        arr: 1 x n numpy array of values
        group: 1 x n numpy array of corresponding groups
    Returns:
        1 x n numpy array of Z score value for each group
    """
    return group_func(arr, group, neutralize)


def argmin(arr: np.ndarray, axis: int = 0) -> np.ndarray:
    """Returns the index of the lowest value

    Args:
        arr: any dimensional numpy array
        axis: axis to find minimum over
    Returns:
        1 degree lower numpy array
    """
    return np.nanargmin(arr, axis=axis)


def argmax(arr: np.ndarray, axis: int = 0) -> np.ndarray:
    """Returns the index of the highest value

    Args:
        arr: any dimensional numpy array
        axis: axis to find maximum over
    Returns:
        1 degree lower numpy array
    """
    return np.nanargmax(arr, axis=axis)


def winsorize(
        arr: np.ndarray,
        limits: Tuple[float, float] = (0.05, 0.95),
        method: str = 'nan',
        axis: int = 0,
) -> np.ndarray:
    """Performs winsorization on numpy array

    Args:
        arr: any dimensional numpy array of values
        limits: lower and upper percentile values to winsorize
        method: {'nan', 'squeeze', 'mean', 'median'}
                'nan' replaces values out of bounds with nan
                'squeeze' replaces values with max/min value of the cutoff
                'mean' replace values with the mean without them
                'median' replaces values with the median without them
        axis: axis to winsorize over
    Returns:
        same dimensional numpy array with values winsorized
    """
    cutoffs = np.percentile(arr, limits, axis=axis)
    lower = arr < cutoffs[0]
    upper = arr > cutoffs[1]
    if method == 'nan':
        arr[lower] = np.nan
        arr[upper] = np.nan
    elif method == 'squeeze':
        arr[lower] = cutoffs[0]
        arr[upper] = cutoffs[1]
    elif method == 'mean' or method == 'median':
        arr[lower] = np.nan
        arr[upper] = np.nan
        val = (
            mean(arr, axis=axis) if method == 'mean' else median(arr, axis=axis)
        )
        arr[lower] = val
        arr[upper] = val
    else:
        raise ValueError("Method must either be 'nan', 'squeeze', or 'mean'")
    return arr


def group_winsorize(
        arr: np.ndarray,
        group: np.ndarray,
        limits: Tuple[float, float] = (0.05, 0.95),
        method: str = 'nan',
) -> np.ndarray:
    """Performs winsorization as separated groups

    Args:
        arr: 1 x n numpy array of values
        group: 1 x n numpy array of corresponding groups
        limits: lower and upper percentile values to winsorize
        method: {'nan', 'squeeze', 'mean', 'median'}
                'nan' replaces values out of bounds with nan
                'squeeze' replaces values with max/min value of the cutoff
                'mean' replace values with the mean without them
                'median' replaces values with the median without them
    Returns:
        1 x n numpy array with values winsorized within groups
    """
    return group_func(arr, group, winsorize, limits=limits, method=method)


class RollingWindow:
    """Creates memory efficient emulation of rolling window for
     numpy arrays or pandas series/dataframes"""

    def __init__(self, arr, window, axis=0):
        """Initializes rolling window object

        Args:
            arr: Given data to create rolling window for
            window: size of rolling window
            aixs: axis to roll over
        """
        if not isinstance(arr, (np.ndarray, pd.Series, pd.DataFrame)):
            raise AttributeError("RollingWindow only supports numpy arrays, pandas series, or"
                                 f"pandas dataframes, got {type(arr)}")
        if axis >= len(arr.shape):
            raise IndexError(f"Axis out of bounds for {type(arr)} with shape {arr.shape}")
        if window > arr.shape[axis]:
            raise AttributeError(f"Window size is greater axis size for axis {axis} "
                                 f"with size {arr.shape[axis]}")
        self.arr = arr
        self.window = window
        self.axis = axis

        # Create array of slices equal to each respective axis
        self.slices = [slice(0, self.arr.shape[i]) for i in range(self.arr.ndim)]

    def __getitem__(self, key):
        """Overrides basic indexing to emulate rolling window

        Args:
            key: integer representing index of window

        Returns:
            type(self.arr) with size of window
        """
        if not isinstance(key, int):
            raise ValueError("RollingWindow only supports integer slicing")
        if key >= len(self):
            raise IndexError(
                f"index {key} is out of bounds for axis {self.axis} with size {len(self)}")

        # Update appropriate slice corresponding to selected axis with key and window size
        self.slices[self.axis] = slice(key, key + self.window)
        if isinstance(self.arr, np.ndarray):
            return self.arr[tuple(self.slices)]
        elif isinstance(self.arr, (pd.DataFrame, pd.Series)):
            return self.arr.iloc[tuple(self.slices)]

    def __len__(self):
        """Overrides length method to give number of windows in object"""
        return self.arr.shape[self.axis] - self.window + 1

    def __iter__(self):
        self.idx = 0
        return self

    def __next__(self):
        """Overrides next method to give the next window in iteration"""
        if self.idx < len(self):
            temp = self.__getitem__(self.idx)
            self.idx += 1
            return temp
        else:
            raise StopIteration
