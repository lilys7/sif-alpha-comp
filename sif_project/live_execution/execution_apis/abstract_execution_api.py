from abc import ABC


class AbstractExecutionAPI(ABC):

    def submit_order(self):
        pass

    def get_orders(self):
        pass

    def get_position(self):
        pass

    def get_all_positions(self):
        pass
