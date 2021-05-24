import numpy as np
import numpy as np
from sif.siftools.abstractalpha import AbstractAlpha
from sif.siftools import operators as op

def equal_long(factor):
    long_mask = factor != 0
    weights = np.zeros_like(factor)
    weights[long_mask] = 1. / long_mask.sum()
    return weights

class RelativeMomentum(AbstractAlpha):
    def __init__(self, t, locklen, zscore):
        self.name = 'RelativeMomentum'
        self.lookback = t
        self.universe_size = 500
        self.factor_list = ['close', 'sector']
        self.holdings_lock = None
        self.locklen = locklen
        self.zscore = zscore

    def generate_day(self, day, data):
        t = self.lookback
        locklen = self.locklen
        
        if self.lock_holdings(locklen):
            close = data['close']
            momentum = op.rank(op.group_zscore(close[day] / close[day - t] - 1, data['sector']))
            gain = op.group_zscore(close[day] / close[day - t] - 1 , data['sector'])
            factor = op.group_zscore(momentum, data['sector'])
            zscore = self.zscore
            factor[gain <= zscore] = 0
            self.weights = equal_long(factor)
            return self.weights
    
        else:
            return self.weights
        
class DualMomentum(AbstractAlpha):
    def __init__(self, t, locklen, zscore, buffer, stoploss):
        self.name = 'DualMomentum'
        self.lookback = t
        self.universe_size = 500
        self.factor_list = ['close', 'sector']
        self.holdings_lock = None
        self.locklen = locklen
        self.zscore = zscore
        self.buffer = buffer
        self.stoploss = stoploss

    def generate_day(self, day, data):
        t = self.lookback
        locklen = self.locklen
        
        if self.lock_holdings(locklen):
            close = data['close']
            momentum = op.rank(op.group_zscore(close[day] / close[day - t] - 1, data['sector']))
            gain = op.group_zscore(close[day] / close[day - t] - 1 , data['sector'])
            abs_gain = close[day] / close[day - t] - 1
            recency_check = close[day] / close[day - locklen] - 1
            
            factor = op.group_zscore(momentum, data['sector'])
            zscore = self.zscore
            factor[gain <= zscore] = 0
            buffer = self.buffer
            factor[abs_gain <= buffer] = 0
            stoploss = self.stoploss
            factor[recency_check <= stoploss] = 0
            self.weights = equal_long(factor)
            return self.weights
        
        else:
            return self.weights
        
class TripleMomentum(AbstractAlpha):
    def __init__(self, t, locklen, zscore, buffer, stoploss, macrolen, macroratio):
        self.name = 'TripleMomentum'
        self.lookback = t
        self.universe_size = 500
        self.factor_list = ['close', 'sector', 'sp_data']
        self.holdings_lock = None
        self.locklen = locklen
        self.zscore = zscore
        self.buffer = buffer
        self.stoploss = stoploss
        self.macrolen = macrolen
        self.macroratio = macroratio

    def generate_day(self, day, data):
        t = self.lookback
        locklen = self.lookback
        macrolen = self.macrolen
        macroratio = self.macroratio
        
        close = data['close']
        sp_index = data['sp_data']
        momentum = op.rank(op.group_zscore(close[day] / close[day - self.lookback] - 1, data['sector']))
        
        if self.lock_holdings(locklen):
            if sp_index[day] / sp_index[day - macrolen] <= 1-macroratio:
                momentum[:] = 0
                factor = op.group_zscore(momentum, data['sector'])
                
            else:
                gain = op.group_zscore(close[day] / close[day - t] - 1 , data['sector'])
                abs_gain = close[day] / close[day - t] - 1
                recency_check = close[day] / close[day - locklen] - 1
                
                factor = op.group_zscore(momentum, data['sector'])
                zscore = self.zscore
                factor[gain <= zscore] = 0
                buffer = self.buffer
                factor[abs_gain <= buffer] = 0
                stoploss = self.stoploss
                factor[recency_check <= stoploss] = 0
                
            self.weights = equal_long(factor)
            return self.weights
        
        else:
            return self.weights