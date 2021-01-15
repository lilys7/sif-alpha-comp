from sif.siftools.abstractalpha import AbstractAlpha


class Alpha(AbstractAlpha):
    def __init__(self):
        import numpy as np
        self.name = 'triple_moving_avg'
        self.lookback = 200
        self.factor_list = ['close']
        self.universe_size = 500
        self.holding = np.zeros(500)  # stores the previously held portfolio weights

    def generate_day(self, day, data):
        """
        t3 < t2 < lookback
        """
        import numpy as np

        import sif.siftools.operators as op

        t2 = 21
        t3 = 9
        sma = op.mean(data['close'], axis=0)  # Longest moving average
        sma_t2 = op.mean(data['close'][day - t2 + 1:], axis=0)  # Middle moving average
        sma_t3 = op.mean(data['close'][day - t3 + 1:], axis=0)  # Shortest moving average

        liquidate = (sma_t3 < sma_t2)  # indices to liquidate position
        self.holding[liquidate] = 0

        long1 = (sma_t2 > sma)
        long2 = (sma_t3 > sma_t2)
        long = np.logical_and(long1, long2)  # indices to go long
        self.holding[long] = 1

        return self.holding / sum(self.holding)
