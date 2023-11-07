import datetime
import json
import requests
import websockets
from typing import Any, Dict, List
from sif.sifcrypto.abstractcryptoalpha import AbstractCryptoAlpha
from sif.sifcrypto.orderbook import OrderBook
from sif.sifcrypto.types import Currency, Exchange, Order, Pair


ROUNDING_PLACES = 4

class BinanceUsForwardTester:
    """Currently, this only works for a single alpha and a single pair.
    Can easily extend by taking a list of alphas and getting their pairs."""
    def __init__(
            self,
            alpha: AbstractCryptoAlpha,
            pair: Pair,
            timeout: datetime.timedelta,
            holdings: Dict[Currency, float]
        ) -> None:
        self.alpha: AbstractCryptoAlpha = alpha
        self.pair: Pair = pair
        self.pair_str: str = self.pair_to_str(pair)
        self.start_time: datetime = datetime.datetime.now()
        self.end_time: datetime = self.start_time + timeout
        self.holdings: Dict[Currency, float] = holdings
        self.last_update_id: int = 0
        # Overkill to have a dict of exchanges for only 1 exchange,
        # but means we can use the same alpha definition for multiple exchanges
        # Key is pair string to make hashing easy
        self.buy_orders: Dict[str, Dict[Exchange, OrderBook]] = {self.pair_str: {}}
        self.sell_orders: Dict[str, Dict[Exchange, OrderBook]] = {self.pair_str: {}}
        self.pending_buy_orders: Dict[str, Dict[Exchange, List[Order]]] = {self.pair_str: []}
        self.pending_sell_orders: Dict[str, Dict[Exchange, List[Order]]] = {self.pair_str: []}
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
        resp = requests.get('https://api.binance.us/api/v3/depth?symbol=' + self.pair_str.upper() + '&limit=1000').json() # limit can go up to 5000
        self.last_update_id = int(resp['lastUpdateId'])
        # TODO: Update order book to this data structure and let backtester handle checking if order has been fulfilled
        # Dictionary of (price: order) where order is an object and all orders are in a linked list sorted by price 
        # O(1) lookup, O(1) update, O(n) traverse sorted
        buy_orders = [Order(self.normalize(bid[0]), self.normalize(bid[1])) for bid in resp['bids']]
        sell_orders = [Order(-self.normalize(ask[0]), self.normalize(ask[1])) for ask in resp['asks']]
        self.buy_orders[self.pair_str][Exchange.BINANCEUS] = OrderBook(buy_orders)
        self.sell_orders[self.pair_str][Exchange.BINANCEUS] = OrderBook(sell_orders)
        print(f'{len(self.buy_orders[self.pair_str][Exchange.BINANCEUS])} bids')
        print(f'{len(self.sell_orders[self.pair_str][Exchange.BINANCEUS])} asks')

    async def connect(self) -> None:
        uri = 'wss://stream.binance.us:9443/ws/' + self.pair_str + '@depth' # updates every second
        # @depth@100ms gives updates every 100ms
        self.websocket = await websockets.connect(uri)

    def update_orderbook(self, order_book: OrderBook, updates: List[List[str]], buy: bool) -> None:
        for update in updates:
            price, volume = (2 * int(buy) - 1) * self.normalize(update[0]), self.normalize(update[1])
            order = Order(price, volume)
            order_book.insert(order)

    async def handle_update(self) -> None:
        update = json.loads(await self.websocket.recv())
        print('received update')
        print(update)
        print(f'{len(update["b"])} bids')
        print(f'{len(update["a"])} asks')
        if int(update['u']) <= self.last_update_id:
            return
        self.update_orderbook(self.buy_orders[self.pair_str][Exchange.BINANCEUS], update['b'], True)
        self.update_orderbook(self.sell_orders[self.pair_str][Exchange.BINANCEUS], update['a'], False)
        print(f'{len(self.buy_orders[self.pair_str][Exchange.BINANCEUS])} bids')
        print(f'{len(self.sell_orders[self.pair_str][Exchange.BINANCEUS])} asks')

    def is_complete(self) -> bool:
        return datetime.datetime.now() >= self.end_time
