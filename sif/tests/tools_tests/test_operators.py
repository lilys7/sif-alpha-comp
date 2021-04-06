import numpy as np

from sif.siftools import operators as op


def test_long_weight():
    rand_vals = np.random.random(size=(1, 50))
    rand_vals2 = np.random.randint(100, size=(1, 50))

    # total sum should be 1
    assert np.isclose(np.sum(op.weight_long(rand_vals)), 1)
    assert np.isclose(np.sum(op.weight_long(rand_vals2)), 1)


def test_short_weight():
    rand_vals = np.random.random(size=(1, 50))
    rand_vals2 = np.random.randint(100, size=(1, 50))

    # total sum should be -1
    assert np.isclose(np.sum(op.weight_short(rand_vals)), -1)
    assert np.isclose(np.sum(op.weight_short(rand_vals2)), -1)


def test_weight_neutral():
    rand_vals = np.random.random(size=(1, 50))
    rand_vals2 = np.random.randint(100, size=(1, 50))

    weighted = op.weight_neutral(rand_vals)
    weighted_ints = op.weight_neutral(rand_vals2)

    # total sum should be 0
    assert np.isclose(np.sum(weighted), 0)
    assert np.isclose(np.sum(weighted_ints), 0)

    # tests weighted(weighted > 0) == .5 and weighted(weighted < 0) = -0.5
    assert np.isclose(np.sum(weighted[weighted > 0]), 0.5)
    assert np.isclose(np.sum(weighted[weighted < 0]), -0.5)
    assert np.isclose(np.sum(weighted_ints[weighted_ints > 0]), 0.5)
    assert np.isclose(np.sum(weighted_ints[weighted_ints < 0]), -0.5)
