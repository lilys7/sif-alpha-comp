import math
from typing import List, Optional, Dict
import alpaca_trade_api as tradeapi
import alpaca_trade_api.entity
from loguru import logger
from sif_project.live_execution.execution_apis.abstract_execution_api import AbstractExecutionAPI
from sif_project.live_execution.order import Order
from sif_project.live_execution.position import Position
from sif_project.configs.db_config import ALPACA_API_PUBLIC_KEY, ALPACA_API_SECRET_KEY

"""
Note from the Alpaca docs: 
Please note that the API is throttled, currently 200 requests per minute, per account. If your 
client exceeds this number, a 429 Too many requests status will be returned and this library will retry according to 
the retry environment variables as configured. 
"""


# TODO: Point logging towards an external file instead of just std err

class AlpacaExecutionAPI(AbstractExecutionAPI):

    def __init__(self):
        # TODO: use environment variables instead of hardcoding our API key...
        self.api = tradeapi.REST(ALPACA_API_PUBLIC_KEY, ALPACA_API_SECRET_KEY,
                                 base_url='https://paper-api.alpaca.markets')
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
                     cash_amount: Optional[float] = None) -> Order:
        """

        Args:
            symbol:
            order_type:
            time_in_force:
            quantity:
            cash_amount:

        Returns:

        """

        # TODO: Test that we actually have enough available cash to place this order

        # TODO: If you sell stock that you do not hold a position in, Alpaca automatically converts to a short sell,
        #  we need to determine if we would like to include this behavior (I'm leaning towards enforcing an explicit
        #  short sell option rather than having it happen automatically)

        # If both quantity and cash_amount are defined (which should not occur), we default to using quantity
        if quantity is not None:
            order_side = 'buy' if quantity > 0 else 'sell'
            quantity = abs(quantity)
            try:
                if order_side == 'buy':
                    self.check_enough_cash_for_order(symbol=symbol, quantity=quantity)
                order_res = self.api.submit_order(symbol=symbol, qty=quantity, side=order_side, type=order_type,
                                                  time_in_force=time_in_force)
                sif_order = self.alpaca_order_to_sif_order(order_res)
                logger.info(f'Submitted quantity order via Alpaca API: {sif_order}')
                return sif_order

            except (tradeapi.rest.APIError, tradeapi.rest.HTTPError) as api_err:
                logger.exception(f'Error in API call while attempting to submit order, see the following message for '
                                 f'additional details: {api_err}')
                return None
        elif cash_amount is not None:
            order_side = 'buy' if cash_amount > 0 else 'sell'
            cash_amount = abs(cash_amount)
            try:
                # Get current price
                cur_price = self.api.get_last_trade(symbol=symbol).price
                # Convert cash amount to share quantity using current share price
                quantity_at_cur_price = math.floor(cash_amount / cur_price)
                if order_side == 'sell' and quantity_at_cur_price == 0:
                    """
                    BANDAID FIX:
                    See the portfolio rebalance method for more description. We are basically choosing to always sell
                    a share of an asset even if we didn't need to sell just because we want to ensure we have cash
                    available.
                    """
                    quantity_at_cur_price = 1

                if quantity_at_cur_price > 0:
                    if order_side == 'buy':
                        self.check_enough_cash_for_order(symbol=symbol, quantity=quantity_at_cur_price)

                    order_res = self.api.submit_order(symbol=symbol, qty=quantity_at_cur_price, side=order_side,
                                                      type=order_type, time_in_force=time_in_force)
                    sif_order = self.alpaca_order_to_sif_order(order_res)
                    logger.info(f'Submitted cash order via Alpaca API: {sif_order}')
                    return sif_order
                else:
                    logger.info(f'Cash amount is less than the current price, cannot purchase or sell: {symbol}. '
                                f'Current price is {cur_price} and cash_amount of {order_side} order was {cash_amount}.')
                    return None

            except (tradeapi.rest.APIError, tradeapi.rest.HTTPError) as api_err:
                logger.exception(f'Error in API call while attempting to submit order, see the following message for '
                                 f'additional details: {api_err}')
                return None

    def check_enough_cash_for_order(self, symbol: str, quantity: int) -> None:
        cur_price = self.api.get_last_trade(symbol=symbol).price
        cur_available_cash = self.get_account_balance()['cash']
        if cur_price * quantity > cur_available_cash:
            logger.exception(f'Insufficient available cash to process the following order: '
                             f'{quantity} shares of {symbol} at current price of {cur_price}. '
                             f'Cur available cash is {cur_available_cash}')
            raise ValueError('Insufficient available cash')

    def get_orders(self, status: str, num_orders: int) -> List[Order]:
        """

        Args:
            status:
            num_orders:

        Returns:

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

        Args:
            symbols:

        Returns:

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

        Returns:

        """
        try:
            alpaca_positions: List[tradeapi.entity.Position] = self.api.list_positions()

            sif_positions: List[Position] = []
            for alpaca_position in alpaca_positions:
                sif_positions.append(self.alpaca_position_to_sif_position(alpaca_position))

            return sif_positions

        except tradeapi.rest.APIError as api_err:
            logger.exception(f'Error in API call while attempting to get all positions, see the following message for '
                             f'additional details: {api_err}')
            return None

    def alpaca_order_to_sif_order(self, alpaca_order: tradeapi.entity.Order) -> Order:
        """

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

    def alpaca_position_to_sif_position(self, alpaca_position: tradeapi.entity.Position) -> Position:
        """

        Args:
            alpaca_position:

        Returns:
            A SIF Position

        """
        return Position(symbol=alpaca_position.symbol,
                        value=alpaca_position.market_value,
                        quantity=int(alpaca_position.qty),
                        last_updated=self.get_alpaca_position_fill_date(alpaca_position),
                        buy_price=float(alpaca_position.avg_entry_price),
                        current_price=float(alpaca_position.lastday_price),
                        gain=float(alpaca_position.unrealized_pl),
                        side=alpaca_position.side)

    def get_alpaca_position_fill_date(self, alpaca_position: tradeapi.entity.Position) -> Optional[Position]:
        """
        Alpaca positions do not include their purchase date by default (as a single position could be contributed to by
        multiple orders). In order to determine a buy date for a position, we query the list of orders from Alpaca and
        determine which order's symbol matches the position we want to get the buy date for.
        Args:
            alpaca_position:

        Returns:
            None if no corresponding order is found, else the date of the first (most recent) order in the order
        list that matches the position's symbol.

        """
        try:
            orders = self.api.list_orders(status='all', limit=500)
            for order in orders:
                if order.symbol == alpaca_position.symbol:
                    # TODO: How are we handling this date (in terms of type (datetime?) and whether we want to deal
                    #  with timezones)
                    return order.created_at
            return None
        except tradeapi.rest.APIError as api_err:
            logger.exception(f'Error in API call while attempting to list positions, see the following message for '
                             f'additional details: {api_err}')
            return None
