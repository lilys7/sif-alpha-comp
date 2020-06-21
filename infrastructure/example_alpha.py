from siftools import operators as op, abstractalpha

settings = {'name': 'test_alpha',
            'lookback': 250,
            'factors': ['revenueusd', 'assets', 'close', 'industry'],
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

        :param data: dictionary keyed by factor names and values of numpy (max_lookback x universe_size)
                     arrays with data with max_lookback days of the factor
        :return: A universe_size x 1 vector of holdings
        """
        mov_avg_20d = op.zscore(op.ts_mean(data['close'], 20) - data['close'][day])
        rev_growth = (data['revenueusd'][day] / data['revenueusd'][day - self.lookback]) - 1
        rev_factor = op.group_zscore(rev_growth, data['industry'])
        assets_factor = op.zscore(data['assets'][day])
        factor = op.zscore(rev_factor + assets_factor + mov_avg_20d)
        return op.weight(factor)