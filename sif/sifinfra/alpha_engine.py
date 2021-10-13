import importlib
import inspect
import pathlib
import sys
from typing import Set, Union

import pandas as pd

from sif.configs import utils
from sif.siftools.abstractalpha import AbstractAlpha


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
        new_index = all_returns.index.append(returns_df.index.difference(all_returns.index))
        all_returns.reindex(new_index)

    # update values and write save DataFrame
    all_returns.loc[returns_df.index][alpha.name] = returns_df
    all_returns.to_csv(dir / fname)


def _validate_alpha(alpha: AbstractAlpha):
    for setting in ('lookback', 'factor_list', 'universe_size'):
        if not hasattr(alpha, setting):
            raise Exception(f"Alpha, {alpha.__class__} does not have {setting} defined")
    return alpha


def load_first_alpha_from_file(
        path: Union[str, pathlib.Path], initialize: bool = True, **kwargs
) -> Union[type, AbstractAlpha]:
    """Loads the first AbstractAlpha found in a python module

    Args:
        path: Path of python module
        initialize: Flag for initializing the loaded alpha, otherwise the alpha type is returned. Validating alpha's
                    settings is only done if initialize is True
        kwargs: If initialize is True, additional keyword arguments can be passed through to the class constructor. If
                none are provided, the class will be initialized with no arguments

    Returns:
        Reference to the first AbstractAlpha found in the python module
    """
    alpha = utils.get_first_class_type_from_file(path, AbstractAlpha, initialize, **kwargs)
    if initialize:
        _validate_alpha(alpha)
    return alpha


def load_alphas_from_file(
        path: Union[str, pathlib.Path], initialize: bool = True, **kwargs
) -> Union[Set[type], Set[AbstractAlpha]]:
    """Loads all AbstractAlphas found in a python module

    Args:
        path: Path of python module
        initialize: Flag for initializing the loaded alphas, otherwise the alpha types are returned. Validating alphas'
                    settings is only done if initialize is True
        kwargs: If initialize is True, additional keyword arguments can be passed through to the class constructor. If
                none are provided, the class will be initialized with no arguments

    Returns:
        Set of references to the AbstractAlphas found in the python module
    """
    alphas = utils.get_classes_type_from_file(path, AbstractAlpha, initialize, **kwargs)
    if initialize:
        for alpha in alphas:
            _validate_alpha(alpha)
    return alphas


def load_alphas_from_dir(
        path: Union[str, pathlib.Path],  initialize: bool = True, recursively: bool = False, **kwargs
) -> Union[Set[type], Set[AbstractAlpha]]:
    """Loads all AbstractAlphas found in the python modules of a directory

    Args:
        path: Path to a directory
        initialize: Flag for initializing the loaded alphas, otherwise the alpha types are returned. Validating alphas'
                    settings is only done if initialize is True
        recursively: Flag for recursively searching subdirectories
        kwargs: If initialize is True, additional keyword arguments can be passed through to the class constructor. If
                none are provided, the class will be initialized with no arguments

    Returns:
        Set of references to the AbstractAlphas found in all python modules of the directory
    """
    alphas = utils.get_classes_type_from_dir(path, AbstractAlpha, initialize, recursively, **kwargs)
    if initialize:
        for alpha in alphas:
            _validate_alpha(alpha)
    return alphas


@utils.deprecated(alt_func=load_first_alpha_from_file)
def load_alpha(path):
    """
    Loads alpha object from directory
    :param path: (str) path to alpha file
    :return: alpha object
    """
    module_name = path.name.split('.')[0]
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    sys.modules[module_name] = module

    # Iterate through all classes in file - returning the first valid alpha found
    for name, alpha_cls in inspect.getmembers(module, inspect.isclass):
        # Check 'Alpha' is a subclass of sifpkg.AbstractAlpha
        if AbstractAlpha not in inspect.getmro(alpha_cls):
            continue

        # Verify module.Alpha() has required attributes
        alpha_obj = alpha_cls()

        # Give alpha_obj a name
        if not hasattr(alpha_obj, 'name'):
            alpha_obj.name = name

        for setting in ('lookback', 'factor_list', 'universe_size'):
            if not hasattr(alpha_obj, setting):
                raise Exception(f"Alpha at \"{path}\" does not have {setting} defined")
        return alpha_obj  # returns first valid alpha found
    raise AttributeError(f"Failed to find a valid alpha at {path}")


@utils.deprecated(alt_func=load_alphas_from_file)
def load_alphas(path):
    """Loads an object of each class that is a subclass of AbstractAlpha in the given path module

    Args:
        path: path to module containing alpha class(es)

    Returns:
        list of alpha objects
    """
    module_name = path.name.split('.')[0]
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    sys.modules[module_name] = module

    # list of classes in module
    class_list = inspect.getmembers(module, inspect.isclass)  # Skip first instance of empty AbstractAlpha class
    alpha_classes = {
        name: cls for name, cls in class_list
        if AbstractAlpha in inspect.getmro(cls)
    }

    if not alpha_classes:
        raise Exception(f"Could not find any classes that inherit AbstractAlpha in \"{path}\"")

    # Verify module.Alpha() has required attributes
    alpha_objs = [cls() for cls in alpha_classes.values()]

    # Check alpha_obj attributes
    for alpha_obj in alpha_objs:
        attr_list = ['name', 'lookback', 'universe_size', 'factor_list']

        # Check for undefined attributes
        for attr in attr_list:
            if not hasattr(alpha_obj, attr):
                raise Exception(f"Alpha at \"{path}\" does not have {attr} defined")

    return alpha_objs


@utils.deprecated(alt_func=load_alphas_from_dir)
def load_all_alphas(path):
    """Loads all alpha files from directory

    Args:
        path: path to directory of alphas
    Returns:
         2d list of alpha objects
    """
    if not path.is_dir():
        raise ValueError("Path given is not a directory, must be directory containing .py files")
    files = path.glob('*.py')
    return [load_alphas(file) for file in files]
