from __future__ import annotations

from dataclasses import dataclass
import json
import queue
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from pathlib import Path
from typing import Any

from gdsim.physics import result_to_report_dict
from .macro import MacroDocument, export_autohotkey_v2, load_macro_file, save_macro_file
from .renderer import WorldRenderer
from .services import LevelDocument, load_level_document, solve_document, write_reports
from .session import AppSession

FRAME_MS = 16
FRAME_SECONDS = FRAME_MS / 1000.0


@dataclass
class WorkerMessage:
    kind: str
    payload: Any


class GDSimDesktopApp(ttk.Frame):
    def __init__(self, master: tk.Tk, preload_gmd: str | None = None, preload_macro: str | None = None) -> None:
        super().__init__(master, padding=8)
        self.master = master
        self.document: LevelDocument | None = None
        self.session: AppSession | None = None
        self.last_solve = None
        self.current_schedule: list[tuple[float, bool]] = []
        self.current_schedule_label = ""
        self.loaded_macro: MacroDocument | None = None
        self.worker_queue: queue.Queue[WorkerMessage] = queue.Queue()
        self.worker_thread: threading.Thread | None = None
        self._last_finish_token: tuple[bool, bool, float] | None = None

        self._build_ui()
        self._bind_keys()
        self.pack(fill="both", expand=True)
        self.after(FRAME_MS, self._tick)
        self.after(120, self._poll_worker_queue)

        if preload_gmd:
            self.load_level(preload_gmd)
        if preload_macro:
            self.load_macro(preload_macro)

    def _build_ui(self) -> None:
        self.master.title("GD Sim Desktop")
        self.master.minsize(1200, 760)
        self.master.protocol("WM_DELETE_WINDOW", self.on_exit)

        toolbar = ttk.Frame(self)
        toolbar.pack(fill="x", pady=(0, 8))
        self._make_button(toolbar, "Открыть .gmd", self.open_level_dialog)
        self._make_button(toolbar, "Играть самому", self.start_manual)
        self._make_button(toolbar, "Стоп", self.stop_session)
        self._make_button(toolbar, "Сброс", self.reset_session)
        self._make_button(toolbar, "Найти путь", self.solve_current_level)
        self._make_button(toolbar, "Запустить лучший", self.replay_best_solution)
        self._make_button(toolbar, "Запустить выбранный", self.replay_selected_solution)
        self._make_button(toolbar, "Сохранить макрос", self.save_current_macro)
        self._make_button(toolbar, "Загрузить макрос", self.open_macro_dialog)
        self._make_button(toolbar, "Сохранить отчёт", self.export_reports_dialog)
        self._make_button(toolbar, "Выход", self.on_exit)

        options = ttk.Frame(self)
        options.pack(fill="x", pady=(0, 8))
        self.beam_width_var = tk.IntVar(value=220)
        self.decision_hz_var = tk.DoubleVar(value=30.0)
        self.max_solutions_var = tk.IntVar(value=4)
        self.auto_replay_var = tk.BooleanVar(value=True)
        ttk.Label(options, text="beam width").pack(side="left")
        ttk.Spinbox(options, from_=32, to=1000, increment=4, textvariable=self.beam_width_var, width=8).pack(side="left", padx=(4, 12))
        ttk.Label(options, text="decision hz").pack(side="left")
        ttk.Spinbox(options, from_=5, to=120, increment=1, textvariable=self.decision_hz_var, width=8).pack(side="left", padx=(4, 12))
        ttk.Label(options, text="solutions").pack(side="left")
        ttk.Spinbox(options, from_=1, to=12, increment=1, textvariable=self.max_solutions_var, width=8).pack(side="left", padx=(4, 12))
        ttk.Checkbutton(options, text="автозапуск лучшего маршрута после solve", variable=self.auto_replay_var).pack(side="left")

        paned = ttk.Panedwindow(self, orient="horizontal")
        paned.pack(fill="both", expand=True)

        left = ttk.Frame(paned)
        right = ttk.Frame(paned, width=360)
        paned.add(left, weight=4)
        paned.add(right, weight=2)

        self.canvas = tk.Canvas(left, background="#0f172a")
        self.canvas.pack(fill="both", expand=True)
        self.renderer = WorldRenderer(self.canvas)

        summary_card = ttk.LabelFrame(right, text="Текущий уровень")
        summary_card.pack(fill="x", pady=(0, 8))
        self.level_path_var = tk.StringVar(value="Файл не загружен")
        self.level_name_var = tk.StringVar(value="-")
        self.level_meta_var = tk.StringVar(value="-")
        self.compat_var = tk.StringVar(value="-")
        self.route_var = tk.StringVar(value="маршрут не выбран")
        for label, variable in (
            ("Путь", self.level_path_var),
            ("Имя", self.level_name_var),
            ("Сводка", self.level_meta_var),
            ("Совместимость", self.compat_var),
            ("Текущий маршрут", self.route_var),
        ):
            row = ttk.Frame(summary_card)
            row.pack(fill="x", padx=8, pady=4)
            ttk.Label(row, text=f"{label}: ", width=14).pack(side="left")
            ttk.Label(row, textvariable=variable, wraplength=250).pack(side="left", fill="x", expand=True)

        routes_frame = ttk.LabelFrame(right, text="Найденные маршруты")
        routes_frame.pack(fill="both", expand=False, pady=(0, 8))
        self.routes = ttk.Treeview(routes_frame, columns=("time", "interactions", "signature"), show="headings", height=7)
        self.routes.heading("time", text="Время")
        self.routes.heading("interactions", text="Контакты")
        self.routes.heading("signature", text="Signature")
        self.routes.column("time", width=80, stretch=False)
        self.routes.column("interactions", width=90, stretch=False)
        self.routes.column("signature", width=150, stretch=True)
        self.routes.pack(fill="both", expand=True, padx=6, pady=6)
        self.routes.bind("<<TreeviewSelect>>", self._on_route_selected)

        notebook = ttk.Notebook(right)
        notebook.pack(fill="both", expand=True)

        log_tab = ttk.Frame(notebook)
        compat_tab = ttk.Frame(notebook)
        macro_tab = ttk.Frame(notebook)
        notebook.add(log_tab, text="Лог")
        notebook.add(compat_tab, text="Совместимость")
        notebook.add(macro_tab, text="Макрос")

        self.log_text = tk.Text(log_tab, wrap="word", height=14)
        self.log_text.pack(fill="both", expand=True)
        self.log_text.configure(state="disabled")

        self.compat_text = tk.Text(compat_tab, wrap="word", height=14)
        self.compat_text.pack(fill="both", expand=True)
        self.compat_text.configure(state="disabled")

        self.macro_text = tk.Text(macro_tab, wrap="word", height=14)
        self.macro_text.pack(fill="both", expand=True)
        self.macro_text.configure(state="disabled")

        help_bar = ttk.Label(self, text="Управление: Space или левая кнопка мыши — удержание ввода. R — сброс. Esc — стоп.")
        help_bar.pack(fill="x", pady=(8, 0))

    def _make_button(self, parent: ttk.Frame, text: str, command) -> None:
        ttk.Button(parent, text=text, command=command).pack(side="left", padx=(0, 6))

    def _bind_keys(self) -> None:
        self.master.bind("<space>", lambda _e: self._set_manual_pressed(True))
        self.master.bind("<KeyRelease-space>", lambda _e: self._set_manual_pressed(False))
        self.master.bind("<Escape>", lambda _e: self.stop_session())
        self.master.bind("<r>", lambda _e: self.reset_session())
        self.master.bind("<Control-o>", lambda _e: self.open_level_dialog())
        self.master.bind("<Control-s>", lambda _e: self.save_current_macro())
        self.canvas.bind("<ButtonPress-1>", lambda _e: self._set_manual_pressed(True))
        self.canvas.bind("<ButtonRelease-1>", lambda _e: self._set_manual_pressed(False))

    def log(self, message: str) -> None:
        self.log_text.configure(state="normal")
        self.log_text.insert("end", message.rstrip() + "\n")
        self.log_text.see("end")
        self.log_text.configure(state="disabled")

    def _set_text_widget(self, widget: tk.Text, text: str) -> None:
        widget.configure(state="normal")
        widget.delete("1.0", "end")
        widget.insert("1.0", text)
        widget.configure(state="disabled")

    def open_level_dialog(self) -> None:
        path = filedialog.askopenfilename(title="Открыть Geometry Dash level (.gmd)", filetypes=[("Geometry Dash levels", "*.gmd"), ("All files", "*.*")])
        if path:
            self.load_level(path)

    def load_level(self, path: str) -> None:
        try:
            doc = load_level_document(path)
        except Exception as exc:
            messagebox.showerror("Ошибка загрузки", str(exc))
            self.log(f"Не удалось загрузить уровень: {exc}")
            return
        self.document = doc
        self.session = AppSession(doc.level)
        self.last_solve = None
        self.current_schedule = []
        self.current_schedule_label = ""
        self.loaded_macro = None
        self.level_path_var.set(str(doc.path))
        self.level_name_var.set(doc.level.name)
        self.level_meta_var.set(f"objects={len(doc.level.objects)} | start mode={int(doc.level.start_mode)} | speed={doc.level.start_speed_key}")
        comp = doc.compatibility
        self.compat_var.set(f"supported {comp['supported_objects']}/{comp['total_objects']} | gameplay {comp['physics_relevant_supported_ratio']:.1%}")
        self._set_text_widget(self.compat_text, json.dumps(comp, ensure_ascii=False, indent=2))
        self._set_text_widget(self.macro_text, "Макрос пока не загружен")
        self._clear_routes()
        self._update_route_label()
        self.log(f"Загружен уровень: {doc.level.name} ({doc.path.name})")

    def _clear_routes(self) -> None:
        for item in self.routes.get_children():
            self.routes.delete(item)

    def start_manual(self) -> None:
        if not self.session:
            messagebox.showinfo("Нужен уровень", "Сначала загрузите .gmd файл")
            return
        self.session.begin_manual()
        self.current_schedule = []
        self.current_schedule_label = "ручная сессия"
        self._update_route_label()
        self.log("Запущена ручная игра. Удерживайте Space или левую кнопку мыши.")

    def stop_session(self) -> None:
        if self.session:
            self.session.stop()
            self.log("Сессия остановлена")

    def reset_session(self) -> None:
        if not self.session:
            return
        self.session.reset()
        self.log("Сессия сброшена")

    def solve_current_level(self) -> None:
        if not self.document:
            messagebox.showinfo("Нужен уровень", "Сначала загрузите .gmd файл")
            return
        if self.worker_thread and self.worker_thread.is_alive():
            messagebox.showinfo("Поиск уже запущен", "Подождите завершения текущего solve")
            return
        beam_width = max(8, int(self.beam_width_var.get()))
        decision_hz = float(self.decision_hz_var.get())
        max_solutions = max(1, int(self.max_solutions_var.get()))
        self.log(f"Запуск поиска пути: beam={beam_width}, hz={decision_hz:.1f}, solutions={max_solutions}")

        def worker() -> None:
            try:
                result = solve_document(self.document, beam_width=beam_width, decision_hz=decision_hz, max_solutions=max_solutions)
                self.worker_queue.put(WorkerMessage("solve_done", result))
            except Exception as exc:
                self.worker_queue.put(WorkerMessage("solve_error", exc))

        self.worker_thread = threading.Thread(target=worker, name="solve-worker", daemon=True)
        self.worker_thread.start()

    def replay_best_solution(self) -> None:
        if self.last_solve and self.last_solve.best_schedule:
            self._start_replay_schedule(self.last_solve.best_schedule, "лучший найденный маршрут")
            return
        if self.current_schedule:
            self._start_replay_schedule(self.current_schedule, self.current_schedule_label or "текущий маршрут")
            return
        messagebox.showinfo("Нет маршрута", "Сначала найдите путь или загрузите макрос")

    def replay_selected_solution(self) -> None:
        item = self._selected_route_item()
        if not item:
            self.replay_best_solution()
            return
        idx = int(item) - 1
        state, schedule = self.last_solve.solutions[idx]
        self._start_replay_schedule(schedule, f"маршрут #{idx + 1}")

    def _start_replay_schedule(self, schedule: list[tuple[float, bool]], label: str) -> None:
        if not self.session:
            return
        self.session.begin_replay(schedule)
        self.current_schedule = list(schedule)
        self.current_schedule_label = label
        self._update_route_label()
        self.log(f"Запущен replay: {label} ({len(schedule)} событий)")

    def _selected_route_item(self) -> str | None:
        selection = self.routes.selection()
        return selection[0] if selection else None

    def _on_route_selected(self, _event=None) -> None:
        item = self._selected_route_item()
        if not item or not self.last_solve:
            return
        idx = int(item) - 1
        state, schedule = self.last_solve.solutions[idx]
        self.current_schedule = list(schedule)
        self.current_schedule_label = f"маршрут #{idx + 1}"
        self._update_route_label()
        self.log(f"Выбран маршрут #{idx + 1}: time={state.t:.3f}s, interactions={len(state.interactions)}")

    def _update_route_label(self) -> None:
        if self.current_schedule:
            self.route_var.set(f"{self.current_schedule_label or 'маршрут'} | событий={len(self.current_schedule)}")
        else:
            self.route_var.set("маршрут не выбран")

    def save_current_macro(self) -> None:
        if not self.document:
            messagebox.showinfo("Нужен уровень", "Сначала загрузите уровень")
            return
        schedule = self._current_schedule_for_export()
        if not schedule:
            messagebox.showinfo("Нет макроса", "Сначала сыграйте уровень, найдите путь или загрузите макрос")
            return
        default_name = f"{self.document.level.name}.gdsmacro.json"
        path = filedialog.asksaveasfilename(
            title="Сохранить макрос",
            defaultextension=".json",
            initialfile=default_name,
            filetypes=[("GD Sim JSON macro", "*.json"), ("AutoHotkey v2 script", "*.ahk"), ("All files", "*.*")],
        )
        if not path:
            return
        metadata = {
            "source": self.current_schedule_label,
            "schedule_event_count": len(schedule),
        }
        if self.last_solve:
            metadata["solve_summary"] = result_to_report_dict(self.last_solve)
        macro = MacroDocument(
            level_name=self.document.level.name,
            source_gmd=str(self.document.path),
            name=Path(path).stem,
            notes="Route macro for simulator replay. It replays presses inside GD Sim Desktop.",
            metadata=metadata,
            schedule=schedule,
        )
        suffix = Path(path).suffix.lower()
        if suffix == ".ahk":
            export_autohotkey_v2(path, macro)
            preview = {
                "path": path,
                "format": "autohotkey-v2",
                **metadata,
                "schedule": [{"t": t, "pressed": p} for t, p in schedule],
            }
            self.log(f"AutoHotkey-макрос сохранён: {path}")
        else:
            save_macro_file(path, macro)
            self.loaded_macro = macro
            preview = {
                "path": path,
                "format": "gdsim-macro",
                **metadata,
                "schedule": [{"t": t, "pressed": p} for t, p in schedule],
            }
            self.log(f"JSON-макрос сохранён: {path}")
        self._set_text_widget(self.macro_text, json.dumps(preview, ensure_ascii=False, indent=2))

    def open_macro_dialog(self) -> None:
        path = filedialog.askopenfilename(title="Открыть макрос", filetypes=[("GD Sim macro", "*.json"), ("All files", "*.*")])
        if path:
            self.load_macro(path)

    def load_macro(self, path: str) -> None:
        try:
            macro = load_macro_file(path)
        except Exception as exc:
            messagebox.showerror("Ошибка загрузки макроса", str(exc))
            self.log(f"Не удалось загрузить макрос: {exc}")
            return
        self.loaded_macro = macro
        self.current_schedule = list(macro.schedule)
        self.current_schedule_label = macro.display_name
        self._update_route_label()
        self._set_text_widget(self.macro_text, json.dumps({
            "name": macro.display_name,
            "level_name": macro.level_name,
            "source_gmd": macro.source_gmd,
            "notes": macro.notes,
            "metadata": macro.metadata,
            "schedule": [{"t": t, "pressed": p} for t, p in macro.schedule],
        }, ensure_ascii=False, indent=2))
        self.log(f"Загружен макрос: {Path(path).name}")
        if self.document and macro.level_name != self.document.level.name:
            self.log(f"Предупреждение: макрос создан для уровня '{macro.level_name}', а загружен '{self.document.level.name}'")

    def _current_schedule_for_export(self) -> list[tuple[float, bool]]:
        if self.session and self.session.mode == "manual" and self.session.recorded_schedule:
            return list(self.session.recorded_schedule)
        if self.session and self.session.mode == "finished" and self.session.recorded_schedule:
            return list(self.session.recorded_schedule)
        if self.current_schedule:
            return list(self.current_schedule)
        return []

    def export_reports_dialog(self) -> None:
        if not self.document or not self.last_solve:
            messagebox.showinfo("Нет solve-отчёта", "Сначала найдите путь")
            return
        out_dir = filedialog.askdirectory(title="Папка для отчётов")
        if not out_dir:
            return
        paths = write_reports(self.document, self.last_solve, out_dir)
        self.log(f"Отчёты сохранены: {paths['report_md']}, {paths['report_json']}, {paths['schedule_json']}")

    def _poll_worker_queue(self) -> None:
        while True:
            try:
                message = self.worker_queue.get_nowait()
            except queue.Empty:
                break
            if message.kind == "solve_error":
                exc = message.payload
                self.log(f"Ошибка solve: {exc}")
                messagebox.showerror("Ошибка solve", str(exc))
            elif message.kind == "solve_done":
                self._handle_solve_result(message.payload)
        self.after(120, self._poll_worker_queue)

    def _handle_solve_result(self, result) -> None:
        self.last_solve = result
        payload = result_to_report_dict(result)
        self._set_text_widget(self.compat_text, json.dumps(payload["compatibility"], ensure_ascii=False, indent=2))
        self._clear_routes()
        for idx, (state, schedule) in enumerate(result.solutions, start=1):
            signature = [inter.object_index for inter in state.interactions if inter.kind in {"orb", "pad", "portal"}]
            self.routes.insert("", "end", iid=str(idx), values=(f"{state.t:.3f}s", len(state.interactions), str(signature)))
        self.log(
            f"Solve завершён: success={result.success}, routes={len(result.solutions)}, skip_like={payload['skip_summary']['skip_like_alternatives']}"
        )
        if result.best_schedule:
            self.current_schedule = list(result.best_schedule)
            self.current_schedule_label = "лучший найденный маршрут"
            self._update_route_label()
            if self.auto_replay_var.get():
                self._start_replay_schedule(result.best_schedule, self.current_schedule_label)
        else:
            self.log("Успешный маршрут не найден; можно пробовать другие beam/decision параметры")

    def _tick(self) -> None:
        if self.session:
            if self.session.is_running:
                sim_steps = max(1, int(round(FRAME_SECONDS / (1.0 / 240.0))))
                self.session.step_steps(sim_steps)
            self.renderer.draw(self.session)
            finish_token = (self.session.state.won, self.session.state.dead, round(self.session.state.t, 4))
            if self.session.is_finished and finish_token != self._last_finish_token:
                self._last_finish_token = finish_token
                if self.session.state.won:
                    self.log(f"Сессия завершена успешно за {self.session.state.t:.3f}s")
                    if self.session.recorded_schedule:
                        self.current_schedule = list(self.session.recorded_schedule)
                        self.current_schedule_label = "ручной маршрут"
                        self._update_route_label()
                else:
                    self.log(f"Сессия завершена неудачей: {self.session.state.fail_reason}")
            elif not self.session.is_finished:
                self._last_finish_token = None
        self.after(FRAME_MS, self._tick)

    def _set_manual_pressed(self, pressed: bool) -> None:
        if self.session:
            self.session.set_manual_pressed(pressed)

    def on_exit(self) -> None:
        self.master.destroy()
