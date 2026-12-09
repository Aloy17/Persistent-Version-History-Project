"""Unit and persistence-sharing tests for PersistentBSTStore."""

from dataclasses import FrozenInstanceError

import pytest

from src.persistent_bst import Node, PersistentBSTStore


def test_create_empty_version():
    store = PersistentBSTStore()
    v0 = store.create_version()

    assert v0 == 0
    assert store.versions[v0] is None
    assert store.retrieve(v0) == {}


def test_create_version_from_initial_dict():
    store = PersistentBSTStore()
    initial = {"port": 8080, "host": "localhost", "debug": False}
    v0 = store.create_version(initial)

    assert v0 == 0
    assert store.retrieve(v0) == {
        "debug": False,
        "host": "localhost",
        "port": 8080,
    }
    initial["port"] = 9999
    assert store.read(v0, "port") == 8080


def test_read_existing_key():
    store = PersistentBSTStore()
    v0 = store.create_version({"host": "localhost", "workers": 4})

    assert store.read(v0, "host") == "localhost"
    assert store.read(v0, "workers") == 4


def test_update_existing_key():
    store = PersistentBSTStore()
    v0 = store.create_version({"host": "localhost", "port": 8080})
    v1 = store.update(v0, "port", 9090)

    assert v1 == 1
    assert store.read(v1, "port") == 9090
    assert store.read(v1, "host") == "localhost"


def test_insert_new_key():
    store = PersistentBSTStore()
    v0 = store.create_version({"host": "localhost"})
    v1 = store.update(v0, "timeout", 30)

    assert v1 == 1
    assert store.retrieve(v1) == {"host": "localhost", "timeout": 30}


def test_retrieve_complete_version_in_sorted_order():
    store = PersistentBSTStore()
    v0 = store.create_version({"z": 26, "a": 1, "m": 13})

    retrieved = store.retrieve(v0)
    assert retrieved == {"a": 1, "m": 13, "z": 26}
    assert list(retrieved.keys()) == ["a", "m", "z"]


def test_branch_without_modification():
    store = PersistentBSTStore()
    v0 = store.create_version({"host": "localhost", "port": 8080})
    v1 = store.branch(v0)

    assert v1 == 1
    assert store.retrieve(v1) == {"host": "localhost", "port": 8080}


def test_branch_with_modification():
    store = PersistentBSTStore()
    v0 = store.create_version({"host": "localhost", "debug": False})
    v1 = store.branch(v0, "debug", True)

    assert v1 == 1
    assert store.retrieve(v1) == {"host": "localhost", "debug": True}
    assert store.read(v0, "debug") is False


def test_update_does_not_change_parent():
    store = PersistentBSTStore()
    v0 = store.create_version({"host": "localhost", "port": 8080})
    v1 = store.update(v0, "port", 3000)

    assert store.retrieve(v0) == {"host": "localhost", "port": 8080}
    assert store.retrieve(v1) == {"host": "localhost", "port": 3000}


def test_preserve_original_version_after_multiple_updates():
    store = PersistentBSTStore()
    v0 = store.create_version({"a": 1, "b": 2})
    v1 = store.update(v0, "a", 10)
    v2 = store.update(v1, "c", 30)
    v3 = store.update(v2, "b", 20)

    assert store.retrieve(v0) == {"a": 1, "b": 2}
    assert store.retrieve(v1) == {"a": 10, "b": 2}
    assert store.retrieve(v2) == {"a": 10, "b": 2, "c": 30}
    assert store.retrieve(v3) == {"a": 10, "b": 20, "c": 30}


def test_independent_branches():
    store = PersistentBSTStore()
    v0 = store.create_version({"host": "localhost", "port": 8080})
    branch_a = store.branch(v0, "port", 8081)
    branch_b = store.branch(v0, "port", 8082)
    branch_a_next = store.update(branch_a, "tls", True)

    assert store.retrieve(v0) == {"host": "localhost", "port": 8080}
    assert store.retrieve(branch_a) == {"host": "localhost", "port": 8081}
    assert store.retrieve(branch_a_next) == {
        "host": "localhost",
        "port": 8081,
        "tls": True,
    }
    assert store.retrieve(branch_b) == {"host": "localhost", "port": 8082}


def test_missing_key_raises_key_error():
    store = PersistentBSTStore()
    v0 = store.create_version({"host": "localhost"})

    with pytest.raises(KeyError):
        store.read(v0, "missing")


def test_invalid_version_retrieve_raises_key_error():
    store = PersistentBSTStore()
    store.create_version({"host": "localhost"})

    with pytest.raises(KeyError):
        store.retrieve(42)


def test_invalid_version_update_raises_key_error():
    store = PersistentBSTStore()
    store.create_version({"host": "localhost"})

    with pytest.raises(KeyError):
        store.update(-1, "host", "example.com")


def test_invalid_version_branch_raises_key_error():
    store = PersistentBSTStore()
    store.create_version({"host": "localhost"})

    with pytest.raises(KeyError):
        store.branch(7, "host", "example.com")


def test_update_preserves_original_root_object():
    store = PersistentBSTStore()
    v0 = store.create_version({"m": 1, "d": 2, "t": 3})
    original_root = store.versions[v0]

    v1 = store.update(v0, "d", 20)

    assert store.versions[v0] is original_root
    assert store.versions[v1] is not original_root


def test_branch_without_modification_reuses_exact_root_reference():
    store = PersistentBSTStore()
    v0 = store.create_version({"m": 1, "d": 2, "t": 3})
    v1 = store.branch(v0)

    assert store.versions[v1] is store.versions[v0]


def test_updating_branch_does_not_change_sibling():
    store = PersistentBSTStore()
    v0 = store.create_version({"env": "prod", "retries": 3})
    b1 = store.branch(v0)
    b2 = store.branch(v0)

    b1_updated = store.update(b1, "retries", 5)

    assert store.retrieve(b1_updated) == {"env": "prod", "retries": 5}
    assert store.retrieve(b2) == {"env": "prod", "retries": 3}
    assert store.versions[b2] is store.versions[v0]


def test_path_copying_reuses_unchanged_subtree_reference():
    store = PersistentBSTStore()
    # Build a predictable BST:
    #        "m"
    #       /   \
    #     "d"   "t"
    #     / \   / \
    #   "b" "f" "p" "z"
    v0 = store.create_version(
        {"m": 1, "d": 2, "t": 3, "b": 4, "f": 5, "p": 6, "z": 7}
    )
    v1 = store.update(v0, "b", 40)

    root_v0 = store.versions[v0]
    root_v1 = store.versions[v1]

    # Nodes on the modified path ("m" -> "d" -> "b") are newly created.
    assert root_v1 is not root_v0
    assert root_v1.left is not root_v0.left
    assert root_v1.left.left is not root_v0.left.left

    # Untouched right subtree ("t" -> "p", "z") and sibling ("f") are shared.
    assert root_v1.right is root_v0.right
    assert root_v1.left.right is root_v0.left.right

    assert store.read(v0, "b") == 4
    assert store.read(v1, "b") == 40


def test_frozen_node_cannot_be_modified():
    node = Node(key="host", value="localhost")

    with pytest.raises(FrozenInstanceError):
        node.value = "example.com"
