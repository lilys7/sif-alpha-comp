from sif.siftools.abstractalpha import AbstractAlpha


class Alpha(AbstractAlpha):
    def __init__(self):
        self.name = 'benchmark'
        self.lookback = 252
        self.factor_list = ['close']
        self.universe_size = 500

    def generate_day(self, day, data):
        import numpy as np
        """
        Portfolio holding equally weighted stocks
        """
        factor = np.full_like(data['close'][day], 1)

        return factor / sum(factor)
