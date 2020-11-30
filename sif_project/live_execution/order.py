from datetime import datetime


class Order:
    def __init__(self, symbol: str, quantity: int, order_side: str, order_type: str, time_in_force: str, submission_time: datetime):
        self.symbol = symbol
        self.quantity = quantity
        self.order_side = order_side
        self.order_type = order_type
        self.time_in_force = time_in_force
        self.submission_time = submission_time
