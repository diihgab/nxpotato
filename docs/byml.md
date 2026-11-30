# BYML safety

NXPotato ships no BYML/BGYML extracted from a game.

The reader preserves scalar type information while producing a human-readable view. The experimental patcher supports only little-endian BYML v7 root-dictionary booleans. It edits the inline four-byte payload in place, verifies that the file length and all offsets remain unchanged, writes a new file, refuses to overwrite an existing output, and emits a manifest with hashes and byte offsets.

It is not a serializer. It does not support nested writes, arrays, table rebuilding, string changes, or layout changes. Always keep the original outside the overlay and test changes incrementally.
