"""Full-copy baseline implementation for versioned configuration storage."""


class FullCopyStore:
    """Store configuration versions by copying the full dictionary on each
    change.
    """

    def __init__(self):
        """Initialize an empty version store."""
        self.versions = {}
        self.next_version_id = 0

    def _get_version(self, version_id):
        """Return the internal dictionary for a version or raise KeyError."""
        if version_id not in self.versions:
            raise KeyError(f"Invalid version ID: {version_id}")
        return self.versions[version_id]

    def _save_version(self, config_dict):
        """Store a configuration dictionary under the next sequential ID."""
        version_id = self.next_version_id
        self.versions[version_id] = config_dict
        self.next_version_id += 1
        return version_id

    def create_version(self, initial_config=None):
        """Create a new version from an optional initial dictionary."""
        if initial_config is None:
            new_config = {}
        else:
            new_config = initial_config.copy()
        return self._save_version(new_config)

    def update(self, version_id, key, value):
        """Create a new version by copying version_id and updating one key."""
        base_config = self._get_version(version_id)
        new_config = base_config.copy()
        new_config[key] = value
        return self._save_version(new_config)

    def retrieve(self, version_id):
        """Return a safe copy of the full configuration for version_id."""
        config = self._get_version(version_id)
        return config.copy()

    def branch(self, source_version_id, key=None, value=None):
        """Create a new branch from source_version_id with an optional
        update.
        """
        base_config = self._get_version(source_version_id)
        new_config = base_config.copy()
        if key is not None:
            new_config[key] = value
        return self._save_version(new_config)

    def read(self, version_id, key):
        """Return the value for key in version_id, or raise KeyError."""
        config = self._get_version(version_id)
        if key not in config:
            raise KeyError(
                f"Key {key!r} not found in version {version_id}."
            )
        return config[key]
