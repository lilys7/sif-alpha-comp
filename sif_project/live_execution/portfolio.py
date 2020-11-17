from typing import Dict


class Portfolio:

    def __init__(self, balance: float = 1e6):
        self.balance = balance

    def rebalance(self, weights: Dict[str, float]):
        pass

    def add_position(self, ticker: str, shares: int = None, dollar_amount: float = None):
        # Makes API call, confirms that it successfully went through
        # May need to separate the process of submitting an order and then actually adding the position
        # Callback confirmation of successful order?
        pass


"""
Portfolio
Should be very abstract so we can easily change API if we would like

__init__(balance: float=1e6)

set balance to balance, create instance variables for weights, positions, etc



rebalance(weights: Dict[str, float])

verify weights are valid and update valid
processes trades / position updates needed to rebalance to given weights



add_position(ticker, shares=None, dollar_amount=None)

Buys stock and adds position (if possible) to live_execution, accepts shares amount XOR dollar_amount

"""
