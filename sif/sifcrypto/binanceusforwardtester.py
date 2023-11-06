import datetime
import json
import requests
import websockets
from typing import Any, Dict, List
from sif.sifcrypto.abstractcryptoalpha import AbstractCryptoAlpha
from sif.sifcrypto.types import Pair

ROUNDING_PLACES = 4

class BinanceUsForwardTester:
    def __init__(self, alpha: AbstractCryptoAlpha, pair: Pair, timeout: datetime.timedelta):
        self.alpha: AbstractCryptoAlpha = alpha
        self.pair: Pair = pair
        self.pair_str: str = self.pair_to_str(pair)
        self.start_time: datetime = datetime.datetime.now()
        self.end_time: datetime = self.start_time + timeout
        self.last_update_id: int = 0
        self.buy_orders: Dict[float, float] = {} # price: volume
        self.sell_orders: Dict[float, float] = {}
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
        # Want data structure that will keep keys sorted but still allow O(1) lookup
        # Python dictionaries are sorted, so we could use these and create a new dictionary every iteration
        # This may be inefficient, so might be better to create our own data structure
        # Could do a list of (price, index of volume) tuples and a separate list of volumes
        # No O(1) lookup
        # Could do a dictionary of (price: order) where order is an object and all orders are in a linked list sorted by price 
        # O(1) lookup, O(1) update, O(n) traverse sorted
        # Heap? Update: O(logn), Traverse (will require sorting): O(nlogn)?
        # Tree? Update: O(logn), Traverse (let's assume orders can match multiple other orders): O(n)
        self.buy_orders = {self.normalize(bid[0]): self.normalize(bid[1]) for bid in resp['bids']}
        self.sell_orders = {self.normalize(ask[0]): self.normalize(ask[1]) for ask in resp['asks']}
        print(f'{len(self.buy_orders)} bids')
        print(f'{len(self.sell_orders)} asks')

    async def connect(self) -> None:
        uri = 'wss://stream.binance.us:9443/ws/' + self.pair_str + '@depth' # updates every second
        # @depth@100ms gives updates every 100ms
        self.websocket = await websockets.connect(uri)

    def update_orderbooks(self, updates: List[List[str]], buy: bool) -> None:
        self_orders = self.buy_orders if buy else self.sell_orders
        for update in updates:
            price, volume = self.normalize(update[0]), self.normalize(update[1])
            if volume == 0 and price in self_orders:
                # Removing a price level
                self_orders.pop(price)
            else:
                self_orders[price] = volume

    async def handle_update(self) -> None:
        update = json.loads(await self.websocket.recv())
        print('received update')
        print(f'{len(update["b"])} bids')
        print(f'{len(update["a"])} asks')
        if int(update['u']) <= self.last_update_id:
            return
        self.update_orderbooks(update['b'], True)
        self.update_orderbooks(update['a'], False)

    def is_complete(self) -> bool:
        return datetime.datetime.now() >= self.end_time
