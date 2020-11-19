from typing import Dict
from sif_project.live_execution.position import Position
from sif_project.live_execution.execution_apis.api_options import ExecutionAPIOption

"""
Please note that the API is throttled, currently 200 requests per minute, per account. If your client exceeds this number,
 a 429 Too many requests status will be returned and this library will retry according to the retry environment variables as configured.
"""


class Portfolio:

    @staticmethod
    def create_execution_api(execution_api_option: ExecutionAPIOption, balance: float):
        if execution_api_option is ExecutionAPIOption.ALPACA:
        # Do Alpaca stuff
        else:
            raise Exception(
                f"Invalid execution API option. Valid options are {[name for name, value in ExecutionAPIOption.__members__.items()]}")

    def __init__(self, balance: float = 1e6, execution_api_option: ExecutionAPIOption = ExecutionAPIOption.ALPACA,
                 is_paper_portfolio: bool = True):
        self.balance = balance
        self.execution_api = Portfolio.create_execution_api(execution_api_option, balance)
        self.is_paper_portfolio = is_paper_portfolio

    def rebalance(self, weights: Dict[str, float]):
        pass

    def add_position(self, ticker: str, shares: int = None, dollar_amount: float = None):
        # Makes API call, confirms that it successfully went through
        # May need to separate the process of submitting an order and then actually adding the position
        # Callback confirmation of successful order?
        pass


"""
Portfolio
Should be very abstract so we can easily change API if we would like

__init__(balance: float=1e6)

set balance to balance, create instance variables for weights, positions, etc



rebalance(weights: Dict[str, float])

verify weights are valid and update valid
processes trades / position updates needed to rebalance to given weights



add_position(ticker, shares=None, dollar_amount=None)

Buys stock and adds position (if possible) to live_execution, accepts shares amount XOR dollar_amount

"""
