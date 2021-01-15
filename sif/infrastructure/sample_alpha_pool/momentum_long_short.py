from sif.siftools.abstractalpha import AbstractAlpha


class Alpha(AbstractAlpha):
    def __init__(self):
        self.name = 'momentum_long_short'
        self.lookback = 273
        self.factor_list = ['close']
        self.universe_size = 500

    def generate_day(self, day, data):
        '''
        Long/Short strategy
        '''
        import numpy as np

        import sif.siftools.operators as op

        skip = 21

        returns = op.ret(data['close'][:-skip])
        mean_ret = op.mean(returns)
        std_ret = op.std(returns)
        riskadj_ret = mean_ret / std_ret

        ind = mean_ret.argsort()
        percentile = 0.1
        limit = int(self.universe_size * percentile)
        bottom_ind = ind[:limit]
        top_ind = ind[-limit:]

        holdings = np.full_like(data['close'][day], 0)
        holdings[top_ind] = 1
        holdings[bottom_ind] = -1

        # op.weight calculates the weights so that the sum is 0 and sum of absolute values is 1
        return op.weight(holdings)