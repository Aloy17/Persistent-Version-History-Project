"""Unit tests for the FullCopyStore baseline implementation."""

import pytest

from src.full_copy import FullCopyStore


def test_create_empty_initial_version():
    store = FullCopyStore()
    v0 = store.create_version()
    assert v0 == 0
    assert store.retrieve(v0) == {}


def test_create_version_with_initial_config():
    store = FullCopyStore()
    initial = {"host": "localhost", "port": 8080, "debug": False}
    v0 = store.create_version(initial)

    assert v0 == 0
    assert store.retrieve(v0) == {
        "host": "localhost",
        "port": 8080,
        "debug": False,
    }
    # Mutating caller's input dictionary must not affect the stored version.
    initial["port"] = 9999
    assert store.read(v0, "port") == 8080


def test_update_existing_key():
    store = FullCopyStore()
    v0 = store.create_version({"host": "localhost", "port": 8080})
    v1 = store.update(v0, "port", 9090)

    assert v1 == 1
    assert store.read(v1, "port") == 9090
    assert store.read(v1, "host") == "localhost"


def test_insert_new_key():
    store = FullCopyStore()
    v0 = store.create_version({"host": "localhost"})
    v1 = store.update(v0, "timeout", 30)

    assert v1 == 1
    assert store.retrieve(v1) == {"host": "localhost", "timeout": 30}


def test_read_value():
    store = FullCopyStore()
    v0 = store.create_version({"log_level": "INFO", "workers": 4})

    assert store.read(v0, "log_level") == "INFO"
    assert store.read(v0, "workers") == 4


def test_retrieve_complete_version():
    store = FullCopyStore()
    v0 = store.create_version({"a": 1, "b": 2})
    v1 = store.update(v0, "c", 3)

    assert store.retrieve(v0) == {"a": 1, "b": 2}
    assert store.retrieve(v1) == {"a": 1, "b": 2, "c": 3}


def test_branch_without_modification():
    store = FullCopyStore()
    v0 = store.create_version({"host": "localhost", "port": 8080})
    v1 = store.branch(v0)

    assert v1 == 1
    assert store.retrieve(v1) == {"host": "localhost", "port": 8080}


def test_branch_with_modification():
    store = FullCopyStore()
    v0 = store.create_version({"host": "localhost", "debug": False})
    v1 = store.branch(v0, "debug", True)

    assert v1 == 1
    assert store.retrieve(v1) == {"host": "localhost", "debug": True}
    assert store.read(v0, "debug") is False


def test_read_missing_key_raises_key_error():
    store = FullCopyStore()
    v0 = store.create_version({"host": "localhost"})

    with pytest.raises(KeyError):
        store.read(v0, "missing_key")


def test_retrieve_invalid_version_raises_key_error():
    store = FullCopyStore()
    store.create_version({"host": "localhost"})

    with pytest.raises(KeyError):
        store.retrieve(99)


def test_update_invalid_version_raises_key_error():
    store = FullCopyStore()
    store.create_version({"host": "localhost"})

    with pytest.raises(KeyError):
        store.update(-1, "host", "example.com")


def test_branch_invalid_version_raises_key_error():
    store = FullCopyStore()
    store.create_version({"host": "localhost"})

    with pytest.raises(KeyError):
        store.branch(5, "host", "example.com")


def test_immutability_updating_version_zero_leaves_it_unchanged():
    store = FullCopyStore()
    v0 = store.create_version({"host": "localhost", "port": 8080})
    v1 = store.update(v0, "port", 3000)
    v2 = store.update(v1, "tls", True)

    assert store.retrieve(v0) == {"host": "localhost", "port": 8080}
    assert store.retrieve(v1) == {"host": "localhost", "port": 3000}
    assert store.retrieve(v2) == {
        "host": "localhost",
        "port": 3000,
        "tls": True,
    }


def test_immutability_branching_from_version_zero_leaves_it_unchanged():
    store = FullCopyStore()
    v0 = store.create_version({"env": "prod", "retries": 3})
    branch_a = store.branch(v0, "env", "staging")
    branch_b = store.branch(v0)

    assert store.retrieve(v0) == {"env": "prod", "retries": 3}
    assert store.retrieve(branch_a) == {"env": "staging", "retries": 3}
    assert store.retrieve(branch_b) == {"env": "prod", "retries": 3}


def test_immutability_updating_one_branch_does_not_affect_another():
    store = FullCopyStore()
    v0 = store.create_version({"host": "localhost", "port": 8080})
    branch_a = store.branch(v0, "port", 8081)
    branch_b = store.branch(v0, "port", 8082)

    branch_a_v2 = store.update(branch_a, "region", "us-east")

    assert store.retrieve(v0) == {"host": "localhost", "port": 8080}
    assert store.retrieve(branch_a) == {"host": "localhost", "port": 8081}
    assert store.retrieve(branch_a_v2) == {
        "host": "localhost",
        "port": 8081,
        "region": "us-east",
    }
    assert store.retrieve(branch_b) == {"host": "localhost", "port": 8082}


def test_immutability_modifying_retrieved_dict_does_not_mutate_store():
    store = FullCopyStore()
    v0 = store.create_version({"host": "localhost", "port": 8080})

    snapshot = store.retrieve(v0)
    snapshot["port"] = 1234
    snapshot["injected"] = "bad"

    assert store.retrieve(v0) == {"host": "localhost", "port": 8080}
    with pytest.raises(KeyError):
        store.read(v0, "injected")
