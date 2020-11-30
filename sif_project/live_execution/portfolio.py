from typing import Dict, List, Optional

from sif_project.live_execution.order import Order
from sif_project.live_execution.position import Position
from sif_project.live_execution.execution_apis.api_options import ExecutionAPIOption
from sif_project.live_execution.execution_apis.alpaca_execution_api import AlpacaExecutionAPI
from sif_project.live_execution.execution_apis.alpaca_execution_api import AbstractExecutionAPI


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
        self.balance_information = self.execution_api.get_account_balance()
        self.is_paper_portfolio = is_paper_portfolio

    def rebalance(self, weights: Dict[str, float]):
        # First, ensure that the weights are valid
        # Then, adjust all positions that are currently in the Portfolio, then add any necessary new positions
        raise NotImplementedError

    # Note: Using two methods instead of trying to inelegantly enforce mutually exclusive arguments, but would
    # appreciate any input on if there is a better way to enforce either a share amount or a cash amount

    def add_position_shares(self, symbol: str, shares: int, buy_or_sell: str, order_type: str = 'market',
                            time_in_force: str = 'day') -> Order:
        return self.execution_api.submit_order(symbol=symbol, quantity=shares, order_side=buy_or_sell,
                                               order_type=order_type, time_in_force=time_in_force)

    def add_position_cash(self, symbol: str, dollar_amount: float):
        # TODO: Alpaca does not have an option to buy based on a cash amount, so will need to convert amount to shares
        raise NotImplementedError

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
