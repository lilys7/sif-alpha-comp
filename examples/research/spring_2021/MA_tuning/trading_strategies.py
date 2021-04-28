from sif.siftools.abstractalpha import AbstractAlpha
from sif.siftools import operators as op
import numpy as np


class SingleMoving(AbstractAlpha):
    def __init__(self, t1):
        self.name = 'single_moving_avg'
        self.lookback = t1
        self.factor_list = ['close']
        self.universe_size = 500

    def generate_day(self, day, data):
        '''
        Long only strategy. We skip the most recent month when looking at past returns.
        '''
        skip = 21

        # Computing the mean, standard deviation and risk adjusted returns
        returns = op.ret(data['close'][:-skip])
        mean_ret = op.mean(returns)

        # Sorting stocks according to returns
        ind = mean_ret.argsort()
        percentile = 0.1  # Picking the percentile of stocks to include in the portfolio
        limit = int(self.universe_size * percentile)
        top_ind = ind[-limit:]  # Indices for stocks with highest return

        holdings = np.zeros_like(data['close'][day])
        holdings[top_ind] = 1. / len(top_ind)  # Uniform weights for each stock

        return holdings
    
    
class DoubleMoving(AbstractAlpha):
    def __init__(self, t1, t2):
        self.name = 'double_moving_avg'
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


class TripleMoving(AbstractAlpha):
    def __init__(self, t1, t2, t3):
        self.name = 'triple_moving_avg'
        self.lookback = t1 #200
        self.factor_list = ['close']
        self.universe_size = 500
        self.holding = np.zeros(500)  # stores the previously held portfolio weights
        self.t2 = t2
        self.t3 = t3

    def generate_day(self, day, data):
        """
        t3 < t2 < lookback
        """
        #t2 = 21
        #t3 = 9
        sma = op.mean(data['close'], axis=0)  # Longest moving average
        sma_t2 = op.mean(data['close'][day - self.t2 + 1:], axis=0)  # Middle moving average
        sma_t3 = op.mean(data['close'][day - self.t3 + 1:], axis=0)  # Shortest moving average

        liquidate = (sma_t3 < sma_t2)  # indices to liquidate position
        self.holding[liquidate] = 0

        long1 = (sma_t2 > sma)
        long2 = (sma_t3 > sma_t2)
        long = np.logical_and(long1, long2)  # indices to go long
        self.holding[long] = 1

        return self.holding / sum(self.holding)