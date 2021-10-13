import functools
import importlib
import inspect
import pathlib
import sys
import warnings
from types import ModuleType
from typing import Set, Type, TypeVar, Union


class SifDeprecation(Warning):
    pass


class deprecated(object):
    """Decorator to mark deprecated functions with warning.
        Parameters
        ----------
        alt_func : str
            If given, tell user what function to use instead.
        behavior : {'warn', 'raise'}
            Behavior during call to deprecated function: 'warn' = warn user that
            function is deprecated; 'raise' = raise error.
        """
    def __init__(self, alt_func=None, behavior='warn'):
        self.alt_func = alt_func
        self.behavior = behavior

    def __call__(self, func):

        alt_msg = ''
        if self.alt_func is not None:
            alt_msg = ' Use ``%s`` instead.' % self.alt_func
        msg = f"Function ``{func.__name__}`` is deprecated and will be removed in a future version of sif.{alt_msg}"

        @functools.wraps(func)
        def wrapped(*args, **kwargs):
            if self.behavior == 'warn':
                func_code = func.__code__
                warnings.simplefilter('always', SifDeprecation)
                warnings.warn_explicit(msg,
                                       category=SifDeprecation,
                                       filename=func_code.co_filename,
                                       lineno=func_code.co_firstlineno + 1)
            elif self.behavior == 'raise':
                raise SifDeprecation(msg)
            return func(*args, **kwargs)

        # modify doc string to display deprecation warning
        doc = '**Deprecated function**.' + alt_msg
        if wrapped.__doc__ is None:
            wrapped.__doc__ = doc
        else:
            wrapped.__doc__ = doc + '\n\n    ' + wrapped.__doc__

        return wrapped


def handle_path(path: Union[str, pathlib.Path]) -> pathlib.Path:
    """Helper function to ensure path is a pathlib Path and points to an existing .py file"""
    if not isinstance(path, pathlib.Path):
        path = pathlib.Path(path)
    assert path.exists(), f"Invalid path, no file found at: {path}"
    assert path.suffix == '.py', f"Invalid path, must end with .py, got: {path}"
    return path


def get_module_from_path(path: pathlib.Path) -> ModuleType:
    """Loads the module at the provided path

    Args:
        path: Path of python module

    Returns:
        Reference to loaded module
    """
    module_name = path.stem
    spec = importlib.util.spec_from_file_location(module_name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    sys.modules[module_name] = module
    return module


T = TypeVar('T')


def get_first_class_type_from_file(
        path: Union[str, pathlib.Path], type_: Type[T], initialize: bool = True, **kwargs
) -> Union[Type[T], T]:
    """Loads the first class from a python module that matches or is a subtype of the provided type

    Args:
        path: Path of python module
        type_: Type of class to find and load
        initialize: Flag for initializing the loaded class, otherwise the class type is returned
        kwargs: If initialize is True, additional keyword arguments can be passed through to the class constructor. If
                none are provided, the class will be initialized with no arguments

    Raises:
        AttributeError: The given type is not defined in the module at the provided path

    Returns:
        First reference to class that is of given type or subtype
    """
    path = handle_path(path)
    module = get_module_from_path(path)
    for _, cls in inspect.getmembers(module, inspect.isclass):
        # If module doesn't match stem, the class is defined in a separate module other than the one provided, skip
        if cls.__module__ != path.stem or type_ not in inspect.getmro(cls):
            continue
        return cls(**kwargs) if initialize else cls  # return first valid class
    raise AttributeError(f"Failed to find an {type_} at the given path: {path}")


def get_classes_type_from_file(
        path: Union[str, pathlib.Path], type_: Type[T], initialize: bool = True, **kwargs
) -> Union[Set[Type[T]], Set[T]]:
    """Loads all classes from a python module that matches or is a subtype of the provided type

    Args:
        path: Path of python module
        type_: Type of class to find and load
        initialize: Flag for initializing the loaded classes, otherwise the class types are returned
        kwargs: If initialize is True, additional keyword arguments can be passed through to the class constructor. If
                none are provided, the class will be initialized with no arguments

    Returns:
        Set of references to classes that are of the given type or subtype defined in the python module
    """
    path = handle_path(path)
    module = get_module_from_path(path)
    classes = {
        cls for _, cls in inspect.getmembers(module, inspect.isclass)
        if cls.__module__ == path.stem and type_ in inspect.getmro(cls)
    }
    return set(map(lambda cls: cls(**kwargs), classes)) if initialize else classes


def get_classes_type_from_dir(
        path: pathlib.Path, type_: Type[T], initialize: bool = True, recursively: bool = False, **kwargs
) -> Union[Set[Type[T]], Set[T]]:
    """Loads all classes from the python modules in a directory that matches or is a subtype of the provided type

    Args:
        path: Path of directory
        type_: Type of class to find and load
        initialize: Flag for initializing the loaded classes, otherwise the class types are returned
        recursively: Flag for recursively searching subdirectories
        kwargs: If initialize is True, additional keyword arguments can be passed through to the class constructor. If
                none are provided, the class will be initialized with no arguments

    Returns:
        Set of references to classes that are of the given type or subtype defined in any python module in the directory
    """
    if isinstance(path, str):
        path = pathlib.Path(path)
    assert path.is_dir(), f"Invalid path provided, not a directory: {path}"

    classes = set()
    for file in path.glob('**/*.py' if recursively else '*.py'):
        classes |= get_classes_type_from_file(file, type_, initialize, **kwargs)
    return classes
