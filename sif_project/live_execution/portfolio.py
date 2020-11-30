from typing import Dict, List, Optional
from sif_project.live_execution.position import Position
from sif_project.live_execution.execution_apis.api_options import ExecutionAPIOption
from sif_project.live_execution.execution_apis.alpaca_execution_api import AlpacaExecutionAPI
from sif_project.live_execution.execution_apis.alpaca_execution_api import AbstractExecutionAPI

"""
Note from the docs:
Please note that the API is throttled, currently 200 requests per minute, per account. If your client exceeds this number,
 a 429 Too many requests status will be returned and this library will retry according to the retry environment variables as configured.
"""


class Portfolio:

    @staticmethod
    def create_execution_api(execution_api_option: ExecutionAPIOption) -> AbstractExecutionAPI:
        if execution_api_option is ExecutionAPIOption.ALPACA:
            return AlpacaExecutionAPI()
        else:
            raise ValueError(
                f"Invalid execution API option. Valid options are "
                f"{[name for name, value in ExecutionAPIOption.__members__.items()]}")

    def __init__(self, execution_api_option: ExecutionAPIOption = ExecutionAPIOption.ALPACA,
                 is_paper_portfolio: bool = True):
        self.execution_api = Portfolio.create_execution_api(execution_api_option)
        balance_information = self.execution_api.get_account_balance()
        self.is_paper_portfolio = is_paper_portfolio

    def rebalance(self, weights: Dict[str, float]):
        # Adjust all positions that are currently in the Portfolio, then
        pass

    def add_position(self, ticker: str, shares: Optional[int] = None, dollar_amount: float = None):
        pass

    def get_positions(self, symbols: Optional[List[str]] = None) -> List[Position]:
        """
        Queries API to get portfolio positions. By default, will return all positions. However, a list of tickers can be
        passed in to specify if one would like to get specific positions.
        Args:
            symbols: Default value of None, otherwise a List of ticker strings

        Returns:
            A list of SIF Position objects representing current portfolio positions
            # TODO: Might want to change this to a different format
        """
        if symbols is None:
            # Get all tickers
            return self.execution_api.get_all_positions()
        else:
            # Get specific tickers
            # TODO: Except if an incorrect ticker is supplied?
            return self.execution_api.get_positions(symbols)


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
