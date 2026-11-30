# Benchmark protocol

Use the same save snapshot, scene, route, camera, window size, cache state, and duration. Change only one profile variable. Record whether the run is cold or warm and whether pipelines compiled.

`run-profile` records frame and GPU percentiles, frames above 50/100/500/1000 ms, process RSS, system wired/compressed/free memory, swap, NXNative memory statistics, pipeline mentions, and residency commit timing when exposed by the host.

Collectors force `LC_ALL=C` and `LANG=C`. Collector failures are written as comments and never terminate the game process. Run directories are ignored because they may contain personal paths, logs, and save copies.
