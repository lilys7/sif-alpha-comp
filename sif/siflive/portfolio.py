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
        Args:
            weights: dictionary of symbol -> percentage of portfolio to allocate towards that postiion
                        (>0 if long and <0 if short position). If the sum of absolute values of weights is less than
                        the portfolio leverage constant (default of 1), then the excess funds remain in cash

        Returns: a list of the orders that were executed in the process of rebalancing

        """
        # Method will return a list of all orders submitted during rebalancing
        order_list = []

        # Appropriate quantity is given by weight * portfolio balance
        total_balance = sum(self.get_balance_information().values())

        # Verify that sum of the absolute values of weights is less than total portfolio leverage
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
            cur_price = position.current_price
            cur_quantity = position.quantity
            # TODO: new strategy to handle shorting
            #  * if symbol is in weights, then we want that symbol in our final portfolio
            #       ** if we hold a current position with the same sign as the desired weight, then we simply need
            #           to adjust the current holding by the difference between desired/current holding
            #           this can take the form of either selling additional to increase a short position or decrease a
            #           long position or buying additional to increase a long or decrease a short
            #       ** if we hold a current position with a different sign from the desired weight, we need to close out
            #           that entire current position before we can enter our new position
            #       ** if we do not hold a current position for the given symbol, then we do not need to do any
            #           adjustments/position closing to start and can simply execute the order for that symbol later on
            #   * if symbol not in weights, we need to close any current position we may have in it (same action as if
            #       we have a current position with a different sign from weights)

            if symbol in weights:
                if weights[symbol] > 0:
                    # We want to hold a long position in the symbol
                    desired_dollar_amount = weights[symbol] * total_balance
                    current_dollar_amount = cur_price * cur_quantity
                    if 0 < desired_dollar_amount and 0 < current_dollar_amount:
                        # We want to be long this symbol and have a current position long this symbol
                        difference = desired_dollar_amount - current_dollar_amount
                        if difference < 0:
                            # If in a long position and we currently hold more than needed, we will sell off the excess
                            # in order to ensure we have more cash available
                            order_list.append(self.add_position_cash(symbol=symbol, dollar_amount=difference))
                            processed_symbols.add(symbol)
                        elif difference > 0:  # Add to a list to be processed after all selling has occurred
                            purchase_adjustments_list.append((symbol, difference))
                    else:
                        # We need to close a current short position before entering the desired long position
                        order_list.append(self.add_position_shares(symbol=symbol, shares=(-cur_quantity)))
                elif weights[symbol] < 0:
                    # We want to hold a short position in the symbol
                    desired_dollar_amount = weights[symbol] * total_balance
                    current_dollar_amount = cur_price * cur_quantity
                    if desired_dollar_amount < 0 and current_dollar_amount < 0:
                        # We want to be short this symbol and have a current position short this symbol
                        difference = desired_dollar_amount - current_dollar_amount
                        # Add to a list to be processed after all selling has occurred
                        purchase_adjustments_list.append((symbol, difference))
                    else:
                        # We need to close a current long position before entering the desired short position
                        order_list.append(self.add_position_shares(symbol=symbol, shares=(-cur_quantity)))
            else:
                # Symbol not in desired portfolio weights, so we must close our current position in that symbol.
                # By purchasing shares equal to -(cur_quantity) we either sell shares to eliminate a long position or
                # buy shares to eliminate a short position
                order_list.append(self.add_position_shares(symbol=symbol, shares=(-cur_quantity)))
                processed_symbols.add(symbol)

        # Quick fix to avoid buying before selling, wait for sell orders to fill before placing buy orders
        # If we don't have some way of delaying buy orders, we may not have the expected amount of cash on hand (if
        # the sell order has yet to fill when we begin processing buy orders)
        # Alpaca API examples simply use the approach of sleeping the process for a short period of time
        time.sleep(2)

        # Adjust positions we currently hold to match the supplied weights in the weights dict argument
        for symbol, difference in purchase_adjustments_list:
            order_list.append(self.add_position_cash(symbol=symbol, dollar_amount=difference))
            processed_symbols.add(symbol)

        # The set difference of weights_symbols - processed_symbols will be the set of symbols that have yet to be
        # processed (i.e. symbols that are in the weights dictionary but are not current positions in the portfolio
        # OR symbols where we had to close an opposite current position and would now like to enter the desired
        # position)
        weights_symbols = set(weights.keys())
        remaining_symbols = weights_symbols.difference(processed_symbols)

        for symbol in remaining_symbols:
            desired_dollar_amount = weights[symbol] * total_balance
            order_list.append(self.add_position_cash(symbol=symbol, dollar_amount=desired_dollar_amount))

        return order_list

    def add_position_shares(self, symbol: str, shares: int, order_type: str = 'market',
                            time_in_force: str = 'day') -> Order:
        """

        Args:
            symbol: str symbol of the asset to submit an order for
            shares: integer quantity of shares to purchase, positive -> 'buy' order, negative -> 'sell' order
                    Note: If negative and the portfolio does not currently hold the stock, the sell order is processed
                    as a short sell
            order_type: 'market', 'limit', 'stop_limit' etc. Currently only supporting standard 'market' orders
            time_in_force: str specifying order time-in-force: e.g. day, fill or kill, good until canceled, etc.
                            Currently only supporting the standard 'day' time-in-force designation.

        Returns:
            An Order object holding information about the order

        """
        return self.execution_api.submit_order(symbol=symbol, quantity=shares, order_type=order_type,
                                               time_in_force=time_in_force)

    def add_position_cash(self, symbol: str, dollar_amount: float, order_type: str = 'market',
                          time_in_force: str = 'day') -> Order:
        """

        Args:
            symbol: str symbol of the asset to submit an order for
            dollar_amount: float dollar amount to purchase shares with,
                positive -> 'buy' order, negative -> 'sell' order
                Note: If negative and the portfolio does not currently hold the stock, the sell order is processed
                    as a short sell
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
