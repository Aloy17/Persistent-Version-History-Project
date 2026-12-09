"""Cross-verification tests comparing FullCopyStore and PersistentBSTStore."""

import random

import pytest

from src.full_copy import FullCopyStore
from src.persistent_bst import Node, PersistentBSTStore


def _inorder_keys(node):
    """Return BST keys in in-order traversal sequence using an explicit stack.
    """
    keys = []
    stack = []
    current = node
    while current is not None or stack:
        while current is not None:
            stack.append(current)
            current = current.left
        current = stack.pop()
        keys.append(current.key)
        current = current.right
    return keys


def test_basic_cross_verification():
    full_store = FullCopyStore()
    bst_store = PersistentBSTStore()

    # 1. Create an empty version.
    assert full_store.create_version() == bst_store.create_version() == 0
    assert full_store.retrieve(0) == bst_store.retrieve(0) == {}

    # 2. Create a version with an initial configuration.
    initial = {"host": "localhost", "port": 8080, "debug": False}
    v1_full = full_store.create_version(initial)
    v1_bst = bst_store.create_version(initial)
    assert v1_full == v1_bst == 1
    assert full_store.retrieve(1) == bst_store.retrieve(1) == initial

    # 3. Update an existing key.
    v2_full = full_store.update(1, "port", 9090)
    v2_bst = bst_store.update(1, "port", 9090)
    assert v2_full == v2_bst == 2
    assert full_store.retrieve(2) == bst_store.retrieve(2)

    # 4. Insert a new key.
    v3_full = full_store.update(2, "timeout", 30)
    v3_bst = bst_store.update(2, "timeout", 30)
    assert v3_full == v3_bst == 3
    assert full_store.retrieve(3) == bst_store.retrieve(3)

    # 5. Branch without modification.
    v4_full = full_store.branch(1)
    v4_bst = bst_store.branch(1)
    assert v4_full == v4_bst == 4
    assert full_store.retrieve(4) == bst_store.retrieve(4)

    # 6. Branch with modification.
    v5_full = full_store.branch(1, "debug", True)
    v5_bst = bst_store.branch(1, "debug", True)
    assert v5_full == v5_bst == 5
    assert full_store.retrieve(5) == bst_store.retrieve(5)

    # 7 & 8. Read existing keys and retrieve all versions.
    for vid in range(6):
        expected = full_store.retrieve(vid)
        assert bst_store.retrieve(vid) == expected
        for key, value in expected.items():
            assert bst_store.read(vid, key) == value


def test_historical_version_verification_25_versions():
    full_store = FullCopyStore()
    bst_store = PersistentBSTStore()
    snapshots = []

    v0_f = full_store.create_version({"env": "dev", "port": 8000, "tls": False})
    v0_b = bst_store.create_version({"env": "dev", "port": 8000, "tls": False})
    assert v0_f == v0_b == 0
    snapshots.append(full_store.retrieve(0))
    assert bst_store.retrieve(0) == snapshots[0]

    operations = [
        ("update", 0, "port", 8001),
        ("update", 1, "workers", 2),
        ("update", 2, "env", "staging"),
        ("branch", 0, None, None),
        ("branch", 0, "tls", True),
        ("update", 4, "port", 8080),
        ("update", 5, "workers", 8),
        ("branch", 3, "region", "us-east"),
        ("update", 8, "env", "prod"),
        ("update", 9, "tls", True),
        ("branch", 2, "debug", False),
        ("update", 11, "debug", True),
        ("branch", 6, "timeout", 60),
        ("update", 13, "timeout", 120),
        ("branch", 1, None, None),
        ("update", 15, "retries", 3),
        ("update", 16, "retries", 5),
        ("branch", 9, "cache", True),
        ("update", 18, "cache", False),
        ("branch", 12, "log_level", "WARN"),
        ("update", 20, "log_level", "ERROR"),
        ("branch", 14, "max_conn", 100),
        ("update", 22, "max_conn", 250),
        ("branch", 0, "env", "qa"),
    ]

    for op, base_id, key, value in operations:
        if op == "update":
            new_f = full_store.update(base_id, key, value)
            new_b = bst_store.update(base_id, key, value)
        else:
            new_f = full_store.branch(base_id, key, value)
            new_b = bst_store.branch(base_id, key, value)

        assert new_f == new_b
        expected = full_store.retrieve(new_f)
        assert bst_store.retrieve(new_b) == expected
        snapshots.append(expected)

        # Verify all earlier versions still match their original snapshots.
        for old_id, old_snapshot in enumerate(snapshots):
            assert full_store.retrieve(old_id) == old_snapshot
            assert bst_store.retrieve(old_id) == old_snapshot


def test_deterministic_randomized_verification():
    rng = random.Random(42)
    full_store = FullCopyStore()
    bst_store = PersistentBSTStore()

    keys_pool = [f"k{i:02d}" for i in range(25)]
    values_pool = [0, 1, 42, -5, True, False, "alpha", "beta", "prod"]

    initial = {"k00": "init", "k05": 10, "k10": True}
    v0_f = full_store.create_version(initial)
    v0_b = bst_store.create_version(initial)
    version_map = {v0_f: v0_b}

    for _ in range(150):
        action = rng.choice(["update", "branch", "read", "retrieve"])
        source_f = rng.choice(list(version_map.keys()))
        source_b = version_map[source_f]

        if action == "update":
            key = rng.choice(keys_pool)
            value = rng.choice(values_pool)
            new_f = full_store.update(source_f, key, value)
            new_b = bst_store.update(source_b, key, value)
            assert new_f == new_b
            version_map[new_f] = new_b

            for vf, vb in version_map.items():
                assert bst_store.retrieve(vb) == full_store.retrieve(vf)

        elif action == "branch":
            if rng.random() < 0.5:
                key = rng.choice(keys_pool)
                value = rng.choice(values_pool)
                new_f = full_store.branch(source_f, key, value)
                new_b = bst_store.branch(source_b, key, value)
            else:
                new_f = full_store.branch(source_f)
                new_b = bst_store.branch(source_b)

            assert new_f == new_b
            version_map[new_f] = new_b

            for vf, vb in version_map.items():
                assert bst_store.retrieve(vb) == full_store.retrieve(vf)

        elif action == "read":
            key = rng.choice(keys_pool)
            try:
                expected_val = full_store.read(source_f, key)
            except KeyError:
                with pytest.raises(KeyError):
                    bst_store.read(source_b, key)
            else:
                assert bst_store.read(source_b, key) == expected_val

        else:
            assert bst_store.retrieve(source_b) == full_store.retrieve(source_f)


def test_edge_case_empty_initial_configurations():
    for initial in (None, {}):
        full_store = FullCopyStore()
        bst_store = PersistentBSTStore()
        vf = full_store.create_version(initial)
        vb = bst_store.create_version(initial)
        assert vf == vb == 0
        assert full_store.retrieve(0) == bst_store.retrieve(0) == {}


def test_edge_case_update_empty_version():
    full_store = FullCopyStore()
    bst_store = PersistentBSTStore()
    full_store.create_version()
    bst_store.create_version()

    vf = full_store.update(0, "host", "localhost")
    vb = bst_store.update(0, "host", "localhost")
    assert vf == vb == 1
    assert full_store.retrieve(0) == bst_store.retrieve(0) == {}
    assert full_store.retrieve(1) == bst_store.retrieve(1) == {
        "host": "localhost"
    }


def test_edge_case_branch_empty_version():
    full_store = FullCopyStore()
    bst_store = PersistentBSTStore()
    full_store.create_version()
    bst_store.create_version()

    b1_f = full_store.branch(0)
    b1_b = bst_store.branch(0)
    b2_f = full_store.branch(0, "port", 8080)
    b2_b = bst_store.branch(0, "port", 8080)

    assert b1_f == b1_b == 1
    assert b2_f == b2_b == 2
    assert bst_store.versions[1] is None
    assert full_store.retrieve(1) == bst_store.retrieve(1) == {}
    assert full_store.retrieve(2) == bst_store.retrieve(2) == {"port": 8080}


def test_edge_case_insert_and_update_none_value():
    full_store = FullCopyStore()
    bst_store = PersistentBSTStore()
    full_store.create_version({"port": 8080})
    bst_store.create_version({"port": 8080})

    # Insert a key with value None.
    v1_f = full_store.update(0, "proxy", None)
    v1_b = bst_store.update(0, "proxy", None)
    assert v1_f == v1_b == 1
    assert full_store.read(1, "proxy") is None
    assert bst_store.read(1, "proxy") is None

    # Update an existing key to value None.
    v2_f = full_store.update(1, "port", None)
    v2_b = bst_store.update(1, "port", None)
    assert v2_f == v2_b == 2
    assert full_store.retrieve(2) == bst_store.retrieve(2) == {
        "port": None,
        "proxy": None,
    }


def test_edge_case_update_same_key_repeatedly():
    full_store = FullCopyStore()
    bst_store = PersistentBSTStore()
    full_store.create_version({"retries": 0})
    bst_store.create_version({"retries": 0})

    for step in range(1, 15):
        vf = full_store.update(step - 1, "retries", step)
        vb = bst_store.update(step - 1, "retries", step)
        assert vf == vb == step

    for vid in range(15):
        assert full_store.retrieve(vid) == bst_store.retrieve(vid) == {
            "retries": vid
        }


def test_edge_case_branch_multiple_times_from_version_zero():
    full_store = FullCopyStore()
    bst_store = PersistentBSTStore()
    full_store.create_version({"base": True})
    bst_store.create_version({"base": True})

    for idx in range(1, 10):
        vf = full_store.branch(0, f"opt_{idx}", idx)
        vb = bst_store.branch(0, f"opt_{idx}", idx)
        assert vf == vb == idx

    assert full_store.retrieve(0) == bst_store.retrieve(0) == {"base": True}
    for idx in range(1, 10):
        expected = {"base": True, f"opt_{idx}": idx}
        assert full_store.retrieve(idx) == expected
        assert bst_store.retrieve(idx) == expected


def test_edge_case_many_unchanged_versions():
    full_store = FullCopyStore()
    bst_store = PersistentBSTStore()
    full_store.create_version({"host": "localhost", "port": 8080})
    bst_store.create_version({"host": "localhost", "port": 8080})

    for idx in range(1, 25):
        vf = full_store.branch(0)
        vb = bst_store.branch(0)
        assert vf == vb == idx
        assert bst_store.versions[idx] is bst_store.versions[0]
        assert full_store.retrieve(idx) == bst_store.retrieve(idx)


def test_edge_case_sorted_and_reverse_sorted_insertions():
    sorted_keys = [f"key_{i:02d}" for i in range(30)]
    reverse_keys = list(reversed(sorted_keys))

    for key_order in (sorted_keys, reverse_keys):
        full_store = FullCopyStore()
        bst_store = PersistentBSTStore()
        full_store.create_version()
        bst_store.create_version()

        for step, key in enumerate(key_order, start=1):
            vf = full_store.update(step - 1, key, step)
            vb = bst_store.update(step - 1, key, step)
            assert vf == vb == step

        final_id = len(key_order)
        assert full_store.retrieve(final_id) == bst_store.retrieve(final_id)
        for step, key in enumerate(key_order, start=1):
            assert bst_store.read(final_id, key) == step


def test_bst_ordering_and_valid_roots_invariant():
    store = PersistentBSTStore()
    v0 = store.create_version()
    v1 = store.update(v0, "m", 1)
    v2 = store.update(v1, "d", 2)
    v3 = store.branch(v2, "t", 3)
    v4 = store.branch(v2, "a", 4)
    v5 = store.update(v3, "z", 5)

    for vid in (v0, v1, v2, v3, v4, v5):
        root = store.versions[vid]
        assert root is None or isinstance(root, Node)
        keys = _inorder_keys(root)
        assert keys == sorted(keys)
        assert len(keys) == len(set(keys))
