from typing import Dict, List, Optional

from sif_project.live_execution.order import Order
from sif_project.live_execution.position import Position
from sif_project.live_execution.execution_apis.api_options import ExecutionAPIOption
from sif_project.live_execution.execution_apis.alpaca_execution_api import AlpacaExecutionAPI
from sif_project.live_execution.execution_apis.alpaca_execution_api import AbstractExecutionAPI


# TODO: Question: What is the exact purpose of the portfolio class? Should it be a persistent local version of our
#  portfolio? Should we update a remote portfolio based off the changes to our local portfolio? How much does this
#  Portfolio go beyond being an API wrapper/abstraction?

class Portfolio:

    @staticmethod
    def create_execution_api(execution_api_option: ExecutionAPIOption) -> AbstractExecutionAPI:
        if execution_api_option is ExecutionAPIOption.ALPACA:
            return AlpacaExecutionAPI()
        else:
            raise ValueError(
                f"Invalid execution API choice. Valid options are "
                f"{[name for name, value in ExecutionAPIOption.__members__.items()]}")

    def __init__(self, execution_api_option: ExecutionAPIOption = ExecutionAPIOption.ALPACA,
                 is_paper_portfolio: bool = True):
        self.execution_api = Portfolio.create_execution_api(execution_api_option)
        self.balance_information = self.execution_api.get_account_balance()
        self.is_paper_portfolio = is_paper_portfolio

    def rebalance(self, weights: Dict[str, float]):
        # First, ensure that the weights are valid
        # Then, adjust all positions that are currently in the Portfolio, then add any necessary new positions
        # TODO: How do we want to handle the fact that we can't hold fractional shares?
        #  (this problem arises in rebalance and in add_position_cash)
        raise NotImplementedError

    # Note: Using two methods instead of trying to inelegantly enforce mutually exclusive arguments, but would
    # appreciate any input on if there is a better way to enforce either a share amount or a cash amount
    # TODO: Add some sort of validation to ensure we aren't submitting orders that don't have corresponding positions
    def add_position_shares(self, symbol: str, shares: int, buy_or_sell: str, order_type: str = 'market',
                            time_in_force: str = 'day') -> Order:
        """

        Args:
            symbol: str symbol for the security to submit an order for
            shares: integer quantity of shares to purchase
            buy_or_sell: 'buy' or 'sell'
            order_type: 'market', 'limit', 'stop_limit' etc. Currently only supporting standard 'market' orders
            time_in_force: str specifying order time-in-force: e.g. day, fill or kill, good until canceled, etc.
                            Currently only supporting the standard 'day' time-in-force designation.

        Returns:
            An Order object holding information about the order

        """
        return self.execution_api.submit_order(symbol=symbol, quantity=shares, order_side=buy_or_sell,
                                               order_type=order_type, time_in_force=time_in_force)

    def add_position_cash(self, symbol: str, dollar_amount: float):
        # TODO: Alpaca does not have an option to buy based on a cash amount, so need to convert cash amount to shares
        raise NotImplementedError

    def get_orders(self, status: str = 'open', num_orders: int = 50) -> List[Order]:
        """

        Args:
            status: 'open', 'closed', or 'all'
            num_orders: integer number of orders to retrieve

        Returns:

        """
        return self.execution_api.get_orders(status=status, num_orders=num_orders)

    def get_positions(self, symbols: Optional[List[str]] = None) -> List[Position]:
        """
        Queries API to get portfolio positions. By default, will return all positions. However, a list of tickers can be
        passed in to specify if one would like to get specific positions.
        Args:
            symbols: Default value of None, otherwise a List of ticker strings

        Returns:
            A list of SIF Position objects representing current portfolio positions
        """
        if symbols is None:
            # Get all tickers
            return self.execution_api.get_all_positions()
        else:
            # Get specific tickers
            return self.execution_api.get_positions(symbols)
