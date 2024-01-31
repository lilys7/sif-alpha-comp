import datetime
import json
import requests
import websockets
from typing import Any, Dict, List
from sif.sifcrypto.abstractcryptoalpha import AbstractCryptoAlpha
from sif.sifcrypto.orderbook import OrderBook
from sif.sifcrypto.types import Currency, Exchange, Order, Pair


MAX_ORDERS_PER_SECOND = 10  # Rate limit: See rate_limits.json
ROUNDING_PLACES = 4


class BinanceUsForwardTester:
    """Currently, this only works for a single alpha and a single pair.
    Can easily extend by taking a list of alphas and getting their pairs."""

    def __init__(
        self,
        alpha: AbstractCryptoAlpha,
        pair: Pair,
        timeout: datetime.timedelta,
        holdings: Dict[Currency, float],
    ) -> None:
        self.alpha: AbstractCryptoAlpha = alpha
        self.pair: Pair = pair
        self.start_time: datetime = datetime.datetime.now()
        self.end_time: datetime = self.start_time + timeout
        self.holdings: Dict[
            Currency, float
        ] = holdings  # TODO: Change to holdings over time
        self.last_update_id: int = 0
        # Overkill to have a dict of exchanges for only 1 exchange,
        # but this means we can use the same alpha definition for multiple exchanges
        self.buy_orders: Dict[Pair, Dict[Exchange, OrderBook]] = {self.pair: {}}
        self.sell_orders: Dict[Pair, Dict[Exchange, OrderBook]] = {self.pair: {}}
        self.pending_buy_orders: Dict[Pair, Dict[Exchange, List[Order]]] = {
            self.pair: {}
        }
        self.pending_sell_orders: Dict[Pair, Dict[Exchange, List[Order]]] = {
            self.pair: {}
        }
        self.websocket: websockets.WebSocketClientProtocol = None

    def pair_to_str(self, pair: Pair) -> str:
        return (pair.base.name + pair.quote.name).lower()

    def normalize(self, x: Any) -> float:
        """Keys in a hashmap should follow a consistent format, so we will round floats to use them as keys.
        Alternatively, we could keep the floats in their string representation, but we would then have to
        cast them whenever we wanted to do numerical computations."""
        return round(float(x), ROUNDING_PLACES)

    def get_starting_order_book_depth(self) -> None:
        # This endpoint takes pair in uppercase, while websockets take pair in lowercase
        resp = requests.get(
            "https://api.binance.us/api/v3/depth?symbol="
            + self.pair_to_str(self.pair).upper()
            + "&limit=1000"
        ).json()  # limit can go up to 5000
        self.last_update_id = int(resp["lastUpdateId"])
        buy_orders = [
            Order(self.normalize(bid[0]), self.normalize(bid[1]))
            for bid in resp["bids"]
        ]
        sell_orders = [
            Order(-self.normalize(ask[0]), self.normalize(ask[1]))
            for ask in resp["asks"]
        ]  # ask has negative price
        self.buy_orders[self.pair][Exchange.BINANCEUS] = OrderBook(buy_orders)
        self.sell_orders[self.pair][Exchange.BINANCEUS] = OrderBook(sell_orders)
        print(f"{len(self.buy_orders[self.pair][Exchange.BINANCEUS])} bids")
        print(f"{len(self.sell_orders[self.pair][Exchange.BINANCEUS])} asks")

    async def connect(self) -> None:
        uri = (
            "wss://stream.binance.us:9443/ws/" + self.pair_to_str(self.pair) + "@depth"
        )  # updates every second
        # @depth@100ms gives updates every 100ms
        self.websocket = await websockets.connect(uri)

    def update_orderbook(
        self, order_book: OrderBook, updates: List[List[str]], buy: bool
    ) -> None:
        for update in updates:
            price, volume = (2 * int(buy) - 1) * self.normalize(
                update[0]
            ), self.normalize(update[1])
            order = Order(price, volume)
            order_book.insert(order)

    def sort_pending_orders(self) -> None:
        for pair in self.pending_buy_orders:
            for exchange in self.pending_buy_orders[pair]:
                # Buy orders have positive price, so best buy has highest price
                self.pending_buy_orders[pair][exchange].sort(
                    key=lambda o: o.price, reverse=True
                )
        for pair in self.pending_sell_orders:
            for exchange in self.pending_sell_orders[pair]:
                # Sell orders have negative price, so best also has highest price
                self.pending_sell_orders[pair][exchange].sort(
                    key=lambda o: o.price, reverse=True
                )

    def execute_matching_pending_orders(self, buy: bool) -> None:
        """Computes what pending orders could execute and updates holdings accordingly.
        TODO: The same order could be used to match multiple times, even across multiple timeframes.
        Should we keep an additional field to track the remaining available volume for us to match with?
        """
        if buy:
            pending_orders = self.pending_buy_orders
            matching_orders = self.sell_orders
            does_match = lambda pending, matching: pending.price >= -matching.price
        else:
            pending_orders = self.pending_sell_orders
            matching_orders = self.buy_orders
            does_match = lambda pending, matching: -pending.price <= matching.price

        for pair in pending_orders:
            for exchange in pending_orders[pair]:
                # TODO: Implement iterator in OrderBook
                for pending_order in pending_orders[pair][exchange]:
                    volume = 0
                    for matching_order in matching_orders[pair][exchange]:
                        if does_match(
                            pending_order, matching_order
                        ):  # TODO: Check that this logic is correct
                            volume += matching_order.volume
                            if volume >= pending_order.volume:
                                volume = pending_order.volume
                                break
                    # TODO: Verify that we have the holdings to make this possible
                    if buy:
                        self.holdings[pair.quote] -= volume
                        self.holdings[pair.base] += volume
                    else:
                        self.holdings[pair.quote] += volume
                        self.holdings[pair.base] -= volume

    async def handle_update(self) -> None:
        # Update local order book with order book update
        update = json.loads(await self.websocket.recv())
        print("received update")
        print(update)
        print(f'{len(update["b"])} bids')
        print(f'{len(update["a"])} asks')
        if int(update["u"]) <= self.last_update_id:
            return
        self.update_orderbook(
            self.buy_orders[self.pair][Exchange.BINANCEUS], update["b"], True
        )
        self.update_orderbook(
            self.sell_orders[self.pair][Exchange.BINANCEUS], update["a"], False
        )

        # Check if any pending orders would execute
        # Assumes pending orders are sorted

        # Generate new orders from alpha based on updated state
        print(f"{len(self.buy_orders[self.pair][Exchange.BINANCEUS])} bids")
        print(f"{len(self.sell_orders[self.pair][Exchange.BINANCEUS])} asks")
        new_buy_orders, new_sell_orders = self.alpha.process_tick(
            self.buy_orders,
            self.sell_orders,
            self.pending_buy_orders,
            self.pending_sell_orders,
            self.holdings,
        )
        # This is only safe if we get updates at a maximum frequency of once per second.
        # Future work could be done to properly handle rate limits in higher frequency conditions.
        # This means that alphas should submit their most "important" orders first.
        if len(new_buy_orders[self.pair][Exchange.BINANCEUS]) > MAX_ORDERS_PER_SECOND:
            new_buy_orders[self.pair][Exchange.BINANCEUS] = new_buy_orders[self.pair][
                Exchange.BINANCEUS
            ][:MAX_ORDERS_PER_SECOND]
        if len(new_sell_orders[self.pair][Exchange.BINANCEUS]) > MAX_ORDERS_PER_SECOND:
            new_sell_orders[self.pair][Exchange.BINANCEUS] = new_sell_orders[self.pair][
                Exchange.BINANCEUS
            ][:MAX_ORDERS_PER_SECOND]
        self.pending_buy_orders += new_buy_orders
        self.pending_sell_orders += new_sell_orders
        self.sort_pending_orders()

    def is_complete(self) -> bool:
        return datetime.datetime.now() >= self.end_time
