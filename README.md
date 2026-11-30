<p align="center"><img src="assets/banner.svg" alt="NXPotato — Maximum performance. Minimum graphics." width="100%"></p>

<p align="center"><strong>English</strong> · <a href="README.pt-BR.md">Português (Brasil)</a></p>

# NXPotato

Performance optimization toolkit for [NXNative](https://github.com/seedds/nxnative) on memory-constrained Apple Silicon devices.

> [!WARNING]
> **Experimental community alpha.** This release provides testing and collaboration infrastructure; it does not yet ship a proven Zelda performance patch. Expect incomplete features, game-specific compatibility issues, and breaking changes. Never use your only save copy.

Community testing is welcome: share controlled results in [Performance reports](https://github.com/diihgab/nxpotato/issues/new?template=performance.yml), report reproducible problems in [Issues](https://github.com/diihgab/nxpotato/issues), and coordinate experiments in [Discussions](https://github.com/diihgab/nxpotato/discussions).

NXPotato keeps game files outside its repository and layers portable launch profiles, isolated saves, reproducible benchmarks, conservative BYML tooling, and a minimal native macOS launcher over an existing NXNative installation. It is an independent community project and is not affiliated with or endorsed by Nintendo, Apple, Discord, NXNative, or any game publisher.

> Users must supply their own legally obtained game data and comply with applicable laws and licenses. NXPotato does not distribute games, firmware, keys, shaders, or extracted assets.

## Project status

NXPotato is currently **v0.1.0-alpha**. The foundation is implemented; optimization results are not yet claimed. Public testing is intended to produce the evidence and compatibility matrix required for future performance profiles.

| Capability | Status |
|---|---|
| Portable path configuration | Implemented |
| 30/40/60 FPS experiment profiles | Implemented |
| Isolated normal-play and benchmark saves | Implemented |
| Memory/frame/residency benchmark collection | Implemented |
| Native macOS launcher | Implemented, experimental |
| Discord automatic activity detection | Implemented by launcher process identity |
| Discord Rich Presence adapter | Experimental; requires the official Social SDK |
| BYML v7 reader and surgical root-bool patcher | Experimental |
| Texture, mipmap, LOD, and residency optimization | Planned |

No stable 60 FPS, RAM reduction, or compatibility result is asserted by this release.

## Reference hardware

Development started on a MacBook Pro with Apple M2, integrated 10-core GPU, 8 GB unified memory, and macOS. Other Apple Silicon configurations are welcome, but must be benchmarked independently.

## Architecture

```text
existing NXNative build
        │
        ├── config/paths.env (local, ignored)
        │
NXPotato profiles ── runner ── dmhost
        │               ├── isolated saves
        │               ├── benchmark telemetry
        │               └── optional RomFS overlay reference
        └── native launcher + optional Discord adapter
```

See [Architecture](docs/architecture.md) for details.

## Requirements

- Apple Silicon Mac and macOS 12 or newer.
- A working, separately installed NXNative build.
- Python 3.11 or newer.
- Xcode Command Line Tools for the optional launcher.
- Your own legally obtained game data.

## Installation and configuration

```sh
git clone https://github.com/diihgab/nxpotato.git
cd nxpotato
./scripts/setup-config
```

Edit `config/paths.env`, then validate without launching a game:

```sh
./scripts/check-setup
```

The local configuration is ignored by Git. Never commit game paths, keys, or personal saves. See [Configuration](docs/configuration.md).

## Running

Create an isolated test-save baseline by copying—not modifying—the configured original save:

```sh
./scripts/refresh-test-save
```

Normal play with minimal instrumentation:

```sh
./scripts/play-profile fps-30
./scripts/play-profile fps-40
./scripts/play-profile fps-60
```

Detailed benchmark mode:

```sh
./scripts/run-profile fps-30 --label fixed-route
./scripts/compare-runs
```

NXPotato refuses to start a second `dmhost` process.

## Profiles

- `base`: conservative shared defaults.
- `fps-30`, `fps-40`, `fps-60`: frame-target experiments.
- `metal4-off`: changes only `DM_PSO_MTL4`.
- `prefetch-on`: changes only `DM_NVN_PREFETCH`.
- `upscaler-game`: changes only `DM_UPSCALER`.

Profiles are experiments, not universal recommendations. Compare one variable at a time.

## BYML tooling

NXPotato accepts loose, user-supplied BYML/BGYML files; it does not ship extracted files.

```sh
./scripts/inspect-byml path/to/file.bgyml
./scripts/patch-byml-bool input.bgyml output.bgyml --set ExampleFlag=false
```

The patcher supports little-endian BYML v7 root booleans and changes inline payload bytes only. It is deliberately not a general serializer. Read [BYML safety](docs/byml.md) before use.

## Launcher

Build the generic, ad-hoc-signed launcher without packaging any game resources:

```sh
./launcher/build-app.sh
```

It installs to `~/Applications/NXPotato.app` by default and references this checkout. Discord Rich Presence is optional and requires Discord's separately downloaded official Social SDK; no framework is redistributed here.

## Troubleshooting

- **A second instance is refused:** close the existing `dmhost` intentionally; NXPotato will not terminate it.
- **A path is missing:** run `./scripts/check-setup` and update `config/paths.env`.
- **No benchmark frames:** preserve the full run directory and inspect `log.txt` and `exit.json`.
- **Localized decimal parsing:** collectors force `LC_ALL=C` and also accept decimal commas defensively.
- **Overlay crash:** remove the overlay from the profile and verify the unmodified baseline first.

## Roadmap and contributing

The roadmap is in [ROADMAP.md](ROADMAP.md). Contributions are welcome under [CONTRIBUTING.md](CONTRIBUTING.md); security reports follow [SECURITY.md](SECURITY.md).

## License and credits

Original NXPotato code and visual assets are MIT licensed. See [LICENSE](LICENSE) and [NOTICE](NOTICE).

References and inspiration:

- [NXNative](https://github.com/seedds/nxnative), MIT licensed.
- [Kid with Sword Remake](https://github.com/cheemu21/kid-with-sword-remake), MIT licensed.

No code or proprietary game assets from those projects are bundled unless explicitly identified in `NOTICE`.
