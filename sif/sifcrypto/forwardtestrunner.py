import asyncio
import datetime
from sif.sifcrypto.abstractcryptoalpha import DummyAlpha, BidAtBestAskAlpha
from sif.sifcrypto.binanceusforwardtester import BinanceUsForwardTester
from sif.sifcrypto.types import Currency, Pair


async def run():
    pair = Pair(base=Currency.BTC, quote=Currency.USDT)
    alpha = BidAtBestAskAlpha(pair)
    timeout = datetime.timedelta(seconds=10)
    holdings = {Currency.USDT: 1000}
    delay_time = datetime.timedelta(seconds=2)
    tester = BinanceUsForwardTester(alpha, pair, timeout, holdings, delay_time)
    await tester.forward_test()
    print(tester.holdings)


if __name__ == "__main__":
    asyncio.run(run())
