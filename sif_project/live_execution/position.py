# Position
#
# __init__(ticker: str, shares: int, id=None,...) For now this can be really simple, just stores basic information
# about trade position: ticker, shares, short/long, buy_price, buy_date, current_price, gain. Generates a unique id
# if not given The idea is that in the future our positions can work dynamically, having active stop losses,
# profit taking; having their own strategies built in them. Also very important for minotring capabilities,
# we are able to track each position internally.

class Position:

    def __init__(self, ticker: str, share: int, position_id: int = None):
        self.ticker = ticker
        self.share = share
        self.position_id = position_id
