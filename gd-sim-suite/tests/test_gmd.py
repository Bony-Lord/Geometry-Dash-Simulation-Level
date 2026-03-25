from __future__ import annotations

import tempfile
from pathlib import Path
import unittest

from gdsim.constants import CUBE_TAP_HEIGHT, SPEED_TPS, WAVE_SLOPE, MINI_WAVE_SLOPE
from gdsim.gmd import load_gmd, save_gmd
from gdsim.physics import simulate_level, solve_level, summarize_skips
from gdsim.sample_levels import basic_cube_jump, portal_mix, skip_route


class GDSimTests(unittest.TestCase):
    def test_constants(self) -> None:
        self.assertAlmostEqual(SPEED_TPS[0], 10.386, places=3)
        self.assertAlmostEqual(SPEED_TPS[4], 19.2, places=3)
        self.assertAlmostEqual(WAVE_SLOPE, 1.0, places=6)
        self.assertAlmostEqual(MINI_WAVE_SLOPE, 2.0, places=6)
        self.assertAlmostEqual(CUBE_TAP_HEIGHT, 2.1333, places=4)

    def test_roundtrip_gmd(self) -> None:
        level = portal_mix()
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "portal_mix.gmd"
            save_gmd(level, path)
            loaded = load_gmd(path)
        self.assertEqual(loaded.name, level.name)
        self.assertEqual(len(loaded.objects), len(level.objects))
        self.assertEqual(int(loaded.start_mode), int(level.start_mode))
        self.assertEqual(loaded.start_speed_key, level.start_speed_key)
        self.assertEqual([o.object_id for o in loaded.objects], [o.object_id for o in level.objects])

    def test_basic_solver_and_replay(self) -> None:
        level = basic_cube_jump()
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "basic.gmd"
            save_gmd(level, path)
            loaded = load_gmd(path)
            solve = solve_level(loaded, beam_width=120, decision_hz=30.0, max_solutions=2)
            self.assertTrue(solve.success, msg=f"solve failed: best={solve.best_state}")
            replay = simulate_level(loaded, schedule=solve.best_schedule)
            self.assertTrue(replay.success, msg=f"replay failed: {replay.final_state.fail_reason}")

    def test_skip_detection(self) -> None:
        level = skip_route()
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "skip.gmd"
            save_gmd(level, path)
            loaded = load_gmd(path)
            result = solve_level(loaded, beam_width=220, decision_hz=30.0, max_solutions=4)
            self.assertTrue(result.success, msg=f"solve failed: best={result.best_state}")
            skip = summarize_skips(result)
            self.assertTrue(skip["skip_like_alternatives"], msg=skip)
            self.assertGreaterEqual(skip["distinct_solution_count"], 2)


if __name__ == "__main__":
    unittest.main()
