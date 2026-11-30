# Configuration

Run `./scripts/setup-config`, then edit `config/paths.env`.

| Key | Purpose |
|---|---|
| `NXNATIVE_ROOT` | Existing NXNative source checkout |
| `BUILD_ROOT` | Existing per-game build directory |
| `HOST` | Existing functional `dmhost` |
| `PATCHED_DIR` | Existing patched module directory |
| `ROMFS` | Existing read-only RomFS image |
| `ORIGINAL_SAVE` | Save source copied into isolated NXPotato state |
| `PYTHON` | Python 3.11+ executable |

All values are local and ignored by Git. NXPotato does not discover or upload them. Validate with `./scripts/check-setup`; this command never starts `dmhost`.
