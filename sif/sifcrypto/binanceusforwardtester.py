import datetime
import websockets
from sif.sifcrypto.abstractcryptoalpha import AbstractCryptoAlpha
from sif.sifcrypto.types import Pair


class BinanceUsForwardTester:
    def __init__(self, alpha: AbstractCryptoAlpha, pair: Pair, timeout: datetime.timedelta):
        self.alpha: AbstractCryptoAlpha = alpha
        self.pair: Pair = pair
        self.pair_str: str = self.pair_to_str(pair)
        self.start_time: datetime = datetime.datetime.now()
        self.end_time: datetime = self.start_time + timeout

    def pair_to_str(self, pair: Pair) -> str:
        return (pair.base.name + pair.quote.name).lower()

    async def connect(self) -> websockets.WebSocketClientProtocol:
        uri = 'wss://stream.binance.us:9443/ws/' + self.pair_str + '@depth' # Updates once per second
        websocket = await websockets.connect(uri)
        return websocket

    async def handle_update(self, websocket: websockets.WebSocketClientProtocol) -> None:
        update = await websocket.recv()
        print(update)
