"""The Abstract Feature class framework implements an OOP based system for building external APIs that can be easily
ingested to a dynamic database. We abstract on the indexes of the database to provide a framework that allows us to save
data for any feed that shares the same indexes. Specifically, for financial data we implement our abstraction on the
ticker index (ticker data), date index (series data), and the combination of the two (frame data). This allows users to
build APIs that can immediately be added to the database, such that they follow one of these three indexes"""
from abc import ABC, abstractmethod
from typing import Dict, Iterable, List, Set, Tuple

from sif.configs.config import Date, Key, Value
from sif.configs.db_config import DATE_COL, PERMATICKER_COL
from sif.siftools import data_utils as du
from sif.siftools.data_utils import DataType


class AbstractFeature(ABC):
    """The AbstractFeature framework provides abstract classes that have built-in support for writing data to the
    abstract database, given the necessary data generating functions are provided as well supporting information about
    the features"""
    def __init__(self):
        # Ensures abstract properties are valid
        if len(set(self.names)) != len(self.names):
            raise ValueError("Feature is not valid, names are not unique")
        elif len(self.names) != len(self.types):
            raise ValueError("Feature is not valid, length of feature names and feature types are not equal")

    @property
    @abstractmethod
    def data_type(self) -> DataType:
        raise NotImplementedError

    @property
    @abstractmethod
    def names(self) -> List[str]:
        """Names of features (used for columns in database)

        Returns:
            List of feature names. Must be unique
        """
        raise NotImplementedError

    @property
    @abstractmethod
    def types(self) -> List[type]:
        """Types corresponding to features (used for creating columns and writing data in database)

        Returns:
            List of types corresponding to the feature names. Must be the same order and length as feature names
        """
        raise NotImplementedError

    @property
    def feature_dependencies(self) -> Set['AbstractFeature']:
        """Set of other AbstractFeatures which this feature depends on existing. In simpler terms, the primary key
        data must exist for these dependency features before this feature can generate data for said primary key"""
        return set()

    def __eq__(self, other) -> bool:
        """This is only needed for dependency sorting. The goal of the equality check is to only return True if the
        features are the exact same class, not parent nor child classes of the other class. Must match exactly"""
        return type(self) is type(other)

    def __hash__(self) -> int:
        return hash((self.__class__.__name__, self.data_type, tuple(self.names), tuple(self.types)))

    def _validate_data(self, data: Dict[Key, Value]) -> bool:
        """Helper function to ensure data returned from generate_data contains all the features exactly"""
        if set(self.names) != set(data.keys()):
            raise ValueError(
                f"Keys received from generate_data do not match the feature names of this object."
                f"\nExpected: {self.names}\nGot: {data.keys()}"
            )
        return True

    @abstractmethod
    def generate_data(self, key: Key) -> Dict[str, Value]:
        """Generates data for the given primary key of the feature

        Args:
            key: Primary key corresponding to a row in the data table

        Returns:
            Dictionary where the keys are the objects feature names (self.names) and the values are the corresponding
            values for those features, given the primary key
        """
        raise NotImplementedError

    def generate_chunk(self, keys: Iterable[Key]) -> Dict[Key, Dict[str, Value]]:
        """Naive implementation of generating a chunk of data for multiple keys

        Base implementation simply does a linear pass over the keys and generates data for each one. Actual features
        may overwrite this method to provide better upstream performance in onboarding features, etc.

        Args:
            keys: Iterable of keys to generate data for

        Returns:
            Dictionary of keys and return values from generate_data
        """
        return {key: self.generate_data(key) for key in keys}

    @abstractmethod
    def write_data(self, key: Key) -> bool:
        """Writes data to respective table for the respective key given the features of the object

        Args:
            key: Primary key for data table to generate and write data from features for

        Returns:
            True if data was written successfully
        """
        raise NotImplementedError

    def write_chunk(self, keys: Iterable[Key]) -> bool:
        """Naive implementation of writing a chunk of data for multiple keys

        Base implementation simply does a linear pass over the keys and writes data for each one. Actual features
        may overwrite this method to provide better upstream performance in onboarding features, etc.

        Args:
            keys: Iterable of keys to generate data for

        Returns:
            Dictionary of keys and return values from generate_data
        """
        for key in keys:
            self.write_data(key)
        return True


class AbstractTickerFeature(AbstractFeature, ABC):
    """An AbstractTickerFeature is a data feed whose primary index is a ticker. In this implementation we used a unique
    permaticker to identify unique companies over a varying time period. Therefore, the primary key is actually an
    integer that is unique on [ticker, exchange, range(start date, end date)]. This metadata can be accessed easily
    through helper functions from `data_utils` such as `du.permaticker_to_ticker`, `du.permatickers_to_tickers`,
    and of course `du.get_data(permatickers=...)`.

    An example of a ticker feature would then be one that is unique to some company on an exchange within some date
    range, such as a company name! Any metadata of a company would be considered unique to that company, so it would
    fit here as well (i.e. company website, location, industry, sector, size).
    """
    @property
    def data_type(self) -> DataType:
        return DataType.TICKER

    @property
    def _update_query(self):
        """private base function that constructs update query for ticker features"""
        set_query = ", ".join(f"{name} = %s" for name in self.names)
        query = f"""UPDATE {self.data_type.table} SET {set_query} WHERE {PERMATICKER_COL} = %s"""
        return query

    def write_data(self, key: int) -> bool:
        """Write entry to ticker (for given permaticker) data table
         for each feature included in this abstract feature object
        """
        data = self.generate_data(key)
        self._validate_data(data)
        params = tuple(data[name] for name in self.names) + (key,)
        du.execute_query(self._update_query, params, commit=True)
        return True

    def write_chunk(self, keys: Iterable[int]) -> bool:
        data = self.generate_chunk(keys)
        params = []
        for key in keys:
            params += [data[key][name] for name in self.names] + [key]
        du.execute_query(self._update_query, params, many=True, commit=True)
        return True


class AbstractSeriesFeature(AbstractFeature, ABC):
    """An AbstractTickerFeature is a data feed whose primary index is a date. In the current implementation, that means
    a specific date, and datetime/timestamps are not supported. Since the focus is on financial data, the implementation
    also adds a trading_only flag to the main API so the user can quickly filter only trading days. As such, series
    features that are NULL on non-trading days are normal, and supported. Utilities for checking trading days are
    provided in `data_utils` such as `date_is_trading`, `get_trading_days`, `trading_days_to_date`, and
    `days_to_trading_day`.

    An example of a series feature would then be one that is unique on a specific date, but is not related to exact
    companies. As such, this is suited for more general data such as overall market sentiment, monthly inflation rates,
    USD exchange rate, etc.
    """
    @property
    def data_type(self) -> DataType:
        return DataType.SERIES

    @property
    def _update_query(self):
        """private base function that constructs update query for series features"""
        set_query = ", ".join(f"{name} = %s" for name in self.names)
        query = f"""UPDATE {self.data_type.table} SET {set_query} WHERE {DATE_COL} = %s"""
        return query

    def write_data(self, key: Date) -> bool:
        """Write entry to series (for given date) data table for each
         feature included in this abstract feature object
         """
        data = self.generate_data(key)
        self._validate_data(data)
        params = tuple(data[name] for name in self.names) + (key,)
        du.execute_query(self._update_query, params, commit=True)
        return True

    def write_chunk(self, keys: Iterable[Date]) -> bool:
        data = self.generate_chunk(keys)
        params = []
        for key in keys:
            params += [data[key][name] for name in self.names] + [key]
        du.execute_query(self._update_query, params, many=True, commit=True)
        return True


class AbstractFrameFeature(AbstractFeature, ABC):
    """An AbstractFrameFeature is a data feed whose primary index is a (date, permaticker). Read the documentation for
    `AbstractTickerFeature` and `AbstractSeriesFeature` for specific information on the implementation of the date and
    permaticker indexes themselves. The frame table is simply a cross product of these indexes, such that the frame
    table has nunique(permatickers) X nunique(dates) rows, where nunique(permatickers) is the length of the ticker
    table and nunique(dates) is the length of the series table. More is mentioned in `AbstractSeriesFeature`, but it
    is worth emphasizing again here that it is normal, and expected by the API, for a FrameFeature to be NULL on some
    or many dates.

    An example of a frame feature would then be one that is unique on a specific date, to a specific company. This is
    usually the most likely type of feature as it is like any typically financial data for a company: daily closing
    prices, quarterly revenue, annual profit, etc.
    """
    @property
    def data_type(self) -> DataType:
        return DataType.FRAME

    @property
    def _update_query(self):
        set_query = ", ".join(f"{name} = %s" for name in self.names)
        query = f"""UPDATE {self.data_type.table} SET {set_query} WHERE {PERMATICKER_COL} = %s AND {DATE_COL} = %s"""
        return query

    def write_data(self, key: Tuple[int, Date]) -> bool:
        """Write entry to frame (for given date ticker) data table for
         each feature included in this abstract feature object
         """
        data = self.generate_data(key)
        self._validate_data(data)
        params = tuple(data[name] for name in self.names) + key
        du.execute_query(self._update_query, params, commit=True)
        return True

    def write_chunk(self, keys: Iterable[Tuple[int, Date]]) -> bool:
        data = self.generate_chunk(keys)
        params = []
        for key in keys:
            params += [data[key][name] for name in self.names] + key
        du.execute_query(self._update_query, params, many=True, commit=True)
        return True
