#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from pathlib import Path
from collections import Counter
import sys

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from gdsim.gmd import load_gmd
from gdsim.physics import build_world, compatibility_report, result_to_report_dict, simulate_level, solve_level, write_solve_report
from gdsim.sample_levels import write_bundled_samples


def cmd_make_samples(args: argparse.Namespace) -> int:
    written = write_bundled_samples(args.out)
    print(json.dumps({"written": [str(p) for p in written]}, ensure_ascii=False))
    return 0


def cmd_inspect(args: argparse.Namespace) -> int:
    level = load_gmd(args.gmd)
    world = build_world(level)
    compat = compatibility_report(world)
    top_ids = Counter(obj.object_id for obj in level.objects).most_common(20)
    payload = {
        "name": level.name,
        "object_count": len(level.objects),
        "start_mode": int(level.start_mode),
        "start_mini": level.start_mini,
        "start_speed_key": level.start_speed_key,
        "compatibility": compat,
        "top_ids": top_ids,
    }
    out = json.dumps(payload, ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(out + "\n", encoding="utf-8")
    print(out)
    return 0


def cmd_simulate(args: argparse.Namespace) -> int:
    level = load_gmd(args.gmd)
    schedule = None
    if args.schedule:
        raw = json.loads(Path(args.schedule).read_text(encoding="utf-8"))
        schedule = [(float(item["t"]), bool(item["pressed"])) for item in raw]
    result = simulate_level(level, schedule=schedule)
    payload = {
        "success": result.success,
        "final_x": result.final_state.x,
        "final_t": result.final_state.t,
        "dead": result.final_state.dead,
        "won": result.final_state.won,
        "fail_reason": result.final_state.fail_reason,
        "interactions": [i.__dict__ for i in result.final_state.interactions],
        "compatibility": result.compatibility,
    }
    out = json.dumps(payload, ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(out + "\n", encoding="utf-8")
    print(out)
    return 0


def cmd_solve(args: argparse.Namespace) -> int:
    level = load_gmd(args.gmd)
    result = solve_level(level, beam_width=args.beam_width, decision_hz=args.decision_hz, max_solutions=args.max_solutions)
    if args.out:
        out_dir = Path(args.out)
        out_dir.mkdir(parents=True, exist_ok=True)
        write_solve_report(result, out_dir)
        (out_dir / "result.json").write_text(json.dumps(result_to_report_dict(result), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        (out_dir / "schedule.json").write_text(
            json.dumps([{"t": t, "pressed": p} for t, p in result.best_schedule], ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    print(json.dumps(result_to_report_dict(result), ensure_ascii=False, indent=2))
    return 0


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description="Geometry Dash analytical simulator and solver")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("make-samples", help="write bundled sample .gmd files")
    p.add_argument("--out", required=True)
    p.set_defaults(func=cmd_make_samples)

    p = sub.add_parser("inspect", help="inspect a .gmd file and report support coverage")
    p.add_argument("--gmd", required=True)
    p.add_argument("--out")
    p.set_defaults(func=cmd_inspect)

    p = sub.add_parser("simulate", help="simulate a level with an optional input schedule")
    p.add_argument("--gmd", required=True)
    p.add_argument("--schedule", help="json file with [{'t': seconds, 'pressed': bool}, ...]")
    p.add_argument("--out")
    p.set_defaults(func=cmd_simulate)

    p = sub.add_parser("solve", help="search for a feasible route")
    p.add_argument("--gmd", required=True)
    p.add_argument("--out")
    p.add_argument("--beam-width", type=int, default=160)
    p.add_argument("--decision-hz", type=float, default=30.0)
    p.add_argument("--max-solutions", type=int, default=4)
    p.set_defaults(func=cmd_solve)
    return ap


def main() -> int:
    ap = build_parser()
    args = ap.parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
