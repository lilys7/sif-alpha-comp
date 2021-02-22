from sif.sifinfra.alpha_engine import load_alphas
from pathlib import Path

print(load_alphas(Path('sif/sifinfra/sample_alpha_pool/test_alpha.py')))
