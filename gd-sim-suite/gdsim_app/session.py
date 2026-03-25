from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

from gdsim.constants import SIM_DT
from gdsim.gmd import Level
from gdsim.physics import World, build_world, compatibility_report, initial_state, step_state

SessionMode = Literal["idle", "manual", "replay", "finished"]


@dataclass
class AppSession:
    level: Level
    world: World = field(init=False)
    compatibility: dict[str, object] = field(init=False)
    state: object = field(init=False)
    mode: SessionMode = field(default="idle", init=False)
    manual_pressed: bool = field(default=False, init=False)
    replay_schedule: list[tuple[float, bool]] = field(default_factory=list, init=False)
    replay_index: int = field(default=0, init=False)
    replay_pressed: bool = field(default=False, init=False)
    recorded_schedule: list[tuple[float, bool]] = field(default_factory=list, init=False)
    active_schedule: list[tuple[float, bool]] = field(default_factory=list, init=False)
    last_finish_reason: str | None = field(default=None, init=False)

    def __post_init__(self) -> None:
        self.world = build_world(self.level)
        self.compatibility = compatibility_report(self.world)
        self.reset()

    def reset(self) -> None:
        self.state = initial_state(self.world)
        self.mode = "idle"
        self.manual_pressed = False
        self.replay_schedule = []
        self.replay_index = 0
        self.replay_pressed = False
        self.recorded_schedule = []
        self.active_schedule = []
        self.last_finish_reason = None

    def begin_manual(self) -> None:
        self.reset()
        self.mode = "manual"

    def begin_replay(self, schedule: list[tuple[float, bool]]) -> None:
        self.reset()
        self.mode = "replay"
        self.replay_schedule = sorted([(float(t), bool(p)) for t, p in schedule], key=lambda item: item[0])
        self.active_schedule = list(self.replay_schedule)

    def stop(self) -> None:
        self.mode = "idle"
        self.manual_pressed = False

    def set_manual_pressed(self, pressed: bool) -> None:
        pressed = bool(pressed)
        if self.mode != "manual":
            self.manual_pressed = pressed
            return
        if pressed != self.manual_pressed:
            self.manual_pressed = pressed
            self.recorded_schedule.append((self.state.t, pressed))
            self.active_schedule = list(self.recorded_schedule)

    def _schedule_pressed_for_replay(self) -> bool:
        while self.replay_index < len(self.replay_schedule) and self.replay_schedule[self.replay_index][0] <= self.state.t + 1e-12:
            self.replay_pressed = self.replay_schedule[self.replay_index][1]
            self.replay_index += 1
        return self.replay_pressed

    def step_steps(self, sim_steps: int) -> None:
        if self.mode not in {"manual", "replay"}:
            return
        for _ in range(max(1, sim_steps)):
            if self.mode == "manual":
                pressed = self.manual_pressed
            else:
                pressed = self._schedule_pressed_for_replay()
            step_state(self.world, self.state, pressed, dt=SIM_DT)
            if self.state.dead or self.state.won:
                if self.mode == "manual":
                    self.active_schedule = list(self.recorded_schedule)
                self.mode = "finished"
                self.last_finish_reason = self.state.fail_reason or ("level completed" if self.state.won else None)
                break

    def advance_seconds(self, seconds: float) -> None:
        steps = max(1, int(round(seconds / SIM_DT)))
        self.step_steps(steps)

    @property
    def is_running(self) -> bool:
        return self.mode in {"manual", "replay"}

    @property
    def is_finished(self) -> bool:
        return self.mode == "finished"
