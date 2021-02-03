def get_portfolio(portfolio_id: int) -> Dict[int, float]:
   """Queries the database for the given portfolio_id and returns a dictionary of alpha ids and their 
   respective weights in the portfolio

    Raise error if portfolio_id does not exist in database
    """

def get_portfolios(portfolio_ids: Optional[List[int]] = None) -> pd.DataFrame
    """Queries the database for a list of portfolio_ids and returns a pandas dataframe with the same
    format as the original table (columns [portfolio_id, alpha_id, weight])

    If portfolio_Ids is None, return all portfolios
    """

def update_alpha_weight(alpha_id: int, portfolio_id: int, new_weight: float) -> bool:
    """Update (or add new) alpha weight to a specified portfolio

    Return True if update was successful, False if:
    1) portfolio_id or alpha_id does not exist
    2) new_weight makes sum(portfolio_id.weights) > 1
    """

def get_alpha(alpha_id: int) -> Dict[int, float]:
    """Queries the database for the given alpha_id and returns a dictionary of portfolio ids and the respective 
    weights of the alpha_id in each respective portfolio

    Raise error if alpha_id does not exist in database
    """

def get_portfolio_weights(portfolio_id: int) -> Dict[str, float]:
   """Computes the current ticker holdings for the given portfolio

   This will be a bigger task, but wanted to note it here. This needs to first get_portfolio(portfolio_id) and then convert
   the weights of the alphas to the final weights for tickers in the portfolio's universe
   """
