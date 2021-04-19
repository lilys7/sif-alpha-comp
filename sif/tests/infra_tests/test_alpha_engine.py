import os
from pathlib import Path

import dill as pkl

import sif.sifinfra.alpha_engine as ae

THIS_DIR = os.path.dirname(os.path.abspath(__file__))


def test_save_loaded_alpha():
    alpha = ae.load_alpha(Path(THIS_DIR + '/../../sifinfra/sample_alpha_pool/momentum_long.py'))
    pkl.dumps(alpha)

    alpha = ae.load_alphas(Path(THIS_DIR + '/../../sifinfra/sample_alpha_pool/momentum_long.py'))
    pkl.dumps(alpha)
