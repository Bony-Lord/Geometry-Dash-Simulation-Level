# Windows desktop app

## Capabilities

- load a `.gmd` file through a file picker
- play the level manually inside the simulator window
- search for one or more feasible routes
- replay the best or selected route
- save a found or manually-played route as a JSON macro or AutoHotkey v2 script
- load a saved macro and replay it again
- export solve reports (`report.md`, `report.json`, `schedule.json`)

## Runtime controls

- `Space` or left mouse button: hold input
- `R`: reset session
- `Esc`: stop current run

## Start from source

```bash
python tools/gdsim_gui.py
```

or on Windows:

```bat
py run_gui.pyw
```

## Build a single Windows executable (`.exe`)

```bat
scripts\build_windows.bat
```

After build, run:

```bat
dist\GD Sim Desktop.exe
```

This produces a single-file app via PyInstaller (`--onefile`).
