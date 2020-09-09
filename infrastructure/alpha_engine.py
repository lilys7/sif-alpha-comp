import datetime
import importlib
import inspect
import multiprocessing as mp
import pathlib

import pandas as pd
from siftools import abstractalpha

from infrastructure.backtesters import abstractbacktester


def update_all_alphas(dir, backtester):
    """

    :param dir: pathlib path of directory containing alphas to update
    :param backtest: backtester object that will backtest on the most recent day
    :return:
    """
    # load all alphas in directory
    alpha_list = load_all_alphas(dir)

    # get results from backtester (it will only have one day's results)
    result_list = backtest_all_alphas(alpha_list, backtester)

    for alpha, result in zip(alpha_list, result_list):
        update_alpha_results(alpha, result, dir)


def update_alpha_results(alpha, result, dir, fname='all_returns.csv'):
    """
    Updates csv of returns with backtest results for an alpha

    :param alpha: alpha object
    :param result: result from backtest
    :param dir: pathlib path to alpha pool with csv of returns
    :param fname: filename of returns csv
    :return:
    """
    # unpack returns and load metadata of returns
    returns_df, _ = result
    all_returns = pd.read_csv(dir / fname)

    # If there are new dates add to index
    if not returns_df.index.intersection(all_returns).equals(returns_df.index):
        new_index = all_returns.index.append(returns_df.index.difference(all_returns.index))
        all_returns.reindex(new_index)

    # update values and write save DataFrame
    all_returns.loc[returns_df.index][alpha.name] = returns_df
    all_returns.to_csv(dir / fname)


def backtest_all_alphas(alpha_lst, backtester, pool_size=4):
    """
    Multiprocessed function to backtest a list of alpha objects

    :param alpha_lst: list of alphas
    :param backtester: backtester object
    :param pool_size: number of workers in the pool
    :return: list of return values from running backtest_alpha for alphas
    """
    # Create multiprocessing pool
    pool = mp.Pool(processes=pool_size)

    # Creating a list of tuples that will be used as arguments from backtest_alpha function
    args_lst = [(alpha, backtester) for alpha in alpha_lst]

    results = pool.starmap(backtest_alpha, args_lst)
    return results


def load_alpha(path):
    """
    Loads alpha object from directory
    :param path: (str) path to alpha file
    :return: alpha object
    """
    spec = importlib.util.spec_from_file_location(path.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    # list of classes in module
    class_list = inspect.getmembers(module, inspect.isclass)

    # Check 'Alpha' is one of the classes
    if not any('Alpha' == name for name, cls in class_list):
        raise Exception(f"Could not find the class Alpha in \"{path}\"")

    # Check 'Alpha' is a subclass of sifpkg.AbstractAlpha
    if abstractalpha.AbstractAlpha not in inspect.getmro(module.Alpha):
        print(inspect.getmro(module.Alpha))
        raise Exception(f"Alpha at \"{path}\" is not a subclass of sifpkg.AbstractAlpha")

    # Verify module.Alpha() has required attributes
    alpha_obj = module.Alpha()

    # Give alpha_obj a name
    alpha_obj.name = path.stem

    for setting in ['name', 'lookback', 'factor_list', 'universe_size']:
        if not hasattr(alpha_obj, setting):
            raise Exception(f"Alpha at \"{path}\" does not have {setting} defined")

    return alpha_obj


def load_all_alphas(path):
    """
    Loads all alpha files from directory
    :param path: path to directory of alphas
    :return: list of alpha objects
    """
    if not path.is_dir():
        raise ValueError("Path given is not a directory, must be directory containing .py files")
    files = path.glob('*.py')
    return [load_alpha(file) for file in files]


def validate_alpha(alpha):
    """
    Runs validation tests on alpha
    :param alpha: alpha object to be verified
    :return: None
    """
    pass


def backtest_alpha(alpha, backtester):
    """
    Runs historical back test on alpha

    :param alpha: alpha object
    :param backtester: backtester object
    :return: results from backtest
    """
    return backtester.backtest_alpha(alpha)


def generate_report(alpha):
    """
    generates backtest report for alpha
    :param alpha:
    :return:
    """
    pass


def create_test_alphas(path="./sample_alpha_pool", example="./example_alpha.py", n=20):
    """
    temp func to create a bunch of test alphas from an example copy
    """
    # Specific imports for creating test_alphas
    import string
    import shutil
    import random

    letters = string.ascii_lowercase
    for i in range(n):
        name = ''.join(random.choice(letters) for i in range(10))
        shutil.copy(example, f"{path}/{name}.py")


if __name__ == '__main__':
    backtest = abstractbacktester.AbstractBacktester(datetime.datetime(day=1, month=1, year=2017),
                                                     datetime.datetime(day=31, month=12, year=2018),
                                                     [(1, 1), (4, 1), (7, 1), (10, 1)], 2000, 500,
                                                     ['revenueusd', 'assets', 'close', 'industry'])
    alpha = load_alpha(pathlib.Path('./example_alpha.py'))
    alpha_returns, alpha_holdings = backtest.backtest_alpha(alpha, False)
    alpha_returns.to_pickle('example_returns.pkl')
    alpha_holdings.to_pickle('example_holdings.pkl')
    print(alpha_returns)
