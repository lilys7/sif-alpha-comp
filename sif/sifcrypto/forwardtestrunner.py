import asyncio

from sif.sifcrypto.binanceusforwardtester import BinanceUsForwardTester


async def run():
    pair = None  # Pair
    alpha = None  # AbstractCryptoAlpha
    timeout = None  # datetime.timedelta
    holdings = None  # dict[Currency: float]
    delay_time = None  # datetime.timedelta
    tester = BinanceUsForwardTester(alpha, pair, timeout, holdings, delay_time)
    await tester.forward_test()
    print(tester.holdings)


if __name__ == "__main__":
    asyncio.run(run())
