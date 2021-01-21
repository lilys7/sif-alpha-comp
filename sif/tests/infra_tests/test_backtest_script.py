import os
from shutil import rmtree

import pytest

<<<<<<< HEAD
sample_alpha_folder = 'sif/infrastructure/sample_alpha_pool'
alpha1 = f'{sample_alpha_folder}/buzywhqvvj.py'
alpha2 = f'{sample_alpha_folder}/coldhffvep.py'
local_data = 'localdata.npy'
script_command = 'python -m sif.infrastructure.backtest'
=======
sample_alpha_folder = 'sif/sifinfra/sample_alpha_pool'
alpha1 = f'{sample_alpha_folder}/buzywhqvvj.py'
alpha2 = f'{sample_alpha_folder}/coldhffvep.py'
local_data = 'localdata.npy'
script_command = 'python -m sif.sifinfra.backtest'
>>>>>>> ryan/hyperopt
temp_dir = '_temp'


@pytest.fixture(autouse=True)
def setup_cleanup():
    """Run before/after each test"""
    if not os.path.exists(temp_dir):
        os.mkdir(temp_dir)
    yield
    rmtree(temp_dir)


def test_accessible():
    """Test whether the script is accessible"""
    status = os.system(f'{script_command} -h')
    assert status == 0


# TODO: Need to add localdata!
# def test_fails_no_alpha():
#     """Ensure script does not run without a provided alpha"""
#     status = os.system(f'{script_command}')
#     assert status == 1


# def test_saves_data():
#     """Make sure csv's are created with the appropriate data"""
#     status = os.system(f'{script_command} -a {alpha1} -a {alpha2} -o {temp_dir}/holdings '
#                        f'-r {temp_dir}/returns.csv -l {local_data}')
#     assert status == 0
#     assert os.path.exists(f'{temp_dir}/holdings-test_alpha_1.csv')
#     assert os.path.exists(f'{temp_dir}/holdings-test_alpha_2.csv')
#     assert os.path.exists(f'{temp_dir}/returns.csv')


# def test_custom_dates():
#     """Make sure custom backtesting dates are applied"""
#     status = os.system(f'{script_command} -a {alpha1} -s 01/01/2020 -e 01/30/2020 -l {local_data} --no-save')
#     assert status == 0


# def test_rebalance_dates():
#     """Make sure custom rebalance dates are accepted"""
#     status = os.system(f'{script_command} -a {alpha1} -d (1,1),(7,1),(8,1) -l {local_data} --no-save')
#     assert status == 0


# def test_load_folder():
#     """Make sure an entire folder can be loaded"""
#     status = os.system(f'{script_command} -A {sample_alpha_folder} -l {local_data} '
#                        f'-s 01/01/2020 -e 01/15/2020 --no-save')
#     assert status == 0


# def test_no_save():
#     """Tests stopping all saving"""
#     status = os.system(f'{script_command} -a {alpha1} -l {local_data} -s 01/01/2020 -e 01/15/2020 --no-save')
#     assert status == 0
#     assert len(os.listdir(temp_dir)) == 0


# def test_no_save_override():
#     """Test overriding --no-save flag"""
#     status = os.system(f'{script_command} -a {alpha1} -l {local_data} -s 01/01/2020 -e 01/15/2020 '
#                        f'--no-save -r {temp_dir}/returns.csv')
#     assert status == 0
#     assert os.path.exists(f'{temp_dir}/returns.csv')
