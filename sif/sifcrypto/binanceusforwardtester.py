import asyncio
import datetime
import websockets
from sif.sifcrypto.types import Currency, Pair


class BinanceUsForwardTester:
    def __init__(self, pair: Pair, timeout: datetime.timedelta):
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

# For testing
async def run():
    pair = Pair(base=Currency.ETH, quote=Currency.BTC)
    timeout = datetime.timedelta(seconds=10)
    tester = BinanceUsForwardTester(pair, timeout)
    websocket = await tester.connect()
    while True:
        await tester.handle_update(websocket)

if __name__ == '__main__':
    asyncio.run(run())
