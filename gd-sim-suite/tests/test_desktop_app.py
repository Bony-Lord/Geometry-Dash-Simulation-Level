from __future__ import annotations

from pathlib import Path
import tempfile
import unittest

from gdsim.gmd import load_gmd, save_gmd
from gdsim.physics import simulate_level, solve_level
from gdsim.sample_levels import basic_cube_jump, skip_route
from gdsim_app.macro import MacroDocument, export_autohotkey_v2, load_macro_file, save_macro_file
from gdsim_app.session import AppSession


class DesktopAppTests(unittest.TestCase):
    def test_macro_roundtrip_and_replay(self) -> None:
        level = skip_route()
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            level_path = td_path / 'skip_route.gmd'
            save_gmd(level, level_path)
            loaded = load_gmd(level_path)
            solve = solve_level(loaded, beam_width=220, decision_hz=30.0, max_solutions=4)
            self.assertTrue(solve.success)
            macro_path = td_path / 'skip_route.gdsmacro.json'
            save_macro_file(
                macro_path,
                MacroDocument(
                    level_name=loaded.name,
                    source_gmd=str(level_path),
                    name='skip-route-best',
                    schedule=solve.best_schedule,
                    metadata={'test': True},
                ),
            )
            macro = load_macro_file(macro_path)
            self.assertEqual(macro.level_name, loaded.name)
            self.assertEqual(macro.schedule, solve.best_schedule)
            replay = simulate_level(loaded, schedule=macro.schedule)
            self.assertTrue(replay.success, msg=replay.final_state.fail_reason)

    def test_autohotkey_export(self) -> None:
        macro = MacroDocument(
            level_name='demo',
            name='demo-route',
            schedule=[(0.0, True), (0.125, False), (0.250, True)],
        )
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / 'demo.ahk'
            export_autohotkey_v2(path, macro)
            text = path.read_text(encoding='utf-8')
        self.assertIn('#Requires AutoHotkey v2.0', text)
        self.assertIn('F1::', text)
        self.assertIn('Send("{Space down}")', text)
        self.assertIn('Send("{Space up}")', text)

    def test_session_replay(self) -> None:
        level = basic_cube_jump()
        solve = solve_level(level, beam_width=120, decision_hz=30.0, max_solutions=2)
        self.assertTrue(solve.success)
        session = AppSession(level)
        session.begin_replay(solve.best_schedule)
        for _ in range(4000):
            if session.is_finished:
                break
            session.step_steps(1)
        self.assertTrue(session.state.won, msg=session.state.fail_reason)


if __name__ == '__main__':
    unittest.main()
