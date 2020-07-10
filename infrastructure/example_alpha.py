from siftools import operators as op, abstractalpha
import numpy as np

settings = {'name': 'test_alpha',
            'lookback': 250,
            'factors': ['revenueusd', 'assets', 'close', 'industry'],
            'universe_size': 1000}


class Alpha(abstractalpha.AbstractAlpha):
    def __init__(self, pos):
        super(Alpha, self).__init__()
        self.name = 'param_optimization'
        self.lookback = 252
        self.factor_list = ['revenueusd', 'assets', 'close', 'industry']
        self.universe_size = 500
        self.pos = pos

    def generate_day(self, day, data):
        factor = np.full_like(data['revenueusd'][day], self.pos)
        factor /= data['revenueusd'][day].shape[0]
        return factor