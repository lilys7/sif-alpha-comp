from datetime import datetime
import uuid


# Position
#
# __init__(ticker: str, shares: int, id=None,...) For now this can be really simple, just stores basic information
# about trade position: ticker, shares, short/long, buy_price, buy_date, current_price, gain. Generates a unique id
# if not given The idea is that in the future our positions can work dynamically, having active stop losses,
# profit taking; having their own strategies built in them. Also very important for monitoring capabilities,
# we are able to track each position internally.

class Position:

    def __init__(self, symbol: str, value: float, quantity: int, buy_date: datetime, buy_price: float, current_price: float,
                 gain: float, side: str):
        self.symbol = symbol
        self.value = value
        self.quantity = quantity
        self.position_id = uuid.uuid1()  # TODO: examine whether we need this robust of a unique ID
        self.buy_price = buy_price
        self.buy_date = buy_date
        self.side = side  # We currently only support long positions
        self.current_price = current_price
        self.gain = gain
