# Public source provenance

This project intentionally separates:

- **documented values** from public sources
- **calibrated heuristics** used where public sources do not expose full engine internals

## Documented values used directly

- mode enum keys and start-speed keys
- horizontal speeds
- object-string format and plist level encoding (`k4`)
- common gameplay object IDs for portals, pads, orbs
- cube / UFO / robot jump characteristics
- wave slope angles
- pad and orb launch heights for multiple forms
- platform collision semantics such as underside behavior and wave/platform death

## Calibrated heuristics

These parts are intentionally marked approximate in code and reports:

- exact ship / swing continuous acceleration curves
- full ball parity and some spider edge cases
- unsupported or partially documented 2.2 gameplay objects and trigger interactions
- exact teleport portal semantics in arbitrary community levels
- full collision parity for every decorative block family and slope variant

The solver surfaces unsupported gameplay IDs in its compatibility report instead of silently treating them as solved.
