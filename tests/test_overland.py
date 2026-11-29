"""Hand-checkable cases for the fill-spill router."""
import numpy as np
from scipy import ndimage

from pychannelform.overland import priority_flood, fill_spill, pond_levels

CELL = 1.0


def _pools(dem):
    filled, receiver, order = priority_flood(dem)
    depth = filled.reshape(dem.shape) - dem
    label, npool = ndimage.label(depth > 1e-9)
    cap = ndimage.sum_labels(depth, label, index=np.arange(npool + 1)) * CELL ** 2
    return filled, receiver, order, label.ravel(), cap


def test_a_plane_holds_nothing():
    dem = np.add.outer(np.arange(20, dtype=float), np.zeros(20)) * 0.5
    filled, receiver, order, label, cap = _pools(dem)
    supply = np.full(dem.size, 2.0)
    held, through, out = fill_spill(order, receiver, label, cap, supply)
    assert cap.sum() == 0.0
    assert abs(out - supply.sum()) < 1e-9


def test_a_bowl_holds_its_capacity_then_spills():
    dem = np.add.outer(np.arange(21, dtype=float), np.zeros(21)) * 0.5
    dem[10, 10] -= 2.0
    filled, receiver, order, label, cap = _pools(dem)
    # the floor is 2 m below its own cell, but it spills at the lowest
    # neighbour, which on a 0.5 m/cell plane is 1.5 m above that floor
    assert abs(cap.sum() - 1.5) < 1e-9

    supply = np.zeros(dem.size)
    supply[10 * 21 + 10] = 1.0                           # under capacity
    held, through, out = fill_spill(order, receiver, label, cap, supply)
    assert abs(held.sum() - 1.0) < 1e-9 and out < 1e-9

    supply[10 * 21 + 10] = 5.0                           # over capacity
    held, through, out = fill_spill(order, receiver, label, cap, supply)
    assert abs(held.sum() - 1.5) < 1e-9
    assert abs(out - 3.5) < 1e-9


def test_the_upper_pit_spills_into_the_lower_one():
    dem = np.add.outer(np.arange(21, dtype=float), np.zeros(21)) * 1.0
    dem[14, 10] -= 3.0                                   # upper pit
    dem[6, 10] -= 10.0                                   # lower pit
    filled, receiver, order, label, cap = _pools(dem)
    upper = label[14 * 21 + 10]
    lower = label[6 * 21 + 10]
    assert upper != lower and cap[upper] < cap[lower]

    supply = np.zeros(dem.size)
    supply[14 * 21 + 10] = 8.0
    held, through, out = fill_spill(order, receiver, label, cap, supply)
    assert abs(held[upper] - cap[upper]) < 1e-9
    assert abs(held[lower] - (8.0 - cap[upper])) < 1e-9
    assert out < 1e-9


def test_everything_is_accounted_for():
    rng = np.random.default_rng(0)
    dem = np.add.outer(np.arange(40, dtype=float), np.zeros(40)) * 0.3
    dem += rng.normal(0, 0.4, dem.shape)
    filled, receiver, order, label, cap = _pools(dem)
    supply = rng.random(dem.size) * 0.05
    held, through, out = fill_spill(order, receiver, label, cap, supply)
    assert abs(held.sum() + out - supply.sum()) < 1e-6
    assert (held <= cap + 1e-9).all()


def test_a_part_full_pond_sits_at_its_low_end():
    dem = np.add.outer(np.arange(21, dtype=float), np.zeros(21)) * 1.0
    dem[10, 9:12] -= np.array([2.0, 3.0, 2.0])           # a three-cell basin
    filled, receiver, order, label, cap = _pools(dem)
    p = label[10 * 21 + 10]
    held = np.zeros(cap.size)
    held[p] = 0.5                                        # well under capacity
    depth = pond_levels(dem, filled, label.reshape(dem.shape), held, CELL ** 2)
    assert abs(depth.sum() * CELL ** 2 - 0.5) < 1e-9
    assert depth[10, 10] > 0 and depth[10, 9] == 0       # deepest cell only


def test_each_pool_gets_its_own_water_not_its_neighbours():
    """The segmenting in pond_levels is index-fragile; this pins it."""
    dem = np.add.outer(np.arange(21, dtype=float), np.zeros(21)) * 1.0
    dem[5, 10] -= 4.0                                    # pool A
    dem[15, 10] -= 4.0                                   # pool B
    filled, receiver, order, label, cap = _pools(dem)
    lab2 = label.reshape(dem.shape)
    a, b = lab2[5, 10], lab2[15, 10]
    assert a != b and a > 0 and b > 0
    held = np.zeros(cap.size)
    held[a] = 0.4
    depth = pond_levels(dem, filled, lab2, held, CELL ** 2)
    assert depth[5, 10] > 0          # the pool that was given water
    assert depth[15, 10] == 0        # and only that one
    assert abs(depth.sum() - 0.4) < 1e-9
