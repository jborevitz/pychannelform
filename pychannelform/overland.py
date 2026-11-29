"""Overland flow on a surface that is allowed to hold water.

A flow-accumulation grid answers "where does water go" on a surface with the
depressions taken out. That is the wrong surface for earthworks, whose whole
purpose is to put depressions in. These routines keep them:

``priority_flood``   fills every depression and returns, in one pass, the filled
                     surface, a D8 receiver for every cell (valid across flats
                     and through depressions) and the order cells were reached.
``fill_spill``       cascades a storm down that receiver tree. A depression holds
                     water up to its own capacity and passes the rest downstream,
                     so a bank that overtops behaves like a bank that overtops.
``pond_levels``      turns the volume held in each depression into a water depth
                     map, by raising a level over the depression's own hypsometry.

The cascade is static: every cell's rain arrives at once and the storm is a
volume, not a hydrograph. It answers where water collects and what spills, not
when. For timing you need a routed model with travel times.

One trap worth stating, because it cost a day: a barrier one cell wide and
running diagonally LEAKS under 8-connected routing, because flow slips through
the diagonal gaps. Dilate a stamped line with a 3x3 structuring element before
flooding, or represent the barrier as an edge between cells rather than a cell.
"""
import numpy as np
from numba import njit


@njit(cache=True)
def priority_flood(dem):
    """Barnes et al. (2014) priority flood, carrying flow directions out with it.

    Cells are popped in order of the water level needed to reach them from the
    domain edge, so the level at which a cell is popped *is* its filled
    elevation, and the cell that reached it is its receiver. One heap, one pass.

    Returns ``(filled, receiver, order)`` as flat arrays of ``dem.size``:
    filled elevation, receiver cell index (-1 on the border) and pop order.
    """
    ny, nx = dem.shape
    n = ny * nx
    hk = np.empty(n + 1, np.float64)
    hi = np.empty(n + 1, np.int64)
    hs = 0
    visited = np.zeros(n, np.bool_)
    receiver = np.full(n, -1, np.int64)
    filled = np.empty(n, np.float64)
    order = np.empty(n, np.int64)

    for y in range(ny):
        for x in range(nx):
            if y == 0 or x == 0 or y == ny - 1 or x == nx - 1:
                c = y * nx + x
                visited[c] = True
                hs += 1
                k = hs
                hk[k] = dem[y, x]
                hi[k] = c
                while k > 1 and hk[k >> 1] > hk[k]:
                    hk[k], hk[k >> 1] = hk[k >> 1], hk[k]
                    hi[k], hi[k >> 1] = hi[k >> 1], hi[k]
                    k >>= 1

    npop = 0
    while hs > 0:
        ck = hk[1]
        cc = hi[1]
        hk[1] = hk[hs]
        hi[1] = hi[hs]
        hs -= 1
        k = 1
        while True:
            l = 2 * k
            r = l + 1
            m = k
            if l <= hs and hk[l] < hk[m]:
                m = l
            if r <= hs and hk[r] < hk[m]:
                m = r
            if m == k:
                break
            hk[k], hk[m] = hk[m], hk[k]
            hi[k], hi[m] = hi[m], hi[k]
            k = m
        filled[cc] = ck
        order[npop] = cc
        npop += 1
        cy = cc // nx
        cx = cc - cy * nx
        for dy in range(-1, 2):
            for dx in range(-1, 2):
                if dy == 0 and dx == 0:
                    continue
                y2 = cy + dy
                x2 = cx + dx
                if y2 < 0 or x2 < 0 or y2 >= ny or x2 >= nx:
                    continue
                nc = y2 * nx + x2
                if visited[nc]:
                    continue
                visited[nc] = True
                receiver[nc] = cc
                z = dem[y2, x2]
                if z < ck:
                    z = ck
                hs += 1
                k = hs
                hk[k] = z
                hi[k] = nc
                while k > 1 and hk[k >> 1] > hk[k]:
                    hk[k], hk[k >> 1] = hk[k >> 1], hk[k]
                    hi[k], hi[k >> 1] = hi[k >> 1], hi[k]
                    k >>= 1
    return filled, receiver, order


@njit(cache=True)
def fill_spill(order, receiver, label, capacity, supply):
    """Send ``supply`` (m3 per cell) down the receiver tree, filling as it goes.

    ``label`` is 0 off-depression and 1..npool inside one; ``capacity`` is m3 per
    pool. Cells are processed against the pop order reversed, which puts every
    cell before its receiver. Water entering a pool is held until the pool is
    full and then continues downstream from the same cell, which is what an
    overtopping bank does.

    Returns ``(held, through, outflow)``: m3 held per pool, m3 that passed
    through each cell, and m3 that left the domain edge.
    """
    n = order.size
    water = supply.copy()
    held = np.zeros(capacity.size, np.float64)
    through = np.zeros(n, np.float64)
    outflow = 0.0
    for k in range(n - 1, -1, -1):
        c = order[k]
        wv = water[c]
        if wv > 0.0:
            p = label[c]
            if p > 0:
                room = capacity[p] - held[p]
                if room > 0.0:
                    take = wv if wv < room else room
                    held[p] += take
                    wv -= take
        through[c] = wv
        r = receiver[c]
        if r >= 0:
            water[r] += wv
        else:
            outflow += wv
        water[c] = 0.0
    return held, through, outflow


def pond_levels(dem, filled, label, held, cell_area):
    """Water depth map from the volume held in each depression.

    Raises a level over each depression's own hypsometry until it accounts for
    the volume held, so a part-full depression ponds at its low end instead of
    wetting the whole footprint.
    """
    depth = np.zeros(dem.shape, np.float64)
    flat_lab = label.ravel()
    flat_dem = dem.ravel()
    inside = np.nonzero(flat_lab > 0)[0]
    if inside.size == 0:
        return depth
    lab_in = flat_lab[inside]
    srt = np.lexsort((flat_dem[inside], lab_in))
    inside = inside[srt]
    lab_in = lab_in[srt]
    pools = np.arange(1, held.size)
    starts = np.searchsorted(lab_in, pools, side="left")
    ends = np.searchsorted(lab_in, pools, side="right")
    out = depth.ravel()
    for p in pools:
        start, end = starts[p - 1], ends[p - 1]
        if held[p] > 0 and end > start:
            cells = inside[start:end]
            z = flat_dem[cells]
            k = np.arange(1, z.size + 1)
            # volume needed to raise the level to each successive cell
            need = np.concatenate([[0.0], np.cumsum(np.diff(z) * k[:-1])]) * cell_area
            j = np.searchsorted(need, held[p], side="right") - 1
            lvl = z[j] + (held[p] / cell_area - need[j]) / (j + 1)
            lvl = min(lvl, filled.reshape(dem.shape).ravel()[cells[0]])
            out[cells[: j + 1]] = np.maximum(lvl - z[: j + 1], 0.0)
    return depth
