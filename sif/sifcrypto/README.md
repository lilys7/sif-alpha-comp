# SIF Crypto: Cryptocurrent Data Collection, Strategy Development, and Backtesting

## Alpha

Inherit from `AbstractCryptoAlpha` defined in `abstractcryptoalpha.py` to create an alpha.
An alpha is a function from the current state to the orders to place.

## Forward Tester

Forward test an alpha using the `BinanceUSForwardTester` in `binanceusforwardtester.py`.
Run the forward tester using a script like `forwardtestrunner.py`.
Orders from the alpha are matched against existing orders in the order book.
Thus, a forward test is an approximation. The impact of the orders placed by the alpha are not accounted for.
