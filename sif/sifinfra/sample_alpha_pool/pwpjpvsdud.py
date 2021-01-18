from sif.siftools import abstractalpha
from sif.siftools import operators as op

settings = {'name': 'test_alpha_10',
            'lookback': 250,
            'factors': ['revenueusd', 'assets', 'industry'],
            'universe_size': 1000}


class Alpha(abstractalpha.AbstractAlpha):
    def __init__(self):
        """

        :param max_lookback: (int) maximum number of previous days data needed for the alpha
        :param factor_names: (list) of factor names used in alpha computation
        :param universe_size: (int) number of tickers in the universe
        """
        self.name = settings['name']
        self.lookback = settings['lookback']
        self.factor_list = settings['factors']
        self.universe_size = settings['universe_size']

    def generate_day(self, day, data):
        """
        This is the function you need to write for your alpha

        :param data: dictionary keyed by factor names and values of numpy dimension (max_lookback x universe_size)
                     arrays with data with max_lookback days of the factor
        :param day: (int) integer index of the day in the backtest
        :return: A universe_size x 1 vector of holdings
        """
        rev_growth = (data['revenueusd'][0] / data['revenueusd'][day]) - 1
        return op.weight(op.group_zscore(rev_growth, data['industry']) + op.zscore(data['assets'][0]))
