class AbstractAlpha:
    def __init__(self):
        """
        :param max_lookback: (int) maximum number of previous days data needed for the alpha
        :param factor_list: (list) of factor names used in alpha computation
        :param universe_size: (int) number of tickers in the universe
        """
        pass

    def generate_day(self, day, data):
        """
        This is the function you need to write for your alpha

        :param data: dictionary keyed by factor names and values of numpy dimension (max_lookback x universe_size)
                     arrays with data with max_lookback days of the factor
        :param day: (int) integer index of the day in the backtest
        :return: A universe_size x 1 vector of holdings
        """
        raise NotImplementedError
