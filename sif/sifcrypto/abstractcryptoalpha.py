from abc import ABC
from typing import Dict
from sif.sifcrypto.types import Currency


class AbstractCryptoAlpha(ABC):
    """Abstract definition of a crypto alpha trading strategy. Inherit this class to define a strategy. """
    def __init__(self, holdings: Dict[Currency, float]) -> None:
        if self.verify_holdings():
            self.holdings = holdings

    def verify_holdings(self, holdings: Dict[Currency, float]) -> bool:
        pass

    def trade(self):
        raise NotImplementedError()
