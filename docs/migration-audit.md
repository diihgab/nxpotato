# Initial migration audit

## Explicitly migrated and generalized

- Benchmark runner and result analyzer.
- Normal-play runner and isolated-save snapshot tool.
- Environment parser and configuration validator.
- BYML v7 reader and inline boolean patch algorithm.
- AppKit launcher structure.
- Discord Rich Presence adapter source and build helper.
- Performance profile concepts.

Every migrated file was made title-neutral and stripped of machine-specific paths.

## Deliberately excluded

- ROM, NSP, XCI, NUP, NCA, RomFS, firmware, keys, and BIOS data.
- Patched game modules, `dmhost`, shader images, CAS databases, and pipeline packages.
- Original or modified game BYML/BGYML files and decoded field dumps.
- Saves, backups, runtime logs, benchmark outputs, and personal paths.
- Nintendo artwork and the installed game-specific launcher.
- Generated `.app` bundles, Mach-O binaries, and Discord frameworks.

The source project remains untouched and functional.
