# Architecture

NXPotato is an orchestration layer, not an emulator or game package. `config/paths.env` points to an existing NXNative build. Profiles add environment overrides; runners launch the existing `dmhost`; state and benchmark artifacts stay in ignored local directories.

- `scripts/`: stable terminal entry points.
- `profiles/`: small, reviewable environment deltas.
- `tools/`: Python runners, collectors, analysis, and BYML utilities.
- `launcher/`: generic AppKit launcher and optional Discord adapter.
- `config/`: publishable examples; local values are ignored.
- `patches/`: documentation/specifications only—never extracted game files.
- `runs/` and `state/`: generated locally and ignored.

The normal runner uses a persistent isolated copy. The benchmark runner creates a fresh copy per run and records exact environment values. Both refuse to start when `dmhost` is already running.
