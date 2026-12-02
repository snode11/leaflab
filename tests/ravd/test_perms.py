import hashlib

import numpy as np

from experiments.ravd import perms


def test_sort_key_format_is_pinned():
    assert perms.sort_key("s", "img_7", 3) == hashlib.sha256(b"s|img_7|3").hexdigest()
    assert perms.sort_key("s", "img_7", 3, epoch=12) == hashlib.sha256(b"s|img_7|12|3").hexdigest()


def test_every_row_is_one_nine_cycle_without_fixed_points():
    table = perms.cycle_table([f"image_{i:05d}" for i in range(500)], perms.SALT_VFIXED)
    assert table.shape == (500, 9) and table.dtype == np.int64
    for row in table:
        assert perms.is_single_nine_cycle(row)
        assert np.all(row != np.arange(9))


def test_cycle_follows_the_hash_order():
    image_id, salt = "image_00042", perms.SALT_VFIXED
    order = sorted(range(1, 10), key=lambda d: (perms.sort_key(salt, image_id, d), d))
    mapping = perms.nine_cycle(image_id, salt)
    for k, detail in enumerate(order):
        assert mapping[detail - 1] == order[(k + 1) % 9] - 1


def test_cycles_are_deterministic_and_salt_or_epoch_dependent():
    ids = [f"image_{i:05d}" for i in range(50)]
    a = perms.cycle_table(ids, perms.SALT_VFIXED)
    np.testing.assert_array_equal(a, perms.cycle_table(ids, perms.SALT_VFIXED))
    assert not np.array_equal(a, perms.cycle_table(ids, perms.SALT_WS))
    assert not np.array_equal(perms.cycle_table(ids, perms.SALT_VEPOCH, epoch=1),
                              perms.cycle_table(ids, perms.SALT_VEPOCH, epoch=2))


def test_is_single_nine_cycle_rejects_split_cycles():
    two_cycles = np.array([1, 2, 0, 4, 5, 6, 7, 8, 3])
    assert not perms.is_single_nine_cycle(two_cycles)
    assert not perms.is_single_nine_cycle(np.arange(9))
