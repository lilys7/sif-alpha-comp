from datetime import datetime


class Order:
    def __init__(self, symbol: str, quantity: int, order_side: str, order_type: str, time_in_force: str,
                 submission_time: datetime):
        self.symbol = symbol
        self.quantity = quantity
        self.order_side = order_side
        self.order_type = order_type
        self.time_in_force = time_in_force
        self.submission_time = submission_time

    def __str__(self):
        return f' Order{{ symbol: {self.symbol}, quantity: {self.quantity}, order_side: {self.order_side}, ' \
               f'order_type: {self.order_type}, time_in_force: {self.time_in_force}, ' \
               f'submission_time: {self.submission_time} }}'

    def __repr__(self):
        return self.__str__()
