import math
from typing import Dict, List, Optional

from sif_project.live_execution.order import Order
from sif_project.live_execution.position import Position
from sif_project.live_execution.execution_apis.api_options import ExecutionAPIOption
from sif_project.live_execution.execution_apis.alpaca_execution_api import AlpacaExecutionAPI
from sif_project.live_execution.execution_apis.alpaca_execution_api import AbstractExecutionAPI


# TODO: Question: What is the exact purpose of the portfolio class? Should it be a persistent local version of our
#  portfolio? Should we update a remote portfolio based off the changes to our local portfolio? How much does this
#  Portfolio go beyond being an API wrapper/abstraction?
# Answer, originally wanted to be more on our end, but due to API constraints the MVP for portfolio is more of a wrapper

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
        self.is_paper_portfolio = is_paper_portfolio

    def get_balance_information(self):
        """

        Returns: A dict of ('cash': current_cash_dollar_amount, 'equity': current_equity_dollar_amount)

        """
        return self.execution_api.get_account_balance()

    def rebalance(self, weights: Dict[str, float]) -> bool:
        """

        Args:
            weights:

        Returns: bool True if successfully submitted all orders to complete the rebalancing, else False

        Exceptions:

        """
        # Appropriate quantity is given by weight * portfolio balance
        total_balance = sum(self.get_balance_information().values())

        # Verify weights TODO: Is this the correct assumption to make here?
        if not math.isclose(sum(weights.values()), 1.0, rel_tol=1e-06, abs_tol=0.0):
            raise ValueError("Weights do not add up to 1.0, invalid weighting scheme")

        # Sets to keep track of which positions have been updated
        symbol_set = set(weights.keys())
        rebalanced_symbols = set()

        # Will set res to False if any orders do not successfully complete
        res = True

        # Iterate through positions and sell off any positions that we hold too many shares of while buying more
        # of any positions we hold too few shares of
        positions = self.get_positions()
        for position in positions:
            symbol = position.symbol
            if symbol in weights:
                rebalanced_symbols.add(symbol)
                desired_dollar_amount = weights[symbol] * total_balance
                current_dollar_amount = position.current_price * position.quantity
                if current_dollar_amount <= desired_dollar_amount:
                    if self.add_position_cash(symbol=symbol,
                                              dollar_amount=(desired_dollar_amount - current_dollar_amount)) is None:
                        res = False
                else:
                    if self.add_position_cash(symbol=symbol,
                                              dollar_amount=(-(desired_dollar_amount - current_dollar_amount))) is None:
                        res = False

        # Iterate through remaining tickers (that aren't currently held at all) and buy the appropriate amount of them
        remaining_symbols = symbol_set.difference(rebalanced_symbols)
        for symbol in remaining_symbols:
            desired_dollar_amount = weights[symbol] * total_balance
            if self.add_position_cash(symbol=symbol, dollar_amount=desired_dollar_amount) is None:
                res = False

        return res

    # Note: Using two methods instead of trying to inelegantly enforce mutually exclusive arguments, but would
    # appreciate any input on if there is a better way to enforce either a share amount or a cash amount
    # Potential alternative is to just have a single add_position method and default to using quantity if both a
    # quantity and a cash amount are provided.
    def add_position_shares(self, symbol: str, shares: int, order_type: str = 'market',
                            time_in_force: str = 'day') -> Order:
        """

        Args:
            symbol: str symbol of the asset to submit an order for
            shares: integer quantity of shares to purchase, positive -> 'buy' order, negative -> 'sell' order
            order_type: 'market', 'limit', 'stop_limit' etc. Currently only supporting standard 'market' orders
            time_in_force: str specifying order time-in-force: e.g. day, fill or kill, good until canceled, etc.
                            Currently only supporting the standard 'day' time-in-force designation.

        Returns:
            An Order object holding information about the order

        """
        return self.execution_api.submit_order(symbol=symbol, quantity=shares, order_type=order_type,
                                               time_in_force=time_in_force)

    def add_position_cash(self, symbol: str, dollar_amount: float, order_type: str = 'market',
                          time_in_force: str = 'day'):
        """

        Args:
            symbol: str symbol of the asset to submit an order for
            dollar_amount: float dollar amount to purchase shares with, positive -> 'buy' order, negative -> 'sell' order
            order_type: 'market', 'limit', 'stop_limit' etc. Currently only supporting standard 'market' orders
            time_in_force: str specifying order time-in-force: e.g. day, fill or kill, good until canceled, etc.
                            Currently only supporting the standard 'day' time-in-force designation.

        Returns:

        """
        return self.execution_api.submit_order(symbol=symbol, cash_amount=dollar_amount, order_type=order_type,
                                               time_in_force=time_in_force)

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
