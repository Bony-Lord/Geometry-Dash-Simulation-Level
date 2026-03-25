from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from gdsim.gmd import Level, load_gmd
from gdsim.physics import World, build_world, compatibility_report, result_to_report_dict, simulate_level, solve_level, write_solve_report


@dataclass
class LevelDocument:
    path: Path
    level: Level
    world: World
    compatibility: dict[str, Any]



def load_level_document(path: str | Path) -> LevelDocument:
    resolved = Path(path).resolve()
    level = load_gmd(resolved)
    world = build_world(level)
    compatibility = compatibility_report(world)
    return LevelDocument(path=resolved, level=level, world=world, compatibility=compatibility)



def solve_document(doc: LevelDocument, beam_width: int, decision_hz: float, max_solutions: int):
    return solve_level(doc.level, beam_width=beam_width, decision_hz=decision_hz, max_solutions=max_solutions)



def replay_schedule(doc: LevelDocument, schedule: list[tuple[float, bool]]):
    return simulate_level(doc.level, schedule=schedule)



def write_reports(doc: LevelDocument, solve_result, out_dir: str | Path) -> dict[str, Path]:
    out_path = Path(out_dir)
    out_path.mkdir(parents=True, exist_ok=True)
    report_md = write_solve_report(solve_result, out_path)
    report_json = out_path / "result.json"
    schedule_json = out_path / "schedule.json"
    report_json.write_text(__import__("json").dumps(result_to_report_dict(solve_result), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    schedule_json.write_text(
        __import__("json").dumps([{"t": t, "pressed": p} for t, p in solve_result.best_schedule], ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return {"report_md": report_md, "report_json": report_json, "schedule_json": schedule_json}
