import time
from typing import Dict, List, Optional, TypeVar

from sif.siflive.execution_apis.abstract_execution_api import \
    AbstractExecutionAPI
from sif.siflive.order import Order
from sif.siflive.position import Position

A = TypeVar('A', bound=AbstractExecutionAPI)


class Portfolio:
    @staticmethod
    def create_execution_api(execution_api_class: A) -> AbstractExecutionAPI:
        if issubclass(execution_api_class, AbstractExecutionAPI):
            return execution_api_class()
        else:
            raise ValueError(
                f"Invalid execution API choice. Valid options must come from the following list: "
                f"{[cls.__name__ for cls in AbstractExecutionAPI.__subclasses__()]}")

    def __init__(self, execution_api_class: A,
                 is_paper_portfolio: bool = True, leverage: float = 1.0):
        self.execution_api = Portfolio.create_execution_api(execution_api_class)
        self.is_paper_portfolio = is_paper_portfolio
        self.leverage = leverage

    def get_balance_information(self):
        """

        Returns: A dict of {'cash': current_cash_dollar_amount, 'equity': current_equity_dollar_amount}

        """
        return self.execution_api.get_account_balance()

    def rebalance(self, weights: Dict[str, float]) -> List[Order]:
        """
        TODO: refactor rebalancing method to follow proper rebalancing strategy
        Args:
            weights:

        Returns:

        """
        # Method will return a list of all orders submitted during rebalancing
        order_list = []

        # Appropriate quantity is given by weight * portfolio balance
        total_balance = sum(self.get_balance_information().values())

        # Verify that sum of the absolute values
        if sum([abs(val) for val in weights.values()]) > self.leverage:
            raise ValueError("Total portfolio weighting exceeds the portfolio's leverage, invalid weights")

        # Sets to keep track of processed symbols
        processed_symbols = set()

        # List to keep track of positions that we need to purchase additional shares of
        purchase_adjustments_list = []

        # Iterate through positions and sell off any positions that we hold too many shares of
        # Note: we need to sell before making purchases to ensure we have cash available to make those purchases
        positions = self.get_positions()
        for position in positions:
            symbol = position.symbol
            if symbol in weights and weights[symbol] > 0:
                # Symbol is in current positions and desired weights and is a positive weighting, so we need to adjust
                # our current position downwards to get to the desired holdings
                desired_dollar_amount = weights[symbol] * total_balance
                current_dollar_amount = position.current_price * position.quantity
                difference = desired_dollar_amount - current_dollar_amount
                if difference < 0:  # To start, we only sell assets as we want to get our total cash balance
                    order_list.append(self.add_position_cash(symbol=symbol, dollar_amount=difference))
                    processed_symbols.add(symbol)
                elif difference > 0:  # Add to a list to be processed after all selling has occurred
                    purchase_adjustments_list.append((symbol, difference))
            else:
                # Symbol not in desired portfolio weights or we would like to short the symbol, so we must sell all of
                # our current holdings.
                # We need to fully exit a position before we are able to short sell with the Alpaca API
                cur_quantity = position.quantity
                # By purchasing shares equal to -(cur_quantity) we either sell shares to eliminate a long position or
                # buy shares to eliminate a short position
                order_list.append(self.add_position_shares(symbol=symbol, shares=(-cur_quantity)))
                processed_symbols.add(symbol)

        # TODO: Important issues...
        # TODO: Do we need to reevaluate current cash holding here and recalculate difference to ensure we don't try to
        #  order too much?
        # TODO: We have the issue of our sell orders not necessarily being processed before we try to buy. We will need
        #  to include some sort of verification of successfully selling positions before purchasing positions
        # Could determine what positions should be, then verify that the positions returned by API match those positions
        # before proceeding to the next stage.
        #
        # TODO: Part of the issue stems from the fact that if we try to sell an asset when our sell price doesn't yield
        #  an integer amount of assets, the price of the asset the order does not go through but the rebalance method
        #  expects to have that cash available.
        #  We can bandaid fix this issue by always selling 1 instead of 0 (i.e. round up the amount we want to sell).
        #  However, a more robust solution should probably be discussed.

        # Quick fix to avoid buying before selling, wait for sell orders to fill before placing buy orders
        # If we don't have the some way of delaying buy orders, we may not have the expected amount of cash on hand (if
        # the sell order has yet to go through)
        # Alpaca API examples simply use this approach
        time.sleep(2)

        # Adjust positions we currently hold to match the desired weights supplied in the rebalancing dictionary
        for symbol, difference in purchase_adjustments_list:
            order_list.append(self.add_position_cash(symbol=symbol, dollar_amount=difference))
            processed_symbols.add(symbol)

        # The set difference of weights_symbols - processed_symbols will be the set of symbols that have yet to be
        # processed
        weights_symbols = set(weights.keys())
        remaining_symbols = weights_symbols.difference(processed_symbols)

        for symbol in remaining_symbols:
            desired_dollar_amount = weights[symbol] * total_balance
            order_list.append(self.add_position_cash(symbol=symbol, dollar_amount=desired_dollar_amount))

        return order_list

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

    # TODO: Separate short position method

    def add_position_cash(self, symbol: str, dollar_amount: float, order_type: str = 'market',
                          time_in_force: str = 'day') -> Order:
        """

        Args:
            symbol: str symbol of the asset to submit an order for
            dollar_amount: float dollar amount to purchase shares with,
                positive -> 'buy' order, negative -> 'sell' order
            order_type: 'market', 'limit', 'stop_limit' etc. Currently only supporting standard 'market' orders
            time_in_force: str specifying order time-in-force: e.g. day, fill or kill, good until canceled, etc.
                            Currently only supporting the standard 'day' time-in-force designation.

        Returns:

        """
        return self.execution_api.submit_order(symbol=symbol, cash_amount=dollar_amount, order_type=order_type,
                                               time_in_force=time_in_force)

    def get_orders(self, status: str = 'open', num_orders: int = 50) -> List[Order]:
        """
        Queries Alpaca API to retrieve orders associated with our portfolio.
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
