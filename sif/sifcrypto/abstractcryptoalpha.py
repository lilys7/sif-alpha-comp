from abc import ABC
from typing import List
from sif.sifcrypto.types import Exchange, Pair


class AbstractCryptoAlpha(ABC):
    """Abstract definition of a crypto alpha trading strategy. Inherit this class to define a strategy. """
    def __init__(self, exchanges: List[Exchange], pairs: List[Pair]) -> None:
        self.exchanges: List[Exchange] = exchanges
        self.pairs: List[pairs] = pairs

    def process_tick(self):
        raise NotImplementedError()
