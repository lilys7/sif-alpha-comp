from typing import Dict, List

from configs.config import Key, Value
from siftools.abstractfeature import AbstractSeriesFeature


class IsQuarterEnd(AbstractSeriesFeature):
    """
    Simply indicates whether the given date falls at the end of a quarter or not.
    End of a quarter is defined as the last day of March/June/September/December
    """

    QUARTER_END_DATES = {(3, 31), (6, 30), (9, 30), (12, 31)}

    @property
    def names(self) -> List[str]:
        return ['is_quarter_end']

    @property
    def types(self) -> List[type]:
        return [bool]

    def generate_data(self, key: Key) -> Dict[str, Value]:
        return {self.names[0]: (key.month, key.day) in IsQuarterEnd.QUARTER_END_DATES}
