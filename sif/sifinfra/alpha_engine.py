import importlib
import inspect
import multiprocessing as mp

import pandas as pd

from sif.siftools import abstractalpha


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
    """Updates csv of returns with backtest results for an alpha

    Args:
        alpha: alpha object
        result: result from backtest
        dir: pathlib path to alpha pool with csv of returns
        fname: filename of returns csv

    Returns:

    """
    # unpack returns and load metadata of returns
    returns_df, _ = result
    all_returns = pd.read_csv(dir / fname)

    # If there are new dates add to index
    if not returns_df.index.intersection(all_returns).equals(returns_df.index):
        new_index = all_returns.index.append(
            returns_df.index.difference(all_returns.index))
        all_returns.reindex(new_index)

    # update values and write save DataFrame
    all_returns.loc[returns_df.index][alpha.name] = returns_df
    all_returns.to_csv(dir / fname)


def backtest_all_alphas(alpha_lst, backtester, pool_size=4):
    """Multiprocessed function to backtest a list of alpha objects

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

    # Iterate through all classes in file - returning the first valid alpha found
    for name, alpha_cls in inspect.getmembers(module, inspect.isclass):
        # Check 'Alpha' is a subclass of sifpkg.AbstractAlpha
        if abstractalpha.AbstractAlpha not in inspect.getmro(alpha_cls):
            continue

        # Verify module.Alpha() has required attributes
        alpha_obj = alpha_cls()

        # Give alpha_obj a name
        if not hasattr(alpha_obj, 'name'):
            alpha_obj.name = name

        for setting in ('lookback', 'factor_list', 'universe_size'):
            if not hasattr(alpha_obj, setting):
                raise Exception(
                    f"Alpha at \"{path}\" does not have {setting} defined")
        return alpha_obj  # returns first valid alpha found
    raise AttributeError(f"Failed to find a valid alpha at {path}")


def load_alphas(path):
    """Loads an object of each class that is a subclass of AbstractAlpha in the given path module

    Args:
        path: path to module containing alpha class(es)

    Returns:
        list of alpha objects
    """
    spec = importlib.util.spec_from_file_location(path.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    # list of classes in module
    # Skip first instance of empty AbstractAlpha class
    class_list = inspect.getmembers(module, inspect.isclass)[1:]
    alpha_classes = {
        name: cls for name, cls in class_list
        if abstractalpha.AbstractAlpha in inspect.getmro(cls)
    }

    if not alpha_classes:
        raise Exception(
            f"Could not find any classes that inherit AbstractAlpha in \"{path}\"")

    # Verify module.Alpha() has required attributes
    alpha_objs = [cls() for cls in alpha_classes.values()]

    # Check alpha_obj attributes
    for alpha_obj in alpha_objs:

        attr_list = ['name', 'lookback', 'universe_size', 'factor_list']

        # Check for undefined attributes
        for attr in attr_list:
            if not hasattr(alpha_obj, attr):
                raise Exception(
                    f"Alpha at \"{path}\" does not have {attr} defined")

    return alpha_objs


def load_all_alphas(path):
    """Loads all alpha files from directory

    Args:
        path: path to directory of alphas
    Returns:
         2d list of alpha objects
    """
    if not path.is_dir():
        raise ValueError(
            "Path given is not a directory, must be directory containing .py files")
    files = path.glob('*.py')
    return [load_alphas(file) for file in files]


def validate_alpha(alpha):
    """Runs validation tests on alpha
    Args:
        alpha: alpha object to be verified

    Returns:
         None
    """
    pass


def backtest_alpha(alpha, backtester):
    """Runs historical back test on alpha

    Args:
        alpha: alpha object
        backtester: backtester object
    Returns:
        results from backtest
    """
    return backtester.backtest_alpha(alpha)


def generate_report(alpha):
    """generates backtest report for alpha

    Args:
        alpha:

    Returns:
    """
    pass


def create_test_alphas(path="./sample_alpha_pool", example="./example_alpha.py", n=20):
    """
    temp func to create a bunch of test alphas from an example copy
    """
    # Specific imports for creating test_alphas
    import random
    import shutil
    import string

    letters = string.ascii_lowercase
    for i in range(n):
        name = ''.join(random.choice(letters) for i in range(10))
        shutil.copy(example, f"{path}/{name}.py")
