# Verification log

The project was smoke-tested from source with the following commands:

```bash
python -m unittest discover -s tests -v
python tools/gdsim_cli.py make-samples --out samples/generated
python tools/gdsim_cli.py solve --gmd samples/generated/basic_cube_jump.gmd --out out/basic
python tools/gdsim_cli.py solve --gmd samples/generated/portal_mix.gmd --out out/portal_mix
python tools/gdsim_cli.py solve --gmd samples/generated/skip_route.gmd --out out/skip
python tools/gdsim_cli.py solve --gmd samples/generated/wave_intro.gmd --out out/wave_intro
```

Observed expectations:

- unit tests pass
- `basic_cube_jump` solves and replays
- `portal_mix` solves
- `wave_intro` solves
- `skip_route` finds multiple successful routes, including a route using an orb interaction signature distinct from the baseline route

The packaged skill was also smoke-tested with:

```bash
python scripts/gd_selftest.py
python scripts/gd_level_check.py --gmd /path/to/skip_route.gmd --out /tmp/out
```

The self-test completed successfully and the checker produced verified replay routes.
