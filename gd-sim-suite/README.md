# gd-sim-suite

Source-grounded analytical Geometry Dash simulator, solver, and desktop viewer.

## What is included

- `.gmd` parser / writer for plist-embedded level strings
- public-source-backed constants for speeds, mode enums, common portals, pads, and orbs
- fixed-step physics engine for common forms and gameplay objects
- beam-search route finder and alternative-route / skip scan
- CLI for inspect / simulate / solve
- Windows-oriented desktop GUI with manual play, solve, replay, and macro save/load
- bundled sample `.gmd` levels and unit tests
- GitHub-ready project layout with CI and Windows build scripts

## Important scope note

This project is designed to be **honest** about parity:

- it is **high-fidelity for a practical subset** of gameplay-affecting objects,
- it reports unsupported gameplay IDs instead of pretending they are modeled,
- it can replay and verify the routes it finds inside its own simulator,
- it does **not** claim perfect 1:1 parity with the closed-source official engine.

## CLI examples

Write bundled sample levels:

```bash
python tools/gdsim_cli.py make-samples --out samples/generated
```

Inspect a level:

```bash
python tools/gdsim_cli.py inspect --gmd path/to/level.gmd
```

Solve a level and emit reports:

```bash
python tools/gdsim_cli.py solve --gmd path/to/level.gmd --out out
```

Replay a schedule:

```bash
python tools/gdsim_cli.py simulate --gmd path/to/level.gmd --schedule out/schedule.json
```

## Desktop GUI

Launch the app from source:

```bash
python tools/gdsim_gui.py
```

or on Windows:

```bat
py run_gui.pyw
```

### GUI features

- open a `.gmd` file from a file picker
- start manual play inside the simulator canvas
- search for one or more candidate routes
- replay the best or a selected route
- save the current route as a JSON macro or export it as an AutoHotkey v2 script
- load a saved macro and replay it again
- export `report.md`, `report.json`, and `schedule.json`

### Manual controls

- `Space` or left mouse button: hold input
- `R`: reset session
- `Esc`: stop current run

## Windows packaging

PyInstaller is configured with `windows/gd-sim-desktop.spec`.

Build from a Windows shell:

```bat
scripts\build_windows.bat
```

See `docs/windows_app.md` for details.

## GitHub-ready layout

This repository includes:

- `.github/workflows/ci.yml`
- `.gitignore`
- `LICENSE`
- `requirements-build.txt`
- Windows build scripts and PyInstaller spec

To publish it, see `docs/github_publish.md`.

## Project layout

- `gdsim/` core package
- `gdsim_app/` desktop GUI package
- `tools/gdsim_cli.py` CLI entry point
- `tools/gdsim_gui.py` GUI entry point
- `samples/` sample levels and macro examples
- `tests/` regression tests
- `docs/public_sources.md` public-source provenance for constants and IDs

## Running tests

```bash
python -m unittest discover -s tests -v
```

GUI smoke test on Linux with a virtual display:

```bash
xvfb-run -a python tools/gdsim_gui.py --gmd samples/generated/basic_cube_jump.gmd --smoke-test --autoclose-ms 600
```
