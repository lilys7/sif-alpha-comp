import asyncio
import datetime
from sif.sifcrypto.binanceusforwardtester import BinanceUsForwardTester
from sif.sifcrypto.types import Currency, Pair


async def run():
    alpha = None
    pair = Pair(base=Currency.ETH, quote=Currency.BTC)
    timeout = datetime.timedelta(seconds=10)
    holdings = {Currency.USD: 1000}
    tester = BinanceUsForwardTester(alpha, pair, timeout, holdings)
    tester.get_starting_order_book_depth()
    await tester.connect()
    while not tester.is_complete():
        await tester.handle_update()

if __name__ == '__main__':
    asyncio.run(run())
