import numpy as np

from sif.siftools import abstractalpha
from sif.siftools import operators as op


class Alpha(abstractalpha.AbstractAlpha):
    def __init__(self):
        super(Alpha, self).__init__()
        self.name = 'param_optimization'
        self.lookback = 252
        self.factor_list = ['revenueusd', 'assets', 'close', 'industry']
        self.universe_size = 500

    def generate_day(self, day, data):
        factor = np.full_like(data['revenueusd'][day], 1./self.universe_size)
        return factor


class ParamSearchDemo(abstractalpha.AbstractAlpha):
    def __init__(self, pos):
        super(ParamSearchDemo, self).__init__()
        self.name = 'param_optimization'
        self.lookback = 252
        self.factor_list = ['revenueusd', 'assets', 'close', 'industry']
        self.universe_size = 500
        self.pos = pos

    def generate_day(self, day, data):
        return np.full(self.universe_size, (1. * self.pos) / self.universe_size)


class Rolling_Double_Avg(abstractalpha.AbstractAlpha):
    def __init__(self, t1=200, t2=15):
        super(Rolling_Double_Avg, self).__init__()
        self.name = 'double_avg'
        self.lookback = t1
        self.factor_list = ['close']
        self.universe_size = 500
        self.t2 = t2

    def generate_day(self, day, data):
        t2 = self.t2  # time length for the shorter MA
        sma = op.mean(data['close'], axis=0)  # Longer moving average
        sma_t2 = op.mean(data['close'][day - t2 + 1:], axis=0)  # Shorter moving average

        long = (sma_t2 > sma).sum()
        holdings = (sma_t2 > sma).astype(int)

        return holdings / long
