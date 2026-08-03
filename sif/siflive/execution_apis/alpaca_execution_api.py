import math
import time
from datetime import datetime
from typing import Dict, List, Optional

import alpaca_trade_api as tradeapi
import alpaca_trade_api.entity
from loguru import logger

from sif.siflive.execution_apis.abstract_execution_api import \
    AbstractExecutionAPI
from sif.siflive.order import Order
from sif.siflive.position import Position

"""
Note from the Alpaca docs:
Please note that the API is throttled, currently 200 requests per minute, per account. If your
client exceeds this number, a 429 Too many requests status will be returned and this library will retry according to
the retry environment variables as configured.
"""


# TODO: Point logging towards siflogs

class AlpacaExecutionAPI(AbstractExecutionAPI):

    def __init__(self, api_public_key: str = None, api_secret_key: str = None,
                 api_initializer=None, paper: bool = True):
        if api_initializer is None:
            base_url = (
                'https://paper-api.alpaca.markets' if paper
                else 'https://api.alpaca.markets'
            )
            api_initializer = tradeapi.REST(api_public_key, api_secret_key, base_url=base_url)
        self.api = api_initializer
        self.account = self.api.get_account()

    def get_account_balance(self) -> Dict[str, float]:
        """

        Returns: a dict of two elements, the cash balance of the portfolio and the equity balance of the portfolio

        """
        try:
            account_info = self.api.get_account()
            cash_balance = float(account_info.cash)
            # Note: we need to subtract equity - cash because Alpaca returns the (equity + cash) value in the equity
            # field of its Account object
            equity_balance = float(account_info.equity) - cash_balance

            return {'cash': cash_balance, 'equity': equity_balance}

        except tradeapi.rest.APIError as api_err:
            logger.exception(f'Error in API call while attempting to get account info, see the following message for '
                             f'additional details: {api_err}')
            return None

    def submit_order(self, symbol: str, order_type: str, time_in_force: str, quantity: Optional[int] = None,
                     cash_amount: Optional[float] = None,
                     current_quantities: Optional[Dict[str, int]] = None) -> Optional[Order]:
        """
        Submits order requests via the Alpaca API.
        The caller should pass in EITHER an integer quantity or a float cash amount. If both are submitted, this method
        defaults to using the integer quantity as Alpaca naturally uses an int quantity and does not support submitting
        cash amounts. Cash amounts are converted into an integer quantity based on current share price.
        Note: negative cash amounts or share amounts will automatically convert into a short sell if the account does
        not hold a long position in the given ticker.

        Args:
            symbol: str representing the ticker/symbol that an asset trades under
            order_type: str representing type of order, e.g. 'market', 'limit', 'stop_limit' etc.
            time_in_force: str specifying order time-in-force: e.g. day, fill or kill, good until canceled, etc.
                            Currently only supporting the standard 'day' time-in-force designation.
            quantity: int quantity of shares to purchase
            cash_amount: float amount of cash to purchase shares with
            current_quantities: optional cache of current symbol -> signed quantity for this rebalance

        Returns:
            A SIF Order object with order information if the order is successfully submitted
            None if order submission is unsuccessful

        """

        # If both quantity and cash_amount are defined (which should not occur), we default to using quantity
        if quantity is not None:
            order_side = 'buy' if quantity > 0 else 'sell'
            quantity = abs(quantity)
            try:
                if order_side == 'buy':
                    # TODO: closing a short order may take part of the buy order, meaning even if the initial number of
                    #  shares is too large we may still be able to process the order.
                    #  e.g. current holdings of -10 shares, want to add position of 20 shares,
                    #  but only have enough cash for 15 shares. However, after closing the short position, we only need
                    #  to purchase 10 shares instead of 20
                    # TODO: test this assumptiong ^
                    self.check_enough_cash_for_order(symbol=symbol, quantity=quantity)

                # Update quantity and close current position if necessary (flipping from long to short or short to long)
                quantity = self.close_position_if_necessary(symbol, quantity, order_side, current_quantities)

                order_res = self.api.submit_order(symbol=symbol, qty=quantity, side=order_side, type=order_type,
                                                  time_in_force=time_in_force)
                sif_order = self.alpaca_order_to_sif_order(order_res)
                logger.info(f'Submitted quantity order via Alpaca API: {sif_order}')
                return sif_order

            # ValueError is included because check_enough_cash_for_order raises it; without it
            # an insufficient-cash order would propagate up and abort the whole rebalance.
            except (tradeapi.rest.APIError, tradeapi.rest.HTTPError, ValueError) as api_err:
                logger.exception(f'Error in API call while attempting to submit order, see the following message for '
                                 f'additional details: {api_err}')
                return None
        elif cash_amount is not None:
            order_side = 'buy' if cash_amount > 0 else 'sell'
            cash_amount = abs(cash_amount)
            try:
                # Get current price
                cur_price = self.api.get_latest_trade(symbol=symbol).price
                # Convert cash amount to share quantity using current share price
                quantity_at_cur_price = math.floor(cash_amount / cur_price)

                if quantity_at_cur_price > 0:
                    if order_side == 'buy':
                        self.check_enough_cash_for_order(symbol=symbol, quantity=quantity_at_cur_price)

                    # Update quantity and close current position if necessary (flipping from long to short or short to
                    # long)
                    quantity_at_cur_price = self.close_position_if_necessary(
                        symbol, quantity_at_cur_price, order_side, current_quantities
                    )

                    order_res = self.api.submit_order(symbol=symbol, qty=quantity_at_cur_price, side=order_side,
                                                      type=order_type, time_in_force=time_in_force)
                    sif_order = self.alpaca_order_to_sif_order(order_res)
                    logger.info(f'Submitted cash order via Alpaca API: {sif_order}')
                    return sif_order
                else:
                    logger.info(
                        f'Cash amount is less than the current price, cannot purchase or sell: {symbol}. '
                        f'Current price is {cur_price} and cash_amount of {order_side} order was {cash_amount}.'
                    )
                    return None

            # See note above: ValueError comes from check_enough_cash_for_order.
            except (tradeapi.rest.APIError, tradeapi.rest.HTTPError, ValueError) as api_err:
                logger.exception(f'Error in API call while attempting to submit order, see the following message for '
                                 f'additional details: {api_err}')
                return None

    def get_current_quantity(self, symbol: str, current_quantities: Optional[Dict[str, int]] = None) -> int:
        """
        Takes in a symbol and returns the signed quantity of shares of the portfolio's current holdings in that symbol
            OR returns 0 if the symbol is not currently in the portfolio
        Args:
            symbol: str representing symbol/ticker

        Returns: int < 0 if short position, int > 0 if long position, 0 if no position

        """
        if current_quantities is not None:
            return current_quantities.get(symbol, 0)

        portfolio_positions = self.get_all_positions()
        symbols_mapping = {pos.symbol: pos for pos in portfolio_positions}
        return symbols_mapping[symbol].quantity if symbol in symbols_mapping else 0

    def close_position_if_necessary(
        self,
        symbol,
        order_quantity,
        order_side,
        current_quantities: Optional[Dict[str, int]] = None,
    ) -> int:
        """

        Args:
            symbol: str representing symbol/ticker
            order_quantity: amount of shares to be bought/sold
            order_side: buy or sell

        Returns: int > 0 representing the number of shares that should be bought/sold after closing any current
            position in the given symbol

        """
        cur_quantity = self.get_current_quantity(symbol, current_quantities)

        if (order_side == 'sell' and 0 < cur_quantity < order_quantity) \
                or (order_side == 'buy' and -order_quantity < cur_quantity < 0):
            # Need to close current position before processing this order
            abs_cur_quantity = abs(cur_quantity)
            close_position_order = self.api.submit_order(symbol=symbol, qty=abs_cur_quantity, side=order_side,
                                                         type='market', time_in_force='day')
            sif_close_position_order = self.alpaca_order_to_sif_order(close_position_order)
            logger.info(f'Closed current position while processing buy/sell order: {sif_close_position_order}')
            # Wait to allow the order closing the position to finish
            time.sleep(1)
            # TODO: as a more robust solution to sleeping, do we want to do some sort of polling to wait for the
            #  open orders list to be empty?

            return order_quantity - abs_cur_quantity
        else:
            # Position does not need closed before processing order
            return order_quantity

    def check_enough_cash_for_order(self, symbol: str, quantity: int) -> None:
        """
        Checks the Alpaca portfolio's cash balance to ensure that a potential buy order does not try to spend more
        money than the portfolio has available. Currently only used to address buy orders.

        Args:
            symbol: str representing symbol/ticker
            quantity: int > 0 that represents a quantity of the asset to be purchased.

        Returns:

        """
        cur_price = self.api.get_latest_trade(symbol=symbol).price
        cur_available_cash = self.get_account_balance()['cash']
        if cur_price * quantity > cur_available_cash:
            logger.exception(f'Insufficient available cash to process the following order: '
                             f'{quantity} shares of {symbol} at current price of {cur_price}. '
                             f'Cur available cash is {cur_available_cash}')
            raise ValueError('Insufficient available cash to process order')

    def get_orders(self, status: str, num_orders: int) -> List[Order]:
        """
        Gets the most recent orders submitted to our portfolio up until a limit of the 500 most recent orders in a
        single API call.

        Args:
            status: str representing which orders to get, The three options are 'open', 'closed', or 'all'.
            num_orders: An amount of orders < 500 to get.

        Returns:
            A list containing the num_orders most recent orders

        """
        try:
            if num_orders > 500:
                logger.info(f'Attempted to get a list of {num_orders} orders. Alpaca will only return a list of up to '
                            f'500 orders in a single query. Returning 500 orders.')
                num_orders = 500
            alpaca_orders_list = self.api.list_orders(status=status, limit=num_orders)
            sif_orders: List[Order] = []
            for alpaca_order in alpaca_orders_list:
                sif_orders.append(self.alpaca_order_to_sif_order(alpaca_order))

            return sif_orders

        except tradeapi.rest.APIError as api_err:
            logger.exception(f'Error in API call while attempting to list orders, see the following message for '
                             f'additional details: {api_err}')
            return None

    def get_positions(self, symbols: List[str]) -> List[Position]:
        """
        Yields a list of SIF positions from repeated queries to the Alpaca API to get the portfolio's current position
        in each asset from the list of symbols that is passed into the function.

        Args:
            symbols: List of strings representing symbols/tickers

        Returns:
            List of Positions corresponding to the list of symbols that was passed in.

        """
        try:
            alpaca_positions: List[tradeapi.entity.Position] = []
            for symbol in symbols:
                alpaca_positions.append(self.api.get_position(symbol))

            sif_positions: List[Position] = []
            for alpaca_position in alpaca_positions:
                sif_positions.append(self.alpaca_position_to_sif_position(alpaca_position))

            return sif_positions

        except tradeapi.rest.APIError as api_err:
            logger.exception(f'Error in API call while attempting to get positions, see the following message for '
                             f'additional details: {api_err}')
            return None

    def get_all_positions(self) -> List[Position]:
        """
        Yields a list of SIF positions from repeated queries to the Alpaca API to get all of the portfolio's current
        positions

        Returns:
            List of SIF Positions representing all current portfolio positions
        """
        try:
            alpaca_positions: List[tradeapi.entity.Position] = self.api.list_positions()
            alpaca_orders = self.api.list_orders(status='all', limit=500)

            sif_positions: List[Position] = []
            for alpaca_position in alpaca_positions:
                sif_positions.append(self.alpaca_position_to_sif_position(alpaca_position, alpaca_orders))

            return sif_positions

        except tradeapi.rest.APIError as api_err:
            logger.exception(f'Error in API call while attempting to get all positions, see the following message for '
                             f'additional details: {api_err}')
            return None

    def alpaca_order_to_sif_order(self, alpaca_order: tradeapi.entity.Order) -> Order:
        """
        Direct conversion of Alpaca Order to SIF Order.

        Args:
            alpaca_order:

        Returns:
            A SIF Order

        """
        return Order(symbol=alpaca_order.symbol,
                     quantity=int(alpaca_order.qty),
                     order_side=alpaca_order.side,
                     order_type=alpaca_order.type,
                     time_in_force=alpaca_order.time_in_force,
                     submission_time=alpaca_order.created_at)

    def alpaca_position_to_sif_position(
        self,
        alpaca_position: tradeapi.entity.Position,
        alpaca_orders: Optional[List[tradeapi.entity.Order]] = None,
    ) -> Position:
        """
        Direct conversion of Alpaca Position to SIF Position

        Args:
            alpaca_position:

        Returns:
            A SIF Position

        """
        return Position(symbol=alpaca_position.symbol,
                        value=alpaca_position.market_value,
                        quantity=int(alpaca_position.qty),
                        last_updated=self.get_alpaca_position_fill_date(alpaca_position, alpaca_orders),
                        buy_price=float(alpaca_position.avg_entry_price),
                        current_price=float(alpaca_position.lastday_price),
                        gain=float(alpaca_position.unrealized_pl),
                        side=alpaca_position.side)

    def get_alpaca_position_fill_date(
        self,
        alpaca_position: tradeapi.entity.Position,
        alpaca_orders: Optional[List[tradeapi.entity.Order]] = None,
    ) -> Optional[datetime]:
        """
        Alpaca positions do not include their purchase date by default (as a single position could be contributed to by
        multiple orders). In order to determine a buy date for a position, we query the list of orders from Alpaca and
        determine which order's symbol matches the position we want to get the buy date for.
        Args:
            alpaca_position:

        Returns:
            The date of the first (most recent) order in the order list that matches the position's symbol.
            None if no corresponding order is found or if an error occurs

        """
        try:
            if alpaca_orders is None:
                alpaca_orders = self.api.list_orders(status='all', limit=500)
            for order in alpaca_orders:
                if order.symbol == alpaca_position.symbol:
                    return order.created_at.to_pydatetime()
            return None
        except tradeapi.rest.APIError as api_err:
            logger.exception(f'Error in API call while attempting to list positions, see the following message for '
                             f'additional details: {api_err}')
            return None
