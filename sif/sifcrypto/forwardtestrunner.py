import asyncio
import datetime
from sif.sifcrypto.binanceusforwardtester import BinanceUsForwardTester
from sif.sifcrypto.types import Currency, Pair


async def run():
    alpha = None
    pair = Pair(base=Currency.ETH, quote=Currency.BTC)
    timeout = datetime.timedelta(seconds=10)
    tester = BinanceUsForwardTester(alpha, pair, timeout)
    websocket = await tester.connect()
    while True:
        await tester.handle_update(websocket)

if __name__ == '__main__':
    asyncio.run(run())