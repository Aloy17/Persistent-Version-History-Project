"""Persistent Binary Search Tree (BST) implementation using path copying."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Node:
    """Immutable node in a persistent Binary Search Tree."""

    key: str
    value: object
    left: "Node | None" = None
    right: "Node | None" = None


class PersistentBSTStore:
    """Store configuration versions as immutable BST roots using path copying.
    """

    def __init__(self):
        """Initialize an empty persistent version store."""
        self.versions = {}
        self.next_version_id = 0

    def _get_root(self, version_id):
        """Return the BST root for version_id or raise KeyError."""
        if version_id not in self.versions:
            raise KeyError(f"Invalid version ID: {version_id}")
        return self.versions[version_id]

    def _save_version(self, root):
        """Store a BST root under the next sequential version ID."""
        version_id = self.next_version_id
        self.versions[version_id] = root
        self.next_version_id += 1
        return version_id

    def _update_node(self, node, key, value):
        """Return a new BST root with key set to value via path copying."""
        if node is None:
            return Node(key=key, value=value)

        if key == node.key:
            return Node(
                key=key,
                value=value,
                left=node.left,
                right=node.right,
            )

        if key < node.key:
            new_left = self._update_node(node.left, key, value)
            return Node(
                key=node.key,
                value=node.value,
                left=new_left,
                right=node.right,
            )

        new_right = self._update_node(node.right, key, value)
        return Node(
            key=node.key,
            value=node.value,
            left=node.left,
            right=new_right,
        )

    def create_version(self, initial_config=None):
        """Create a new version from an optional initial dictionary."""
        root = None
        if initial_config is not None:
            for key, value in initial_config.items():
                root = self._update_node(root, key, value)
        return self._save_version(root)

    def update(self, version_id, key, value):
        """Create a new version by updating one key via path copying."""
        root = self._get_root(version_id)
        new_root = self._update_node(root, key, value)
        return self._save_version(new_root)

    def retrieve(self, version_id):
        """Return a sorted dictionary of all key-value pairs in version_id."""
        root = self._get_root(version_id)
        result = {}
        stack = []
        current = root

        while current is not None or stack:
            while current is not None:
                stack.append(current)
                current = current.left
            current = stack.pop()
            result[current.key] = current.value
            current = current.right

        return result

    def branch(self, source_version_id, key=None, value=None):
        """Create a new branch from source_version_id with an optional
        update.
        """
        source_root = self._get_root(source_version_id)
        if key is None:
            new_root = source_root
        else:
            new_root = self._update_node(source_root, key, value)
        return self._save_version(new_root)

    def read(self, version_id, key):
        """Search iteratively for key in version_id and return its value."""
        current = self._get_root(version_id)
        while current is not None:
            if key == current.key:
                return current.value
            if key < current.key:
                current = current.left
            else:
                current = current.right
        raise KeyError(f"Key {key!r} not found in version {version_id}.")
