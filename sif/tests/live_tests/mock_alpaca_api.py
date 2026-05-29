class MockAccount:
    def __init__(self, cash, equity):
        # Storing variables as strings since the actual API responses have them as Strings
        self.cash = str(cash)
        self.equity = str(equity)


class MockTrade:
    def __init__(self, price):
        self.price = price


class MockAlpacaAPI:
    """
        Hardcoded responses to the same methods that the Alpaca REST API uses.`
        Used for unit testing the AlpacaExecutionAPI class.
    """

    def __init__(self, cash, equity):
        # Storing variables as strings since the actual API responses have them as Strings
        self.cash = cash
        self.equity = equity

    def get_account(self) -> MockAccount:
        return MockAccount(self.cash, self.equity + self.cash)

    def get_last_trade(self, symbol):
        # Returns 500 regardless of ticker to simplify testing
        return MockTrade(price=500.0)

    def get_latest_trade(self, symbol):
        # Returns 500 regardless of ticker to simplify testing
        return MockTrade(price=500.0)

# TODO: If we want additional testing coverage/capabilities, build out basic tracking of positions and buy/sell orders
#  to this class. However, note that this would also add the potential for errors in the implementation of the mock API.
