import datetime
import math
from typing import Any, Callable, Iterable, List, Optional, Tuple, Union

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from bottleneck import nanargmax, nanmean, nanstd, nansum
from scipy import stats

import siftools.operators as op

np_or_ser = Union[np.ndarray, pd.Series]
array_like = Union[List, Tuple, List[List], List[Tuple], Tuple[List],
                   Tuple[Tuple], np.ndarray, pd.Series, pd.DataFrame]


def rolling_metric(data: array_like, func: Callable, window: int,
                   benchmark_data: Optional[array_like] = None,
                   arg_name: Optional[str] = None, **kwargs) -> np_or_ser:
    """Computes metric over a rolling window

    Args:
        data: array-like, data to be used in rolling window
        func: callable, metric calculation function
        window: size of window for rolling
        benchmark_data: array-like, extra arg needed for benchmark functions.
                        Must be same shape as data and first too args of func
                        must be func(data, benchmark_data)
        arg_name: argument name to pass in data for function.
                  Default: None, data is passed is as first argument
        kwargs: additional arguments passed through to func
    Returns:
        np.ndarray or pd.Series with metric values computed from rolling window
    """
    if data.shape[0] <= window:
        return np.full(window, np.nan)

    arr = np.array(data)
    rolling_arr = op.rolling_window(arr, window=window)
    out = np.empty(arr.shape[0] - window + 1)

    if benchmark_data is not None:
        if arg_name is not None:
            raise AttributeError(
                "Cannot specify argument name when using benchmark data."
            )
        mkt_arr = np.asanyarray(benchmark_data)
        rolling_mkt = op.rolling_window(mkt_arr, window=window)
        for i, (arr_window, mkt_window) in enumerate(
            zip(rolling_arr, rolling_mkt)
        ):
            out[i] = func(arr_window, mkt_window, **kwargs)
    else:
        for i, arr_window in enumerate(rolling_arr):
            if arg_name is not None:
                out[i] = func(**{arg_name: arr_window}, **kwargs)
            else:
                out[i] = func(arr_window, **kwargs)

    if isinstance(data, (pd.Series, pd.DataFrame)):
        pd_index = data.index[window-1:]
        out = pd.Series(data=out, index=pd_index)

    return out


def up(data: array_like, func: Callable, threshold: Any = 0.0,
       arg_name: Optional[str] = None, fill_val: Any = np.nan, **kwargs):
    """Applies function to only positive values of data

    Args:
        data: array_like, positive evaluated as data.__gt__(threshold)
        func: callable, must take data as first argument
        threshold: cutoff for evaluating positive values, default 0
        arg_name: argument name to pass in data for function.
                  Default: None, data is passed is as first argument
        fill_val: Value to replace negatives with in order  to "void" them in
                  the func call, default is np.nan
        kwargs: additional arguments passed through to func
    Returns:
        result of calling func on positive values of data
    """
    arr = np.array(data)
    mask = arr < threshold
    if mask.all():
        raise ValueError(
            "All values in arr are negative, cannot perform"
            " function on all voided array."
        )
    arr[mask] = fill_val  # replace negative values with nan
    if arg_name is not None:
        return func(**{arg_name: arr}, **kwargs)
    else:
        return func(arr, **kwargs)


def down(data: array_like, func: Callable, threshold=0.0,
         arg_name: Optional[str] = None, fill_val=np.nan, **kwargs):
    """Applies function to only negative values of data

    Args:
        data: array_like, negative evaluated as data.__lt__(threshold)
        func: callable, must take data as first argument
        threshold: cutoff for evaluating negative values, default 0
        arg_name: argument name to pass in data for function.
                        Default: None, data is passed is as first argument
        fill_val: Value to replace negatives with in order  to "void" them in
                  the func call
        kwargs: additional arguments passed through to func
    Returns:
        result of calling func on negative values of data
    """
    arr = np.array(data)
    mask = arr > threshold
    if mask.all():
        raise ValueError(
            "All values in arr are positive, cannot perform"
            " function on all voided array."
        )
    arr[mask] = fill_val  # replace positive values with nan
    if arg_name is not None:
        return func(**{arg_name: arr}, **kwargs)
    else:
        return func(arr, **kwargs)


def load_holdings(path: str = 'random_holdings.csv',
                  date_col: str = 'date') -> pd.DataFrame:
    """Loads holdings from csv

    Args:
        path: path to file for holdings
        date_col: date column of in csv
    Returns:
        dataframe of holdings
    """
    return pd.read_csv(path, index_col=date_col, parse_dates=[date_col])


def daily_return(holdings: array_like, close_data: array_like) -> np_or_ser:
    """Computes daily returns from daily holdings

    Args:
        holdings: m x n numpy array of daily stock holdings
        close_data: m x n numpy array of corresponding daily
                    closing prices for stocks
    Returns:
        (m - 1) x n array of daily returns
    """
    holdings_arr = np.array(holdings)
    close_arr = np.array(close_data)
    returns = np.nan_to_num(np.diff(close_arr, n=1, axis=0) / close_arr[:-1])
    daily_returns = (holdings_arr * returns).sum(axis=1)
    if isinstance(holdings, pd.DataFrame):
        daily_returns = pd.Series(daily_returns, index=holdings.index)
    return daily_returns


def grouped_daily_returns(
    holdings: array_like, close_data: array_like, groups: np.ndarray
) -> Union[np.ndarray, pd.DataFrame]:
    """Computes the daily returns, separated by group

    Args:
        holdings: m x n numpy array of daily stock holdings
        close_data: m x n numpy array of corresponding daily
                    closing prices for stocks
        groups: 1 x n numpy array of corresponding groups
    Returns:
        m x UNIQUE_GROUPS numpy array of daily returns for each group
    """
    holdings_arr = np.array(holdings)
    close_arr = np.array(close_data)
    returns = np.nan_to_num(np.diff(close_arr, n=1, axis=0) / close_arr[:-1])
    weighted_returns = holdings_arr * returns

    group_returns = np.full(
        (weighted_returns.shape[0], np.unique(groups).shape[0]),
        fill_value=np.nan,
    )
    for i, ret in enumerate(weighted_returns):
        group_returns[i] = np.array(
            op.group_summarize_func(ret, groups, op.sum_)
        )
    if isinstance(holdings, pd.DataFrame):
        group_returns = pd.DataFrame(
            group_returns, index=holdings.index, columns=np.unique(groups)
        )

    return group_returns


def long_count(holdings: array_like) -> np_or_ser:
    """Computes the number of positive holdings daily

    Args:
        holdings: dataframe of daily stock holdings
    Returns:
        pandas series of daily positive holdings
    """
    arr = np.array(holdings)
    # Count number of weights in each row greater than 0
    long_counts = (arr > 0).sum(axis=1)
    if isinstance(holdings, pd.DataFrame):
        long_counts = pd.Series(long_counts, index=holdings.index)
    return long_counts


def short_count(holdings: array_like) -> np_or_ser:
    """Computes the number of negative holdings daily

    Args:
        holdings: dataframe of daily stock holdings
    Returns:
        pandas series of daily negative holdings
    """
    arr = np.array(holdings)
    # Count number of weights in each row less than 0
    short_counts = (arr < 0).sum(axis=1)
    if isinstance(holdings, pd.DataFrame):
        short_counts = pd.Series(short_counts, index=holdings.index)
    return short_counts


def alpha_and_beta(
    daily_returns: array_like, mkt_returns: array_like
) -> Tuple[np.float64, np.float64]:
    """Computes alpha and beta against market returns using linear fit

    Args:
        daily_returns: series/array of portfolio returns
        mkt_returns: series/array of market returns
    Returns:
        float tuple: (alpha, beta)
    """
    daily_arr = np.array(daily_returns)
    mkt_arr = np.array(mkt_returns)
    model = stats.linregress(mkt_arr, daily_arr)
    beta_, alpha_ = model[:2]
    return alpha_, beta_


def alpha(daily_returns: array_like, mkt_returns: array_like) -> np.float64:
    """Computes alpha against market returns using linear fit

    Args:
        daily_returns: series/array of portfolio returns
        mkt_returns: series/array of market returns
    Returns:
        alpha value (float)
    """
    return alpha_and_beta(daily_returns, mkt_returns)[0]


def beta(daily_returns: array_like, mkt_returns: array_like) -> np.float64:
    """
    Computes beta against market returns using linear fit
    :param daily_returns: series/array of portfolio returns
    :param mkt_returns: series/array of market returns
    :return: beta value (float)
    """
    return alpha_and_beta(daily_returns, mkt_returns)[1]


def max_drawdown(
    daily_returns: array_like, indexes: bool = False
) -> Union[np.float64, Tuple[np.float64, int, int]]:
    """Evaluates the maximum drawdown over the entire period of return

    Args:
        daily_returns: series of daily returns
        indexes: Whether or not to return indexes
                 Default False: return drawdown, np.float64
                 True: return tuple (drawdown, start_index, end_index)
    Returns:
        maximum drawdown percentage (float)
    """
    arr = np.array(daily_returns)
    cumulative_returns = np.nancumsum(arr)

    # index of trough of the maximum difference (peak to trough)
    drawdown_end = nanargmax(
        np.maximum.accumulate(cumulative_returns) - cumulative_returns
    )

    # Bug with numpy where argmax from drawdown_end returns corresponding index
    # as if object was not grouped, but then uses 1-n indexes for slicing which
    # causes drawdowns to be reversed in some cases.
    drawdown_end %= cumulative_returns.shape[0]

    # Index of peak (max value up to trough)
    try:
        drawdown_start = nanargmax(
            cumulative_returns[:drawdown_end % cumulative_returns.shape[0]]
        )
    except KeyError:
        return np.nan
    except ValueError:
        return np.nan

    # Computes percentage change as decimal value
    change = (
        cumulative_returns[drawdown_end] - cumulative_returns[drawdown_start]
    ) / (cumulative_returns[drawdown_start] + 1)
    if indexes:
        return change, drawdown_start, drawdown_end
    else:
        return change


def sharpe_ratio(daily_returns: array_like,
                 rf: Optional[Union[float, np_or_ser]] = None,
                 annualized: bool = False) -> np.float64:
    """Computes sharpe ratio accounting for risk-free rate

    Args:
        daily_returns: series of daily returns
        rf: parameter allowing one to specify what to use as risk free rate (daily-rate)
        annualized: optional boolean param allowing one to specify whether or not to annualize the ratio
    Returns:
        sharpe ratio (float)
    """
    # If annualized is set to true, we change the scale factor to sqrt(252) to
    # annualize our ratio. Otherwise, we keep it as 1 to make no change
    scale_factor = math.sqrt(252) if annualized else 1

    np_daily_returns = np.array(daily_returns)

    try:
        if rf is None:
            # Check if user passed a risk free rate in, if no risk free rate was
            # supplied, we assume rf is 0
            return (
                nanmean(np_daily_returns) / nanstd(np_daily_returns)
            ) * scale_factor
        else:
            # Else we return Sharpe ratio calculated using rf
            return (
                nanmean((np_daily_returns - rf)) / nanstd(np_daily_returns - rf)
            ) * scale_factor
    except ZeroDivisionError:
        return np.nan


def sortino_ratio(daily_returns: array_like, target_return: float = 0,
                  rf: Optional[Union[float, np_or_ser]] = None,
                  annualized: bool = False) -> np.float64:
    """Computes sortino ratio according to the procedure from:
    http://www.sunrisecapital.com/wp-content/uploads/2014/06/Futures_Mag_Sortino_0213.pdf

    Args:
        daily_returns: series of daily returns
        target_return: specify a target return, defaults to 0
        rf: specify what to use as risk free rate (daily-rate)
        annualized: whether or not to annualize the ratio
    Returns:
        sortino ratio (float)
    """
    # "The target downside deviation is defined as the rootmean-square,
    # or RMS, of the deviations of the realized return’s underperformance
    # from the target return where all returns above the target return are
    # treated as underperformance of 0."

    # If annualized is set to true, we change the scale factor to sqrt(252)
    # to annualize our ratio Otherwise, we keep it as 1 to make no change
    scale_factor = math.sqrt(252) if annualized else 1

    np_daily_returns = np.array(daily_returns)
    downside_std = down(np_daily_returns, nanstd, target_return)

    # Sortino ratio defined as:
    # (average_return - target_return) / target_downside_deviation
    try:
        if rf is None:
            # Check if user passed a risk free rate in, if no risk free rate was
            # supplied, we assume rf is 0
            return (nanmean(np_daily_returns) / downside_std) * scale_factor
        else:
            # Else we return Sortino ratio calculated using rf
            return (
                nanmean((np_daily_returns - rf)) / downside_std
            ) * scale_factor
    except ZeroDivisionError:
        return np.nan


def calmar_ratio(daily_returns: array_like) -> np.float64:
    """Calculates Calmar ratio defined as annual return divided by maximum
    drawdown over full period

    More information at: https://en.wikipedia.org/wiki/Calmar_ratio

    Args:
        daily_returns: array-like, daily return values
    Returns:
        computed ratio value
    """
    arr = np.array(daily_returns)
    return (nanmean(arr) * 252) / max_drawdown(arr)


def information_ratio(
    daily_returns: array_like, market_returns: array_like
) -> np.float64:
    """Calculates information ratio defined as difference in returns divided by
    the tracking error of returns

    More information at:
    https://www.investopedia.com/terms/i/informationratio.asp

    Args:
        daily_returns: array-like, daily return values
        market_returns: array-like, market or benchmark return values
    Returns:
        computed ratio value
    """
    daily_arr = np.array(daily_returns)
    mkt_arr = np.array(market_returns)
    diff = daily_arr - mkt_arr
    return nanmean(diff) / nanstd(diff)


def tail_ratio(daily_returns: array_like, q: float = 0.05) -> np.float64:
    """Calculates tail ratio defined as q% percentile of returns divided by
    (1-q)% percentile of returns

    Args:
        daily_returns:
        q: float, 0-1 of lower percentile
    Returns:
        computed ratio value
    """
    arr = np.array(daily_returns)
    q *= 100
    lower, upper = np.percentile(arr, (q, 100 - q))
    return upper / lower


def market_capture_ratio(
    daily_returns: array_like, market_returns: array_like
) -> np.float64:
    """Calculates market capture ratio defined as ratio of returns between
    portfolio and some benchmark

    More information at:
    https://www.morningstar.com/InvGlossary/upside-downside-capture-ratio.aspx

    Args:
        daily_returns: array-like, daily return values
        market_returns: array-like, market or benchmark return values
    Returns:
        computed ratio value
    """
    daily_arr = np.array(daily_returns)
    mkt_arr = np.array(market_returns)
    return nansum(daily_arr) / nansum(mkt_arr)


def up_capture(
    daily_returns: array_like, market_returns: array_like
) -> np.float64:
    """ Calculates upside market capture ratio defined as ratio of positive
    returns between portfolio and some benchmark

    More information at:
    https://www.morningstar.com/InvGlossary/upside-downside-capture-ratio.aspx

    Args:
        daily_returns: array-like, daily return values
        market_returns: array-like, market or benchmark return values
    Returns:
        computed ratio value
    """
    daily_arr = np.array(daily_returns)
    mkt_arr = np.array(market_returns)
    return up(daily_arr, nansum) / up(mkt_arr, nansum)


def down_capture(
    daily_returns: array_like, market_returns: array_like
) -> np.float64:
    """Calculates downside market capture ratio defined as ratio of
    negative returns between portfolio and some benchmark

    More information at:
    https://www.morningstar.com/InvGlossary/upside-downside-capture-ratio.aspx

    Args:
        daily_returns: array-like, daily return values
        market_returns: array-like, market or benchmark return values
    Returns:
        computed ratio value
    """
    daily_arr = np.array(daily_returns)
    mkt_arr = np.array(market_returns)
    return down(daily_arr, nansum) / down(mkt_arr, nansum)


def aggregate_holdings(
    holdings: pd.DataFrame, metadata: pd.DataFrame, group: str
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Creates dataframes that aggregates the holdings respective to the group

    Args:
        holdings: dataframe of daily stock holdings
        metadata: dataframe of additional information about companies
        group: how to group the stocks for aggregate weights (column name)
    Returns:
        2 dataframes (long and short) with aggregated sums of daily weights
    """
    # Create separate dataframes for long and short holdings that only have
    # the respective positive and negative weights
    long_holdings = holdings.copy()
    long_holdings[long_holdings < 0] = 0
    short_holdings = holdings.copy()
    short_holdings[short_holdings > 0] = 0

    metadata_groups = metadata.groupby(group)['ticker']

    # Create dataframe for long holdings by group
    long_aggregate_holdings = pd.DataFrame(index=holdings.index)
    # Create dataframe for short holdings by group
    short_aggregate_holdings = pd.DataFrame(index=holdings.index)

    # For each sector, add the sum of the weights of all stocks in each group
    for group in metadata_groups.groups:
        long_aggregate_holdings[group] = long_holdings[
            set(metadata_groups.get_group(group)).intersection(
                set(holdings.columns)
            )
        ].sum(axis=1)
        short_aggregate_holdings[group] = short_holdings[
            set(metadata_groups.get_group(group)).intersection(
                set(holdings.columns)
            )
        ].sum(axis=1)

    return long_aggregate_holdings, short_aggregate_holdings


def convert_factors_to_weights(
    factor: np.ndarray, tradable: np.ndarray
) -> np.ndarray:
    """factor and tradable have same shape. Normalizes factor values
    to holdings where sum(abs(factor)) is normalized 1 each day

    Args:
        factor: numpy matrix of factor values for a series of stocks and dates
        tradable: numpy matrix of True/False table indicating if a stock is
                  tradable at the respective index
    Returns:
        numpy matrix of stock weights, same shape as input
    """
    factor[not tradable] = 0  # Replace factor values where not tradable with 0
    # Generate weights by scaling sum(abs(factor)) to 1 daily
    return factor.apply_along_axis(lambda x: x / nansum(np.abs(x)), axis=1)


def backtest(strategy: Callable, days: int, universe_size: int,
             lookback: int = 1, rebalance: int = 1) -> np.ndarray:
    """Computes factor values from strategy using numpy iteration

    Args:
        strategy: a function that takes in day as an integer and returns stock
                  holdings for the given day
        days: integer value corresponding to the number of days to iterate over
        universe_size: integer value of the number of stocks in the universe
        lookback: number of days needed for lookback in strategy function
        rebalance: how many trading days between balancing portfolio
    Returns:
        a numpy array of holdings (days X universe_size)
    """
    holdings = np.empty((days - lookback, universe_size))
    for day in range(lookback, days, rebalance):
        day_holdings = strategy(day)
        # TODO: I think the error should be thrown in verify_weights()
        #  which can give a more descriptive error
        if verify_weights(day_holdings):
            holdings[day - lookback, :] = day_holdings
        else:
            raise ValueError(f"Weights on day {day} do not meet specifications")
    return holdings


def verify_weights(weights: np.ndarray) -> bool:
    """Returns boolean that checks to see if the weights follow certain
    parameters/specifications

    Args:
        weights: 1 x len(Universe) with equity holdings
    Returns:
        boolean whether or not it passed
    """
    return True
    # return not (any(weights) > .05 or any(weights) < -.05 or abs(weights.abs().sum() - 1) > .001)


def strategy(day: int):
    """Computes factors for a given day based on trading rules

    Args:
        day: the day to look at
    Returns:
        numpy array of shape: 1 x len(Universe) with equity holdings
    """
    pass


def compute_net_value(daily_returns: np_or_ser,
                      initial_investment: float = 100000.0,
                      rebalance: bool = False) -> np_or_ser:
    """Calculates profit and losses based on returns

    Args:
        daily_returns: series of daily returns
        initial_investment: starting investment value
        rebalance: whether or not the portfolio reinvests profits
    Returns:
        series of daily portfolio value
    """
    # If rebalance, just take daily profits and add to initial investment,
    # otherwise compute a cumulative product as we are reinvesting profits
    return (
        (daily_returns.cumsum() + 1) * initial_investment
        if rebalance
        else (daily_returns + 1).cumprod() * initial_investment
    )


def plot_net_value(pnl_data: np_or_ser, **kwargs) -> None:
    """Plots the graph of PNL values from compute_net_value

    Args:
        pnl_data: the return of compute_net_value
        kwargs: additional options for line plot
    Returns:
        none, shows graph
    """
    # TODO: Make drawdown highlighting an optional parameter
    i = nanargmax(np.maximum.accumulate(pnl_data) - pnl_data)  # end of dd
    j = nanargmax(pnl_data[:i])  # start of dd

    kwargs.setdefault('color', '#BF9435')
    plt.plot(pnl_data, **kwargs)
    if isinstance(pnl_data, pd.Series):
        plt.plot(
            [pnl_data.index[i], pnl_data.index[j]],
            [pnl_data[i], pnl_data[j]],
            'o',
            color='Red',
            markersize=10,
        )
    else:
        plt.plot(
            [i, j], [pnl_data[i], pnl_data[j]], 'o', color='Red', markersize=10
        )
    plt.xlabel('Day')
    plt.ylabel('PNL Value')
    plt.grid(True)


def summary_plot(
        returns: Union[pd.DataFrame, pd.Series, np.ndarray],
        index: Optional[Iterable] = None,
        source: Union[str, List[str]] = 'ret',
        figsize: Tuple[int, int] = (15, 15),
        grid: bool = True
):
    """Creates summary plot of cumulative daily returns (line plot), monthly total returns (bar
    plot), and monthly max drawdown (line plot)

    Args:
        returns: pandas dataframe of returns, source columns provided in source parameter.
                 can also be pandas series, in which case dataframe will be created using source
                 name and series index with data.
                 if only numpy array is given, index must also be provided, which creates dataframe
                 from both.
        index: Only used if returns is numpy array. Used to transform into pandas dataframe using
               source name as column
        source: name of column used in creation of dataframe, when dataframe is not provided.
                Can also be used to select multiple columns for plotting.
        figsize: size of overall figure
        grid: Toggle grid lines

    Returns:
        None
    """
    if not isinstance(returns, (pd.Series, pd.DataFrame)) and index is None:
        raise AttributeError(
            "returns must be a pandas series or dataframe, or an index must be provided additionally."
        )
    elif isinstance(returns, pd.Series):
        returns = pd.DataFrame({source: returns.values}, index=returns.index)
    elif isinstance(returns, np.ndarray):
        returns = pd.DataFrame({source: returns}, index=index)
    elif isinstance(returns, pd.DataFrame):
        returns = returns.copy(deep=True)

    if isinstance(source, str):
        source = [source]

    dates = pd.Series(returns.index.values)
    returns['date'] = ((dates.dt.year * 100) + dates.dt.month).values
    returns['date'] = returns['date'].apply(
        lambda yrmo: datetime.datetime(year=yrmo // 100, month=yrmo % 100, day=1)
    )
    grouped_ret = returns.groupby('date')

    fig, (ax1, ax2, ax3) = plt.subplots(
        nrows=3, ncols=1, figsize=figsize, gridspec_kw={'height_ratios': [3, 1, 1]}
    )
    ax1.set_ylabel('Cumulative Return', fontsize=12)
    ax1.get_xaxis().set_visible(False)
    returns[source].cumsum().plot(ax=ax1)

    ax2.set_ylabel('Monthly Return', fontsize=12)
    ax2.get_xaxis().set_visible(False)
    ax2.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%M"))
    grouped_ret[source].sum().plot.bar(ax=ax2)

    ax3.set_ylabel('Drawdown', fontsize=12)
    for col in source:
        grouped_ret[col].apply(max_drawdown).plot(ax=ax3, label=col)

    ax1.grid(grid)
    ax2.grid(grid)
    ax3.grid(grid)

    ax1.set_title('Performance Summary', fontsize=16, fontweight='bold')


def compute_turnover(holdings: array_like) -> np.ndarray:
    """Computes the daily turnover of stocks, taking into account for
    untradable days for specific equities

    Args:
        holdings: holdings numpy array
    Returns:
        turnover numpy array (same shape as input)
    """
    holdings = np.array(holdings)
    holdings = holdings.T  # Transpose to make the columns rows
    mask = pd.isnull(holdings)  # Store where the NaN values are

    # Forward fill the rows to remove NaNs where stock was untradable
    idx = np.where(~mask, np.arange(mask.shape[1]), 0)
    np.maximum.accumulate(idx, axis=1, out=idx)
    output = holdings[np.arange(idx.shape[0])[:, None], idx]

    output = np.diff(output, axis=1)  # Compute difference across rows

    # Replace indexes where stock was untradable with 0 because holding can't
    # change
    output[mask[:, 1:]] = 0
    output = output.T  # Convert back to original format
    shape = output.shape

    # Add nan row at beginning
    output = np.append(np.ones(shape[0]) * np.nan, output)
    output = output.reshape((shape[0], shape[1] + 1))  # restore shape
    return output


def generate_performance_table(daily_returns: array_like,
                               holdings: array_like,
                               dates: Optional[array_like] = None
                               ) -> pd.DataFrame:
    """Generate performance table by years

    Args:
        daily_returns: series of daily returns
        holdings: dataframe of holdings
        dates: dates needed to group by year.
               If not provided, daily_returns or holdings must have date index
    Returns:
        yearly dataframe containing metric information
    """
    if dates is not None:
        dates = np.array(dates)
    elif isinstance(daily_returns, pd.Series):
        dates = np.array(daily_returns.index)
    elif isinstance(holdings, pd.DataFrame):
        dates = np.array(holdings.index)
    else:
        raise AttributeError(
            'Dates were not given and neither daily_returns or'
            ' holdings is a pandas object.'
        )

    daily_returns = np.array(daily_returns)
    holdings = np.array(holdings)
    metric_table = pd.DataFrame()

    returns_df = pd.DataFrame({'date': dates, 'returns': daily_returns})
    returns_df['year'] = returns_df['date'].dt.year
    yearly_returns = returns_df.groupby('year')['returns']

    metric_table['return'] = yearly_returns.sum()
    metric_table['sharpe'] = yearly_returns.apply(
        lambda x: sharpe_ratio(x, annualized=True)
    )
    metric_table['sortino'] = yearly_returns.apply(
        lambda x: sortino_ratio(x, annualized=True)
    )
    metric_table['drawdown'] = yearly_returns.apply(lambda x: max_drawdown(x))

    holdings_df = pd.DataFrame(holdings)
    holdings_df['date'] = returns_df['date']
    holdings_df['year'] = holdings_df['date'].dt.year
    holdings_df.drop(['date'], axis=1, inplace=True)
    yearly_holdings = holdings_df.groupby('year')

    metric_table['turnover'] = yearly_holdings.apply(
        lambda x: nanmean(np.sum(np.abs(compute_turnover(x.values)), axis=1).astype(np.float64))
    )
    metric_table['long count'] = yearly_holdings.apply(
        lambda x: nanmean(long_count(x))
    )
    metric_table['short count'] = yearly_holdings.apply(
        lambda x: nanmean(short_count(x))
    )

    # Add row for overall statistics
    metric_table.loc['Overall'] = [
        daily_returns.sum(),
        sharpe_ratio(returns_df['returns'], annualized=True),
        sortino_ratio(returns_df['returns'], annualized=True),
        max_drawdown(daily_returns),
        nanmean(nansum(np.abs(compute_turnover(holdings)), axis=1).astype(np.float64)),
        nanmean(long_count(holdings_df)),
        nanmean(short_count(holdings_df)),
    ]

    return metric_table
