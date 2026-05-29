from abc import ABC
from typing import Dict, List, Optional

from sif.siflive.order import Order
from sif.siflive.position import Position


class AbstractExecutionAPI(ABC):

    def get_account_balance(self) -> Dict[str, float]:
        """
        Queries a trading API for account balance and returns amount held in cash as well as the amount invested in
        other assets

        Returns: a dict of two elements, the cash balance of the portfolio and the asset-invested balance of the
        portfolio
        e.g. {'cash': current_cash_dollar_amount: float, 'equity': current_equity_dollar_amount: float}

        """
        raise NotImplementedError

    def submit_order(self, symbol: str, order_type: str, time_in_force: str, quantity: Optional[int] = None,
                     cash_amount: Optional[float] = None,
                     current_quantities: Optional[Dict[str, int]] = None) -> Optional[Order]:
        """
        Queries a trading API to submit an order and yields an Order object if successfully submitted. Takes EITHER an
        integer quantity or a float cash amount to determine how many shares to purchase

        Args:
            symbol: str representing the ticker/symbol that an asset trades under
            order_type: str representing type of order, e.g. 'market', 'limit', 'stop_limit' etc.
            time_in_force: str specifying order time-in-force: e.g. day, fill or kill, good until canceled, etc.
                            Currently only supporting the standard 'day' time-in-force designation.
            quantity: int quantity of shares to purchase
            cash_amount: float amount of cash to purchase shares with
            current_quantities: optional cache of current symbol -> signed quantity for this rebalance

        Returns:
            An Order object if successfully submitted
            None if order submission is not successful

        """
        raise NotImplementedError

    def get_orders(self, status: str, num_orders: int) -> List[Order]:
        """
        Queries trading API to retrieve a specified amount of orders

        Args:
            status: str representing a status of orders to retrieve. The three options are 'open', 'closed', or 'all'.
            num_orders: int amount of orders to retrieved

        Returns: A List of SIF Order objects

        """
        raise NotImplementedError

    def get_positions(self, symbols: List[str]) -> List[Position]:
        """
        Queries a trading API to get current portfolio positions for a given list of symbols

        Args:
            symbols: List of tickers/symbols to retrieve positions for

        Returns: A List of SIF Position objects corresponding to the given list of symbols

        """
        raise NotImplementedError

    def get_all_positions(self) -> List[Position]:
        """
        Queries a trading API to get all positions that make up the current portfolio holdings.

        Returns: A List of SIF Positions

        """
        raise NotImplementedError
