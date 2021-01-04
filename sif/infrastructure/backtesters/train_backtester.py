import logging
import multiprocessing as mp
from functools import partial
from typing import Any, Dict, List, Optional, Tuple, Union

import numpy as np
import pandas as pd
from tqdm import tqdm

from sif.configs.config import DataStruct, Date
from sif.infrastructure.backtesters.full_backtesters import FullSingleBacktester
from sif.tools.abstractalpha import AbstractAlpha

logging.basicConfig(
    format='%(asctime)s.%(msecs)03d (%(levelname)s): %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S',
)


class TrainBacktester:
    def __init__(
            self,
            backtester: FullSingleBacktester,
            test_size: float,
            val_size: float = 0.,
    ):
        self.backtester = backtester
        self.size = self.backtester.trading_days.shape[0]
        self.test_len = int(self.size * test_size)
        self.val_len = int(self.size * val_size)
        self.train_len = self.size - self.test_len - self.val_len