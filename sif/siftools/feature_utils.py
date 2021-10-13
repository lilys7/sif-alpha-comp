import datetime
import functools
import pathlib
from typing import Dict, Iterable, Set, Tuple, TypeVar, Union

import click

from sif.configs import utils
from sif.configs.config import Date, Key
from sif.sifinfra.logging import logging
from sif.siftools import data_utils as du
from sif.siftools.abstractfeature import AbstractFeature


def _cleanup_feature(feature: AbstractFeature):
    """Helper function to delete feature columns associated with the given feature from the database, also removes
    features from the feature meta table"""
    cols = tuple(du.get_existing_features(feature.names))
    if not cols:  # No cleanup needed if the feature columns were never added
        return
    query = f"ALTER TABLE {feature.data_type.table} {', '.join('DROP COLUMN %s' for _ in cols)}"
    du.execute_query(query, cols, commit=True)
    query = f"DELETE FROM {du.FEATURE_TABLE} WHERE feature IN ({', '.join('%s' for _ in cols)})"
    du.execute_query(query, cols, commit=True)


def submit_feature(feature: AbstractFeature, skip_keys: Iterable[Key] = tuple(), add_keys: Iterable[Key] = None):
    logging.info(f"Attempting to add new features: {feature.names} from feature object: {feature.__class__}", source=5)
    # Create empty columns in respective table for features
    try:
        du.create_db_columns(feature.data_type, feature.names, feature.types)
    except AttributeError as err:  # Catch errors from create_db_columns and re-raise with more information
        # Features were never added, may already exist so we don't cleanup in this scenario
        raise ValueError("Feature submission failed while creating new columns for features") from err
    except Exception as err:  # All other errors should be caught so we can revert before exiting
        _cleanup_feature(feature)
        raise err
    logging.info(f"Successfully created new feature columns for feature objet: {feature.__class__}", source=5)

    # Get relevant keys from given data table and remove specified skip_keys, if any
    keys = du.get_data_type_keys(feature.data_type) - set(skip_keys)
    logging.info(
        f"Attempting to write data chunk for feature object: {feature.__class__} with features: {feature.names}"
        f" for {len(keys)} keys", source=5
    )
    try:
        feature.write_chunk(keys)
    except Exception as err:
        _cleanup_feature(feature)
        raise ValueError("Failed while writing data for new features, rolling back changes and exiting") from err
    logging.info(f"Successfully wrote data for feature object: {feature.__class__}")

    # If add_keys are given, attempt to populate the respective data tables with these new keys
    if add_keys is not None:
        logging.info(
            f"Attempting to add {len(list(add_keys))} new keys to the database for feature object: {feature.__class__}"
            f" with type: {feature.data_type}", source=5
        )
        try:
            new_keys = du.add_keys_to_db(add_keys, feature.data_type)
        except Exception as err:
            _cleanup_feature(feature)
            raise ValueError("Failed while adding the new keys to the database") from err
        logging.info(f"Successfully added {len(new_keys)} for feature object: {feature.__class__}")
        # Write data for additional keys
        logging.info(
            f"Attempting to write data chunk for newly added keys for: {feature.__class__}", source=5
        )
        try:
            feature.write_chunk(new_keys)
        except Exception as err:
            _cleanup_feature(feature)
            raise ValueError("Failed while writing feature data for additional keys") from err
        logging.info(f"Successfully wrote data for feature object: {feature.__class__}")
    logging.info(f"Feature submission for object: {feature.__class__} completed successfully")


def load_first_feature_from_file(
        path: Union[str, pathlib.Path], initialize: bool = True, **kwargs
) -> Union[type, AbstractFeature]:
    """Loads the first AbstractFeature found in a python module

    Args:
        path: Path of python module
        initialize: Flag for initializing the loaded feature, otherwise the feature type is returned
        kwargs: If initialize is True, additional keyword arguments can be passed through to the class constructor. If
                none are provided, the class will be initialized with no arguments

    Returns:
        Reference to the first AbstractFeature found in the python module
    """
    return utils.get_first_class_type_from_file(path, AbstractFeature, initialize, **kwargs)


def load_features_from_file(
        path: Union[str, pathlib.Path], initialize: bool = True, **kwargs
) -> Union[Set[type], Set[AbstractFeature]]:
    """Loads all AbstractFeatures found in a python module

    Args:
        path: Path of python module
        initialize: Flag for initializing the loaded features, otherwise the feature types are returned
        kwargs: If initialize is True, additional keyword arguments can be passed through to the class constructor. If
                none are provided, the class will be initialized with no arguments

    Returns:
        Set of references to the AbstractFeatures found in the python module
    """
    return utils.get_classes_type_from_file(path, AbstractFeature, initialize, **kwargs)


def load_features_from_dir(
        path: Union[str, pathlib.Path], initialize: bool = True, recursively: bool = False, **kwargs
) -> Union[Set[type], Set[AbstractFeature]]:
    """Loads all AbstractFeatures found in the python modules of a directory

    Args:
        path: Path to a directory
        initialize: Flag for initializing the loaded features, otherwise the feature types are returned
        recursively: Flag for recursively searching subdirectories
        kwargs: If initialize is True, additional keyword arguments can be passed through to the class constructor. If
                none are provided, the class will be initialized with no arguments

    Returns:
        Set of references to the AbstractFeatures found in all python modules of the directory
    """
    return utils.get_classes_type_from_dir(path, AbstractFeature, initialize, recursively, **kwargs)


def construct_dependency_graph(
        feature: Union[AbstractFeature, Set[AbstractFeature]]
) -> Dict[AbstractFeature, Set[AbstractFeature]]:
    """Creates an adjacency matrix for the dependency relationships of the provided feature(s)

    Args:
        feature: AbstractFeature of set of AbstractFeatures to construct dependency graph for

    Returns:
        Adjacency matrix of the dependency relationships
    """
    if isinstance(feature, AbstractFeature):
        dependency_graph = {feature: feature.feature_dependencies}
        queue = feature.feature_dependencies
    elif isinstance(feature, set):
        assert all(
            isinstance(feat, AbstractFeature) for feat in feature
        ), "If proving a set, all elements must be AbstractFeatures"
        dependency_graph = {feat: feat.feature_dependencies for feat in feature}
        queue = functools.reduce(lambda s, feat: s | feat.feature_dependencies, feature, set())
    else:
        raise AttributeError(
            f"Must provide an AbstractFeature or set of AbstractFeatures to construct_dependency_graph.\n"
            f"Got unexpected type: {feature}"
        )
    while queue:
        curr = queue.pop()
        if curr not in dependency_graph:
            dependency_graph[curr] = curr.feature_dependencies
            queue.intersection(curr.feature_dependencies)
    return dependency_graph


T = TypeVar('T')


def solve_dependency_order(dependency_graph: Dict[T, Set[T]]) -> Tuple[T]:
    """Generic dependency resolver using topological sort to determine the appropriate order of dependencies

    Args:
        dependency_graph: An adjacency matrix where the keys are dependencies and the values are the dependencies which
                          must come before them

    Returns:
        Tuple of the dependencies where the order of the elements represents the resolved order of dependency execution
    """
    dependencies = set(dependency_graph.keys())
    dependency_order = []
    while dependencies:  # Resolve dependencies as they are available
        has_no_remaining_dep = set(filter(lambda dep: not dependency_graph[dep], dependencies))
        # If there are no dependencies that can be resolved, then the dependency cannot be solved, cycle exists.
        if not has_no_remaining_dep:
            raise ValueError(
                f"Could not resolve the remaining dependencies: {dependencies}\n"
                f"There is probably a cycle in the dependencies which is impossible to solve."
            )
        for feature in has_no_remaining_dep:
            dependency_order.append(feature)
            dependencies.remove(feature)
            # After resolving dependency, remove it from the dependencies of all other features
            for feat in dependency_graph:
                dependency_graph[feat].discard(feature)
    return tuple(dependency_order)


def solve_feature_dependency_order(feature: Union[AbstractFeature, Set[AbstractFeature]]) -> Tuple[AbstractFeature]:
    """Determines the appropriate order to execute features based on their dependencies

    Args:
        feature: AbstractFeature or set of AbstractFeatures to resolve dependency order for

    Returns:
        Tuple of AbstractFeatures in the order of resolved dependency execution
    """
    dependency_graph = construct_dependency_graph(feature)
    return solve_dependency_order(dependency_graph)


def _update_features_from_path(
        path: Union[str, pathlib.Path],
        frame_keys: Iterable[Tuple[int, Date]],
        only_first: bool = False,
        recursively: bool = False
) -> bool:
    """Resolves dependencies and writes the updated features data to the database for the given frame keys

    This function assumes the frame keys are dependency safe, meaning that if a single key requires multiple frame keys
    to be updated already, those other multiple frame keys are also included. This is often the case so it is
    recommended to use one of the update_features_from_path_on_dates/permatickers functions which ensures this behavior
    is handled correctly.

    Args:
        path: Path to python module or directory
        frame_keys: Iterable of frame keys to write new data for
        only_first: If True, will only load the first AbstractFeature at the given path. Path must be a python module
                    if this flag is true
        recursively: Flag to recursively search subdirectories. If true, the path must be to a directory. only_first and
                     recursively cannot both be used at the same time

    Raises:
        AttributeError: only_first was True when a directory was provided or recursively was True when the provided path
                        is not a directory

    Returns:
        True if all updated data for the features was written to the database successfully
    """
    path = utils.handle_path(path)
    if path.is_dir():
        if only_first:
            raise AttributeError(
                "Attempted to load only the first feature but the given path is a directory, "
                "cannot determine which feature would be the first to load"
            )
        features = load_features_from_dir(path, recursively)
    else:
        if recursively:
            raise AttributeError(
                f"Attempted to load features recursively but the given path is not a directory, path: {path}"
            )
        features = {load_first_feature_from_file(path)} if only_first else load_features_from_file(path)

    ticker_keys = {permaticker for permaticker, _ in frame_keys}
    series_keys = {date for _, date in frame_keys}
    update_order = solve_feature_dependency_order(features)
    for feature in update_order:
        if ticker_keys is not None and feature.data_type == du.DataType.TICKER:
            feature.write_chunk(ticker_keys)
        elif series_keys is not None and feature.data_type == du.DataType.SERIES:
            feature.write_chunk(series_keys)
        elif feature.data_type == du.DataType.FRAME:
            feature.write_chunk(frame_keys)
    return True


def _handle_date(date: Date):
    """Helper function to convert dates time datetime.date as necessary for series keys

    Args:
        date: datetime.datetime or datetime.date object

    Raises:
        AttributeError: Unsupported date type provide

    Returns:
        datetime.date
    """
    if isinstance(date, datetime.date):
        return date
    elif isinstance(date, datetime.datetime):
        return date.date()
    raise AttributeError(
        f"Date provided must be a datetime.datetime or datetime.date, got unexpected type: {type(date)}"
    )


@click.group()
def cli():
    pass


@cli.command()
@click.option(
    '--path', '-p', type=click.Path(exists=True), required=True,
    help='Path to python module of abstract features or directory of >0 more python modules with abstract features'
)
@click.option(
    '--dates', '-d', type=click.DateTime(), required=True, nargs=0,
    help='Date or list of dates to update features data for'
)
@click.argument(
    'dates', nargs=-1, type=click.DateTime(),
    callback=lambda ctx, param, dates: set(map(lambda date: date.date(), dates)))
@click.option(
    '--only-first', '-f', is_flag=True,
    help='Flag for only loading the first AbstractFeature at the given path. '
         'Path must be a python module if this flag is true'
)
@click.option(
    '--recursively', '-r', is_flag=True,
    help='Flag to recursively search subdirectories for features. If true, the path must be to a directory.'
         ' only_first and recursively cannot both be used at the same time'
)
def update_features_from_path_on_dates(
        path: Union[str, pathlib.Path],
        dates: Union[Date, Iterable[Date]],
        only_first: bool = False,
        recursively: bool = False
) -> bool:
    """Resolves dependencies and writes the updated features data to the database for the given dates

    Since updating a series feature may require a ticker or frame feature as a dependency, this will also force updating
    data for all permatickers

    Args:
        path: Path to python module or directory
        dates: date or iterable of dates to update features data for
        only_first: If True, will only load the first AbstractFeature at the given path. Path must be a python module
                    if this flag is true
        recursively: Flag to recursively search subdirectories. If true, the path must be to a directory. only_first and
                     recursively cannot both be used at the same time

    Returns:
        True if all updated data for the features was written to the database successfully
    """
    if isinstance(dates, datetime.datetime):
        dates = {dates.date()}
    elif isinstance(dates, datetime.date):
        dates = {dates}
    else:
        dates = {_handle_date(i) for i in dates}

    permatickers = du.get_data_type_keys(du.datatype.ticker)
    frame_keys = {(permaticker, date_) for permaticker in permatickers for date_ in dates}
    return _update_features_from_path(path, frame_keys, only_first=only_first, recursively=recursively)


@cli.command()
@click.option(
    '--path', '-p', type=click.Path(exists=True), required=True,
    help='Path to python module of abstract features or directory of >0 more python modules with abstract features'
)
@click.option(
    '--permatickers', type=click.INT, required=True, nargs=0,
    help='Permaticker or list of permatickers to update features data for'
)
@click.argument('permatickers', nargs=-1, type=int)
@click.option(
    '--only-first', '-f', is_flag=True,
    help='Flag for only loading the first AbstractFeature at the given path. '
         'Path must be a python module if this flag is true'
)
@click.option(
    '--recursively', '-r', is_flag=True,
    help='Flag to recursively search subdirectories for features. If true, the path must be to a directory.'
         ' only_first and recursively cannot both be used at the same time'
)
def update_features_from_path_on_permatickers(
        path: Union[str, pathlib.Path],
        permatickers: Union[int, Iterable[int]],
        only_first: bool = False,
        recursively: bool = False
) -> bool:
    """Resolves dependencies and writes the updated features data to the database for the given permatickers

    Since updating a ticker feature may require a series or frame feature as a dependency, this will also force updating
    data for all dates

    Args:
        path: Path to python module or directory
        permatickers: permaticker or iterable of permatickers to update features data for
        only_first: If True, will only load the first AbstractFeature at the given path. Path must be a python module
                    if this flag is true
        recursively: Flag to recursively search subdirectories. If true, the path must be to a directory. only_first and
                     recursively cannot both be used at the same time

    Returns:
        True if all updated data for the features was written to the database successfully
    """
    if isinstance(permatickers, int):
        permatickers = {permatickers}
    else:
        permatickers = set(permatickers)

    dates = du.get_data_type_keys(du.DataType.SERIES)
    frame_keys = {(permaticker_, date) for date in dates for permaticker_ in permatickers}
    return _update_features_from_path(path, frame_keys, only_first=only_first, recursively=recursively)


if __name__ == "__main__":
    cli()
