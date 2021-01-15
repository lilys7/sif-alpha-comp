from sif.siftools.abstractalpha import AbstractAlpha


class Alpha(AbstractAlpha):
    def __init__(self):
        self.name = 'momentum_long'
        self.lookback = 273
        self.factor_list = ['close']
        self.universe_size = 500

    def generate_day(self, day, data):
        '''
        Long only strategy. We skip the most recent month when looking at past returns.
        '''
        import numpy as np

        import sif.siftools.operators as op
        skip = 21

        # Computing the mean, standard deviation and risk adjusted returns
        returns = op.ret(data['close'][:-skip])
        mean_ret = op.mean(returns)
        std_ret = op.std(returns)
        riskadj_ret = mean_ret / std_ret

        # Sorting stocks according to returns
        ind = mean_ret.argsort()
        percentile = 0.1  # Picking the percentile of stocks to include in the portfolio
        limit = int(self.universe_size * percentile)
        bottom_ind = ind[:limit]  # Indices for stocks with lowest return
        top_ind = ind[-limit:]  # Indices for stocks with highest return

        holdings = np.full_like(data['close'][day], 0)
        holdings[top_ind] = 1 / len(top_ind)  # Uniform weights for each stock

        return holdings
