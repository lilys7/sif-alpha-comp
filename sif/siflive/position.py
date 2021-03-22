import uuid
from datetime import datetime


class Position:

    def __init__(self, symbol: str, value: float, quantity: int, last_updated: datetime, buy_price: float,
                 current_price: float, gain: float, side: str):
        self.symbol = symbol
        self.value = value
        self.quantity = quantity
        # TODO: what exactly is the purpose of this ID? Currently a new one is generated every time we get_positions()
        self.position_id = uuid.uuid1()
        self.buy_price = buy_price
        self.last_updated = last_updated
        self.side = side  # We currently only support long positions
        self.current_price = current_price
        self.gain = gain

    def __str__(self):
        return f' Position{{ symbol: {self.symbol}, value: {self.value}, quantity: {self.quantity}, ' \
               f'position_id: {self.position_id}, buy_price: {self.buy_price}, last_updated: {self.last_updated}, ' \
               f'side: {self.side}, current_price: {self.current_price}, gain: {self.gain} }}'

    def __repr__(self):
        return self.__str__()
