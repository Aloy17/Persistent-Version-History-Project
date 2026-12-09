# Algorithm Design Document: Persistent Version History

**Case Study:** 28  
**Subject:** Data Structures and Algorithms (MCA Semester I)  
**Language:** Python 3.13  

---

## 1. Formal Problem Definition

### 1.1 Real-World Scenario

Modern software systems, servers, and build tools rely on configuration settings (such as database hosts, port numbers, feature flags, and timeout limits). During maintenance or experimentation, administrators frequently update configuration keys. If a new change introduces an error, the system must be able to inspect or roll back to an earlier configuration. Furthermore, an engineer may want to create an experimental branch from an older stable configuration without disturbing the main version history or other branches.

A naive solution copies the entire configuration on every change, which wastes memory when configurations are large and only one key changes at a time. Persistent data structures solve this by keeping all historical versions accessible while sharing unchanged data between versions.

### 1.2 Computational Problem

Design and maintain a **versioned key-value configuration store** where each update or branch operation produces a **new immutable version** without altering any previously created version. Every version must remain independently readable, retrievable, and usable as the starting point for future versions or branches.

### 1.3 Input Format

- **Keys:** Strings (for example, `"host"`, `"port"`, `"timeout"`), compared using standard lexicographical ordering (`<`, `>`, `==`).
- **Values:** Configuration values associated with keys (for example, strings, integers, booleans, or `None`).
- **Version Identifiers:** Non-negative integers assigned sequentially (`0, 1, 2, ...`) as versions are created.
- **Initial Configuration (optional):** An optional Python dictionary or mapping of string keys to values used to populate the initial version.

### 1.4 Output Format

- **Create / Update / Branch operations:** Return the integer `version_id` of the newly created version.
- **Read operation:** Return the value associated with the requested key in the specified version.
- **Retrieve operation:** Return a complete dictionary (key-value mapping) representing all entries in the specified version.

### 1.5 Assumptions

1. Keys within a configuration are mutually comparable using standard ordering operators (`<`, `>`, `==`).
2. Keys are unique within any single version; updating an existing key replaces its value in the new version only.
3. Values are treated as immutable after insertion. Callers must not mutate mutable values through references returned by `read()` or `retrieve()`. In particular, `retrieve()` returns a shallow dictionary copy rather than a deep copy, and the implementation does not independently protect nested mutable values from external mutation.
4. Operations execute sequentially in a single-threaded environment.
5. Version identifiers are generated monotonically starting from `0`.

### 1.6 Constraints

1. Historical versions must never be overwritten or deleted when new versions or branches are created.
2. The persistent BST implementation must be written manually using immutable nodes without external persistent-structure libraries.
3. Memory usage is finite; therefore, unnecessary full copies should be avoided in the persistent approach.

### 1.7 Simple Configuration Example

Suppose we start with version `0`:

- **Version 0 (initial):** `{"debug": False, "host": "localhost", "port": 8080}`
- **Update `"port"` to `9090` from Version 0 → creates Version 1:**  
  `{"debug": False, "host": "localhost", "port": 9090}`  
  (Version 0 still has `"port": 8080`.)
- **Branch from Version 0 and update `"debug"` to `True` → creates Version 2:**  
  `{"debug": True, "host": "localhost", "port": 8080}`  
  (Version 0 and Version 1 remain unchanged; Version 2 diverges from Version 0.)

### 1.8 Core Operations and Error Handling

1. **Create an initial version (`create_version(initial_config=None)`):**  
   Creates version `0` (or the next version ID if called to seed an empty/initial store) from an optional mapping of initial `(key, value)` pairs. Returns the new `version_id`.
2. **Update a key (`update(version_id, key, value)`):**  
   Takes an existing `version_id`, inserts or updates `key` with `value`, and produces a new version. Returns the new `version_id`.
3. **Retrieve an old version (`retrieve(version_id)`):**  
   Returns a full key-value dictionary representing the complete configuration at `version_id`.
4. **Branch from an existing version (`branch(source_version_id, key=None, value=None)`):**  
   Creates a new version derived from any earlier `source_version_id`. If a `key` and `value` are provided, the new branch immediately applies that update; otherwise, it starts as an identical independent version from `source_version_id`. Returns the new `version_id`.
5. **Read a configuration value (`read(version_id, key)`):**  
   Looks up and returns the value of `key` in `version_id`.

**Error Handling:**

- **Invalid version identifier:** If `version_id` does not exist in the version store (for example, a negative number or an ID not yet created), raise `KeyError` with a clear message indicating the unknown version.
- **Missing key:** If `key` does not exist in the specified `version_id` during `read`, raise `KeyError` indicating that the key is absent in that version.

---

## 2. Correctness Invariants

The following invariants must hold after every operation in both Approach A and Approach B:

1. **Version Immutability:**  
   Creating a new version (via update or branch) must never modify the contents of any previously created version.  
   *How it will be tested:* Record the full dictionary snapshot of version `v` before performing subsequent updates or branches from `v`. After those operations complete, retrieve `v` again and assert exact equality with the recorded snapshot.

2. **Version Independence:**  
   Updates applied to one branch must never affect any other branch or the shared ancestor version.  
   *How it will be tested:* Create version `v0`, branch `v1` from `v0` with key updates, and branch `v2` from `v0` with overlapping and distinct key updates. Verify that `v0`, `v1`, and `v2` each return only their own expected values.

3. **BST Ordering (Approach B):**  
   For every node in any version's Binary Search Tree, all keys in its left subtree are strictly smaller than the node's key, and all keys in its right subtree are strictly larger than the node's key. No duplicate keys exist in a single version.  
   *How it will be tested:* Perform an in-order traversal of the BST root for every version and verify that the resulting key sequence is strictly increasing.

4. **Version Accessibility:**  
   Every successfully created version remains retrievable for the entire lifetime of the version store, and its key-value pairs match the exact state expected at creation.  
   *How it will be tested:* Run randomized sequences of creates, updates, and branches against a simple reference oracle (a list of independent dictionaries) and verify that every version ID from `0` to the latest returns identical results to the oracle on both `read` and `retrieve`.

---

## 3. Approach A — Full-Copy Baseline

### 3.1 Explanation

In the full-copy baseline, each version is stored as a separate Python `dict` inside a version table (such as a list or dictionary mapping `version_id -> dict`). Whenever a key is updated or a branch is created, the implementation copies the entire dictionary of the base version, applies the change to the copy, and stores the new dictionary under a new `version_id`.

Because every version owns a completely independent dictionary, old versions are naturally preserved and branches cannot interfere with one another. However, copying every entry on each update becomes expensive as the configuration grows.

### 3.2 Pseudocode

```text
FUNCTION create_version(initial_config=None):
    IF initial_config is None:
        new_config = empty dictionary
    ELSE:
        new_config = shallow copy of initial_config
    version_id = next_version_id
    versions[version_id] = new_config
    next_version_id = next_version_id + 1
    RETURN version_id
```

```text
FUNCTION update(version_id, key, value):
    IF version_id not in versions:
        RAISE KeyError("Invalid version ID")
    base_config = versions[version_id]
    new_config = shallow copy of base_config
    new_config[key] = value
    new_id = next_version_id
    versions[new_id] = new_config
    next_version_id = next_version_id + 1
    RETURN new_id
```

```text
FUNCTION branch(source_version_id, key=None, value=None):
    IF source_version_id not in versions:
        RAISE KeyError("Invalid version ID")
    base_config = versions[source_version_id]
    new_config = shallow copy of base_config
    IF key is not None:
        new_config[key] = value
    new_id = next_version_id
    versions[new_id] = new_config
    next_version_id = next_version_id + 1
    RETURN new_id
```

```text
FUNCTION read(version_id, key):
    IF version_id not in versions:
        RAISE KeyError("Invalid version ID")
    config = versions[version_id]
    IF key not in config:
        RAISE KeyError("Key not found in version")
    RETURN config[key]
```

```text
FUNCTION retrieve(version_id):
    IF version_id not in versions:
        RAISE KeyError("Invalid version ID")
    RETURN shallow copy of versions[version_id]
```

### 3.3 Complexity Analysis (Approach A)

Let $n$ be the number of keys in the base version:

- **Create initial version (with $k$ initial keys):** $O(k)$ time, $O(k)$ auxiliary space.
- **Read a key:** $O(1)$ average time (hash table lookup), $O(1)$ auxiliary space.
- **Update a key:** $O(n)$ time and $O(n)$ auxiliary space, because all $n$ dictionary entries are copied into a new dictionary.
- **Branch from an old version:** $O(n)$ time and $O(n)$ auxiliary space for copying the source version's dictionary.
- **Retrieve a full version:** $O(n)$ time and $O(n)$ auxiliary space to return a safe copy of the dictionary (preventing callers from mutating internal state).

---

## 4. Approach B — Persistent BST (Path Copying)

### 4.1 Explanation

- **Binary Search Tree (BST) Structure:** Configuration entries are stored in a BST ordered by `key`. Each node holds a `key`, a `value`, a `left` child reference, and a `right` child reference.
- **Immutable Nodes:** Each BST node is immutable (for example, implemented using a frozen `@dataclass(frozen=True)`). Once created, a node's `key`, `value`, `left`, and `right` fields can never be reassigned.
- **Path Copying:** When inserting or updating a key starting from an existing version's root, we traverse from the root down to the target key position. Instead of modifying existing nodes, we allocate **new nodes only along the visited search path**.
- **Safe Subtree Sharing:** For every newly created node along the path, the child pointer that was *not* traversed continues to point directly to the existing child node from the previous version. Because all nodes are immutable, sharing subtrees between versions is completely safe: no future update can alter a shared subtree.
- **Version Roots:** The version manager stores a mapping `version_id -> root_node` (where `None` represents an empty configuration). Creating a new version simply records a new root pointer.

### 4.2 Pseudocode

```text
RECORD Node (immutable):
    key
    value
    left = None
    right = None
```

```text
FUNCTION _update_node(node, key, value):
    IF node is None:
        RETURN new Node(key, value, None, None)

    IF key == node.key:
        RETURN new Node(key, value, node.left, node.right)
    ELSE IF key < node.key:
        new_left = _update_node(node.left, key, value)
        RETURN new Node(node.key, node.value, new_left, node.right)
    ELSE:
        new_right = _update_node(node.right, key, value)
        RETURN new Node(node.key, node.value, node.left, new_right)
```

```text
FUNCTION create_version(initial_config=None):
    root = None
    IF initial_config is not None:
        FOR each (key, value) in initial_config:
            root = _update_node(root, key, value)
    version_id = next_version_id
    versions[version_id] = root
    next_version_id = next_version_id + 1
    RETURN version_id
```

```text
FUNCTION update(version_id, key, value):
    IF version_id not in versions:
        RAISE KeyError("Invalid version ID")
    root = versions[version_id]
    new_root = _update_node(root, key, value)
    new_id = next_version_id
    versions[new_id] = new_root
    next_version_id = next_version_id + 1
    RETURN new_id
```

```text
FUNCTION branch(source_version_id, key=None, value=None):
    IF source_version_id not in versions:
        RAISE KeyError("Invalid version ID")
    source_root = versions[source_version_id]
    IF key is None:
        new_root = source_root
    ELSE:
        new_root = _update_node(source_root, key, value)
    new_id = next_version_id
    versions[new_id] = new_root
    next_version_id = next_version_id + 1
    RETURN new_id
```

```text
FUNCTION read(version_id, key):
    IF version_id not in versions:
        RAISE KeyError("Invalid version ID")
    current = versions[version_id]
    WHILE current is not None:
        IF key == current.key:
            RETURN current.value
        ELSE IF key < current.key:
            current = current.left
        ELSE:
            current = current.right
    RAISE KeyError("Key not found in version")
```

```text
FUNCTION retrieve(version_id):
    IF version_id not in versions:
        RAISE KeyError("Invalid version ID")
    root = versions[version_id]
    result = empty dictionary
    stack = empty list
    current = root
    WHILE current is not None OR stack is not empty:
        WHILE current is not None:
            stack.append(current)
            current = current.left
        current = stack.pop()
        result[current.key] = current.value
        current = current.right
    RETURN result
```

### 4.3 Complexity Analysis (Approach B)

Let $n$ be the number of keys in the version and $h$ be the height of that version's BST:

- **Create initial version (from $k$ entries inserted one by one):**
  - Each insertion into the growing tree takes $O(h)$ time (and $O(h)$ auxiliary space for path copying), where $h$ is the current height of the tree at that step.
  - Using the maximum height $h$ reached during construction, the total construction cost has a general upper bound of $O(k \cdot h)$ time and $O(k \cdot h)$ nodes created (though the final version only keeps $k$ reachable nodes; intermediate nodes created during earlier insertions can be garbage-collected if not saved as separate versions).
  - The exact cost depends on the insertion order:
    - **Worst case (skewed tree):** If the $k$ keys are inserted in sorted or reverse-sorted order, the height grows by 1 at each step ($1, 2, \dots, k$), giving $O(k^2)$ total construction time.
    - **Balanced / typical order:** When the insertion order produces a reasonably balanced tree ($h \approx \log k$), construction takes approximately $O(k \log k)$ time.
- **Search / Read a key:** $O(h)$ time, $O(1)$ auxiliary space (using an iterative loop).
- **Insert or Update a key (path copying):** $O(h)$ time and $O(h)$ auxiliary space, because at most $h + 1$ new nodes are created along the search path (plus recursion stack depth $O(h)$).
- **Branch from an old version:**
  - Without immediate key update: $O(1)$ time and $O(1)$ auxiliary space (a new version ID points to the existing immutable root).
  - With an initial key update: $O(h)$ time and $O(h)$ auxiliary space.
- **Retrieve a full version:** $O(n)$ time and $O(n)$ auxiliary space to traverse all $n$ nodes and build a dictionary.

**Important Note on BST Height ($h$):**  
We do **not** claim $O(\log n)$ unconditionally. An ordinary (unbalanced) BST does not automatically rebalance itself. If keys are inserted in sorted or reverse-sorted order, the tree becomes skewed and its height reaches $h = n - 1$ (measured in edges), making search and update $O(n)$ in the worst case. When keys are inserted in an order that keeps the tree reasonably balanced, $h$ is $O(\log n)$, which is much smaller than $n$.

---

## 5. Correctness Reasoning

### 5.1 Full-Copy Baseline (`FullCopyStore`)

1. **Separate copy on update:** `update(version_id, key, value)` calls `base_config.copy()` to allocate a brand-new dictionary before writing `new_config[key] = value`.
2. **Original dictionary untouched:** Because `new_config` is a distinct dictionary object stored under `next_version_id`, the dictionary stored at `versions[version_id]` is never mutated. Similarly, `retrieve(version_id)` returns a shallow `config.copy()`, preventing external callers from mutating the stored key-value mapping (assuming values themselves are not mutated in place, per Section 1.5).
3. **Branch independence:** `branch(source_version_id, key, value)` also copies `versions[source_version_id]` into a separate dictionary. Subsequent updates to one branch only copy and modify that branch's dictionary, never affecting the source version or sibling branches.

### 5.2 Persistent BST (`PersistentBSTStore`)

1. **BST ordering invariant preserved:** `_update_node(node, key, value)` descends left only when `key < node.key` and right only when `key > node.key`. When `key == node.key`, it replaces the value in a new node with the same `left` and `right` subtrees; when `node is None`, it creates a leaf `Node(key, value)`. By structural induction, every node in the returned tree has strictly smaller keys in its left subtree and strictly larger keys in its right subtree.
2. **Only affected path recreated:** At each recursion level, `_update_node` allocates exactly one new `Node` for the visited node on the root-to-target search path.
3. **Safe subtree sharing via immutability:** When descending left, the newly created parent reuses `node.right` directly; when descending right, it reuses `node.left` directly. Because `Node` is decorated with `@dataclass(frozen=True)`, no code can reassign `key`, `value`, `left`, or `right` on an existing node, so sharing subtrees across versions cannot introduce side effects.
4. **New version root without altering old roots:** `update` stores `new_root` under a fresh `next_version_id` in `versions`, leaving `versions[version_id]` pointing to the untouched original root.
5. **Safe no-update branching:** When `branch(source_version_id)` is called with `key=None`, it stores `source_root` under a new version ID. Because `source_root` and all its descendants are immutable, any future update on either the source or the branch will create a new path of nodes without altering the shared root.

### 5.3 Why These Guarantees Establish Persistence and Independence

- **Historical-version preservation:** Under the stated value-immutability assumption (Section 1.5), every version ID in `versions` maps to a version mapping or BST structure that is never mutated in place—either a shallow-copied `dict` (`FullCopyStore`) or an immutable BST root (`PersistentBSTStore`). Therefore, every previously created version's key-value mapping and tree structure remain readable and intact forever.
- **Branch independence:** Branching creates a new version ID whose state is either a fresh shallow dictionary copy (`FullCopyStore`) or an immutable root (`PersistentBSTStore`). Updates on one branch never propagate to the ancestor or any sibling branch.

---

## 6. Algorithm Comparison

| Aspect | Approach A: Full-Copy Baseline | Approach B: Persistent BST (Path Copying) |
| :--- | :--- | :--- |
| **Data representation** | One Python `dict` per version | Immutable BST `Node`s; one root pointer per version |
| **Lookup (`read`)** | $O(1)$ average | $O(h)$ |
| **Update (`update`)** | $O(n)$ time, $O(n)$ space | $O(h)$ time, $O(h)$ space |
| **Branching (`branch`)** | $O(n)$ time, $O(n)$ space | $O(1)$ without update; $O(h)$ with update |
| **Additional memory per update** | $n$ dictionary entries copied | At most $h + 1$ BST nodes created |
| **Node / data sharing** | None (full copy every time) | Unchanged subtrees shared safely across versions |
| **Implementation complexity** | Very low (built-in `dict.copy()`) | Moderate (manual BST traversal & path copying) |

### Expected Workload Conditions

- **When Approach A (Full Copy) may be preferable:**
  - Configurations are small (small $n$), where Python's C-level `dict.copy()` is very fast and has low constant overhead.
  - Workloads are read-heavy with few updates, where $O(1)$ dictionary lookup outperforms $O(h)$ tree traversal.
  - Keys are inserted in strictly sorted order into an unbalanced BST, causing $h \approx n$ and eroding the asymptotic advantage of path copying.
- **When Approach B (Persistent BST) may be preferable:**
  - Configurations are medium to large ($n$ is large) and many versions or branches are created with only one or a few key changes per version.
  - The BST remains reasonably balanced ($h \ll n$), so creating $O(h)$ nodes per update uses significantly less memory and time than copying all $n$ entries.

---

## 7. Design Decisions

1. **Python 3.13:** Chosen for clean, readable syntax, built-in `tracemalloc` for memory measurement, `time`/`statistics` for benchmarking, and `pytest`/`matplotlib` support.
2. **Dictionary Copying as Baseline (Approach A):** Python's `dict` is the most natural, idiomatic way a developer would store key-value configurations without persistence. Using `dict.copy()` provides an honest, high-speed baseline to measure the real trade-offs of persistence.
3. **Persistent BST with Path Copying (Approach B):** A Binary Search Tree is a foundational DSA structure taught in MCA Semester I. Implementing it with immutable nodes demonstrates structural sharing and path copying clearly without introducing advanced self-balancing trees (such as AVL, Red-Black trees, or HAMTs) that would obscure the core persistence concept.
4. **Immutable Nodes:** Using a frozen dataclass prevents accidental in-place mutation of shared nodes. This guarantees version immutability and version independence by construction, making correctness reasoning straightforward.
