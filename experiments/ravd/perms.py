"""Deterministic within-photograph nine-cycles for the mismatch controls.

A mapping row m has length 9 with zero-based crop indices: student crop j is
paired with teacher crop m[j] (Vfixed, Vepoch, D) or receives the weight of
crop m[j] (Ws). Every row is a single 9-cycle, so no crop keeps its own target.

Cycles come from SHA-256 sort keys rather than a random generator. They are
identical on every machine and library version, and they consume no RNG
state shared with student initialisation or data order. Each control uses its
own salt, so the Vfixed and Ws cycles are independent streams.
"""
from __future__ import annotations

import hashlib

import numpy as np

N_LOCAL = 9
SALT_VFIXED = "ravd-vfixed-v1"
SALT_WS = "ravd-ws-v1"
SALT_VEPOCH = "ravd-vepoch-v1"
SALT_RANK_VFIXED = "ravd-single-rank-vfixed-v1"
# Edge groups of single_comparisons.EDGE_PAIRS: six rightward edges, then six downward edges.
EDGE_GROUPS = (tuple(range(6)), tuple(range(6, 12)))


SALT_FLOWERS_HISTORICAL_D = "flowers102-relative-evidence-v1"


def sort_key(salt: str, image_id: str, detail_index: int, epoch: int | None = None) -> str:
    """Hex SHA-256 of 'salt|image_id|detail_index' or 'salt|image_id|epoch|detail_index'.

    detail_index is one-based (1..9) and all integers are unpadded decimals, the
    convention of the historical Flowers D schedule, so that salt
    SALT_FLOWERS_HISTORICAL_D with epochs 1..20 reproduces that schedule.
    """
    fields = [salt, image_id] + ([] if epoch is None else [str(epoch)]) + [str(detail_index)]
    return hashlib.sha256("|".join(fields).encode("utf-8")).hexdigest()


def nine_cycle(image_id: str, salt: str, epoch: int | None = None) -> np.ndarray:
    """Return m (int64, length 9, zero-based) forming one 9-cycle for this photograph.

    Rule: order the detail indices 1..9 by sort_key(salt, image_id, index, epoch),
    breaking a hypothetical hash tie by index; map each index in that order to the
    next one and the last back to the first; return the mapping in zero-based form
    (m[j] is the zero-based crop paired with zero-based crop j).
    """
    order = sorted(range(1, N_LOCAL + 1),
                   key=lambda index: (sort_key(salt, image_id, index, epoch), index))
    cycle = np.asarray(order, dtype=np.int64) - 1
    mapping = np.empty_like(cycle)
    mapping[cycle] = np.roll(cycle, -1)
    return mapping


def cycle_table(image_ids, salt: str, epoch: int | None = None) -> np.ndarray:
    """(N, 9) mapping table for a list of photograph IDs, in the given order."""
    return np.stack([nine_cycle(str(i), salt, epoch) for i in image_ids])


def is_single_nine_cycle(mapping: np.ndarray) -> bool:
    """True when mapping is a permutation of 0..8 consisting of exactly one cycle."""
    mapping = np.asarray(mapping)
    if sorted(mapping.tolist()) != list(range(N_LOCAL)):
        return False
    seen, crop = set(), 0
    while crop not in seen:
        seen.add(crop)
        crop = int(mapping[crop])
    return len(seen) == N_LOCAL


def edge_cycles(image_id: str, salt: str) -> np.ndarray:
    """Return m (int64, length 12, zero-based): edge e takes the label of edge m[e].

    Within each of the two six-edge groups, order the one-based edge indices by
    sort_key(salt, image_id, index), breaking a hypothetical hash tie by index, and
    map each edge to the next one in that order and the last back to the first. Each
    group is a single 6-cycle, so no edge keeps its own label and no label crosses groups.
    """
    mapping = np.empty(12, dtype=np.int64)
    for group in EDGE_GROUPS:
        order = sorted(group, key=lambda edge: (sort_key(salt, image_id, edge + 1), edge))
        mapping[order] = np.roll(order, -1)
    return mapping


def edge_cycle_table(image_ids, salt: str) -> np.ndarray:
    """(N, 12) edge mapping table for a list of photograph IDs, in the given order."""
    return np.stack([edge_cycles(str(i), salt) for i in image_ids])
