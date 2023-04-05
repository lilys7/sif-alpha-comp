from abc import ABC
from typing import Dict
from sif.sifcrypto.types import Currency


class AbstractCryptoAlpha(ABC):
    """Abstract definition of a crypto alpha trading strategy. Inherit this class to define a strategy. """
    def __init__(self, holdings: Dict[Currency, float]) -> None:
        """Unhandled error if holdings are not valid"""
        self.verify_holdings(holdings)
        self.holdings = holdings

    def verify_holdings(self):
        """Verifies that no holdings are negative. We do not allow our alphas to take short positions."""
        non_negative = [v >= 0 for v in self.holdings.values()]
        if False in non_negative:
            raise ValueError('Holdings cannot be negative')

    def process_tick(self):
        raise NotImplementedError()
