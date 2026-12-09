"""Full-copy baseline implementation for versioned configuration storage."""


class FullCopyStore:
    """Store each configuration version as an independent Python dictionary."""

    def __init__(self):
        """Initialize an empty version store."""
        self.versions = {}
        self.next_version_id = 0

    def create_version(self, initial_config=None):
        """Create a new version from an optional initial dictionary."""
        if initial_config is None:
            new_config = {}
        else:
            new_config = initial_config.copy()

        version_id = self.next_version_id
        self.versions[version_id] = new_config
        self.next_version_id += 1
        return version_id

    def update(self, version_id, key, value):
        """Create a new version by copying version_id and updating one key."""
        if version_id not in self.versions:
            raise KeyError(f"Invalid version ID: {version_id}")

        new_config = self.versions[version_id].copy()
        new_config[key] = value

        new_version_id = self.next_version_id
        self.versions[new_version_id] = new_config
        self.next_version_id += 1
        return new_version_id

    def retrieve(self, version_id):
        """Return a shallow copy of the configuration for version_id."""
        if version_id not in self.versions:
            raise KeyError(f"Invalid version ID: {version_id}")
        return self.versions[version_id].copy()

    def branch(self, source_version_id, key=None, value=None):
        """Create a new branch from source_version_id with an optional edit."""
        if source_version_id not in self.versions:
            raise KeyError(f"Invalid version ID: {source_version_id}")

        new_config = self.versions[source_version_id].copy()
        if key is not None:
            new_config[key] = value

        new_version_id = self.next_version_id
        self.versions[new_version_id] = new_config
        self.next_version_id += 1
        return new_version_id

    def read(self, version_id, key):
        """Return the value for key in version_id, or raise KeyError."""
        if version_id not in self.versions:
            raise KeyError(f"Invalid version ID: {version_id}")

        config = self.versions[version_id]
        if key not in config:
            raise KeyError(
                f"Key {key!r} not found in version {version_id}."
            )
        return config[key]
