from abc import ABC
from typing import List, Dict


class AbstractExecutionAPI(ABC):
    # TODO: Improve docstrings
    def get_account_balance(self) -> Dict[str, float]:
        """

        Returns: a dict of two elements, the cash balance of the portfolio and the equity balance of the portfolio

        """
        pass

    def submit_order(self, symbol: str, quantity: int, order_side: str, order_type: str, time_in_force: str):
        """
        Submits an order
        Returns:

        """
        pass

    def get_orders(self, status: str, num_orders: int):
        """
        Get order history.
        Returns:

        """
        pass

    def get_positions(self, symbols: List[str]):
        """
        Get specific positions in a portfolio
        Returns:

        """
        pass

    def get_all_positions(self):
        """
        Get all positions in a portfolio
        Returns:

        """
        pass
