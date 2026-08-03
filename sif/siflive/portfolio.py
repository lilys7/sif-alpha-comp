import time
from typing import Dict, List, Optional, TypeVar

from loguru import logger

from sif.siflive.execution_apis.abstract_execution_api import \
    AbstractExecutionAPI
from sif.siflive.order import Order
from sif.siflive.position import Position

A = TypeVar('A', bound=AbstractExecutionAPI)


class MissingAPIKeyError(ValueError):
    """
    Exception to be raised when API keys are not supplied

    Attributes:
        message -- explanation of the error
    """

    def __init__(self, message='API key information missing. Please supply both public and secret API keys'):
        self.message = message


class Portfolio:
    @staticmethod
    def create_execution_api(execution_api_class: A, api_public_key: str, api_secret_key: str,
                             paper: bool = True) -> AbstractExecutionAPI:
        """
        Creates an execution API for this Portfolio instance based on the given execution API class and API keys

        Args:
            execution_api_class: a class that extends AbstractExecutionAPI
            api_public_key: public key for API
            api_secret_key: secret key for API
            paper: True for paper trading, False for live trading

        Returns: An execution API initialized with the API keys

        """
        if issubclass(execution_api_class, AbstractExecutionAPI):
            if api_public_key is not None and api_secret_key is not None:
                return execution_api_class(api_public_key, api_secret_key, paper=paper)
            else:
                raise MissingAPIKeyError()
        else:
            raise ValueError(f"Invalid execution API choice. Valid options must come from the following list: "
                             f"{[cls.__name__ for cls in AbstractExecutionAPI.__subclasses__()]}")

    def __init__(self, execution_api_class: A, is_paper_portfolio: bool = True, leverage: float = 1.0,
                 api_public_key: str = None, api_secret_key: str = None):
        self.execution_api = Portfolio.create_execution_api(
            execution_api_class, api_public_key, api_secret_key, paper=is_paper_portfolio
        )
        self.is_paper_portfolio = is_paper_portfolio
        self.leverage = leverage

    def get_balance_information(self):
        """

        Returns: A dict of {'cash': current_cash_dollar_amount, 'equity': current_equity_dollar_amount}

        """
        return self.execution_api.get_account_balance()

    def rebalance(self, weights: Dict[str, float], orders_per_minute=30) -> List[Order]:
        """
        Args:
            weights: dictionary of symbol -> percentage of portfolio to allocate towards that postiion
                        (>0 if long and <0 if short position). If the sum of absolute values of weights is less than
                        the portfolio leverage constant (default of 1), then the excess funds remain in cash
            orders_per_minute: Desired number of orders to process per minute. Depending on the implementation
             and delays associated with processing orders, the actual number will likely be lower than this.

        Returns: a list of the orders that were executed in the process of rebalancing

        """
        # Method will return a list of all orders submitted during rebalancing
        order_list = []
        skipped = []

        def submit(order_fn, symbol, **kwargs) -> None:
            """
            Submit one order, isolating its failure from the rest of the rebalance.

            A single bad symbol (rejected order, insufficient cash, delisted
            ticker) must never abort the remaining orders, so every failure is
            logged and skipped rather than propagated.
            """
            try:
                order_list.append(order_fn(symbol=symbol, **kwargs))
            except Exception as e:
                logger.warning(f"[rebalance] Skipping {symbol}: {e}")
                skipped.append(symbol)

        # Appropriate quantity is given by weight * portfolio balance
        balance_info = self.get_balance_information()
        if balance_info is None:
            logger.error("[rebalance] Could not fetch account balance; skipping rebalance")
            return order_list
        total_balance = sum(balance_info.values())

        # Verify that sum of the absolute values of weights is less than total portfolio leverage.
        # The tolerance absorbs floating-point noise from upstream renormalisation, which can
        # leave an exactly-1.0 target reading as 1.0000000000000002.
        if sum([abs(val) for val in weights.values()]) > self.leverage + 1e-6:
            raise ValueError("Total portfolio weighting exceeds the portfolio's leverage, invalid weights")

        # Determine the appropriate delay to process the specified number of orders each minute
        delay_seconds = 60 / orders_per_minute

        # Sets to keep track of processed symbols
        processed_symbols = set()

        # List to keep track of positions that we need to purchase additional shares of
        purchase_adjustments_list = []

        # Iterate through positions and sell off any positions that we hold too many shares of
        # Note: we need to sell before making purchases to ensure we have cash available to make those purchases
        positions = self.get_positions()
        if positions is None:
            logger.warning("[rebalance] Could not fetch positions; treating portfolio as flat")
            positions = []
        current_quantities = {position.symbol: position.quantity for position in positions}
        for position in positions:
            symbol = position.symbol
            cur_price = position.current_price
            cur_quantity = position.quantity

            if symbol in weights:
                desired_dollar_amount = weights[symbol] * total_balance
                current_dollar_amount = cur_price * cur_quantity
                difference = desired_dollar_amount - current_dollar_amount
                if difference < 0:
                    if abs(difference) < cur_price:
                        processed_symbols.add(symbol)
                        continue
                    # Difference < 0 -> we need to sell/short to achieve the desired position
                    # We want to process selling/shorting first as it does not require us to have cash available.
                    submit(
                        self.add_position_cash,
                        symbol=symbol,
                        dollar_amount=difference,
                        current_quantities=current_quantities,
                    )
                    processed_symbols.add(symbol)
                    time.sleep(delay_seconds)
                elif difference > 0:
                    if difference < cur_price:
                        processed_symbols.add(symbol)
                        continue
                    # Buying requires cash, so we will add it to a list to be processed after all selling occurs.
                    purchase_adjustments_list.append((symbol, difference))
            else:
                # Symbol not in desired portfolio weights, so we must close our current position in that symbol.
                # By purchasing shares equal to -(cur_quantity) we either sell shares to eliminate a long position or
                # buy shares to eliminate a short position
                submit(
                    self.add_position_shares,
                    symbol=symbol,
                    shares=(-cur_quantity),
                    current_quantities=current_quantities,
                )
                processed_symbols.add(symbol)
                time.sleep(delay_seconds)

        # Adjust positions we currently hold to match the supplied weights in the weights dict argument
        for symbol, difference in purchase_adjustments_list:
            submit(
                self.add_position_cash,
                symbol=symbol,
                dollar_amount=difference,
                current_quantities=current_quantities,
            )
            processed_symbols.add(symbol)
            time.sleep(delay_seconds)

        # The set difference of weights_symbols - processed_symbols will be the set of symbols that have yet to be
        # processed (i.e. symbols that are in the weights dictionary but are not current positions in the portfolio
        # OR symbols where we had to close an opposite current position and would now like to enter the desired
        # position)
        weights_symbols = set(weights.keys())
        remaining_symbols = weights_symbols.difference(processed_symbols)

        for symbol in remaining_symbols:
            desired_dollar_amount = weights[symbol] * total_balance
            submit(
                self.add_position_cash,
                symbol=symbol,
                dollar_amount=desired_dollar_amount,
                current_quantities=current_quantities,
            )
            time.sleep(delay_seconds)

        if skipped:
            logger.warning(
                f"[rebalance] Skipped {len(skipped)} symbol(s) after order failures: "
                f"{', '.join(skipped)}"
            )

        return order_list

    def add_position_shares(self, symbol: str, shares: int, order_type: str = 'market',
                            time_in_force: str = 'day',
                            current_quantities: Optional[Dict[str, int]] = None) -> Order:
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
                                               time_in_force=time_in_force,
                                               current_quantities=current_quantities)

    def add_position_cash(self, symbol: str, dollar_amount: float, order_type: str = 'market',
                          time_in_force: str = 'day',
                          current_quantities: Optional[Dict[str, int]] = None) -> Order:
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
                                               time_in_force=time_in_force,
                                               current_quantities=current_quantities)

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
