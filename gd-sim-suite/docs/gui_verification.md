# GUI verification log

The desktop layer was verified in this environment with:

```bash
python -m unittest discover -s tests -v
xvfb-run -a python tools/gdsim_gui.py --gmd samples/generated/basic_cube_jump.gmd --smoke-test --autoclose-ms 600
```

What this covers:

- parser, solver, macro roundtrip, and replay tests pass
- the Tk desktop application imports, creates the main window, preloads a `.gmd`, draws the scene, and closes cleanly under an automated smoke run

What remains Windows-specific:

- final `.exe` packaging must be produced on Windows using PyInstaller
- the provided PyInstaller spec and build scripts are included for that purpose
