from __future__ import annotations

import sys
import time
import tkinter as tk
from tkinter import messagebox, ttk

from .core import SESSION_SECONDS, Phase, PhaseValidationError, SessionTimer, validate_phases


WINDOW_WIDTH = 820
WINDOW_HEIGHT = 500
CANVAS_WIDTH = 820
CANVAS_HEIGHT = 430
BAR_X = 30
BAR_Y = 250
BAR_WIDTH = 760
BAR_HEIGHT = 46
MARKER_TOP = 112
MARKER_BOTTOM = BAR_Y - 12
COLORS = ["#25b84d", "#a00020", "#ffd129", "#4656d9", "#ff8a3d", "#12a7a7", "#8a58d6"]


class TimeFlaggerApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("TimeFlagger")
        self.geometry(f"{WINDOW_WIDTH}x{WINDOW_HEIGHT}")
        self.resizable(False, False)
        self.configure(bg="white")

        self.phases = [
            Phase("FASE 1", 20),
            Phase("FASE 2", 10),
            Phase("FASE 3", 15),
            Phase("FASE 4", 15),
        ]
        self.timer = SessionTimer(self.phases)
        self.started_at = 0.0
        self.paused_at = 0.0
        self.accumulated_pause = 0.0

        self.canvas = tk.Canvas(self, width=CANVAS_WIDTH, height=CANVAS_HEIGHT, bg="white", highlightthickness=0)
        self.canvas.pack()

        controls = tk.Frame(self, bg="white")
        controls.pack(fill="x")

        self.start_button = tk.Button(controls, text="START", width=14, height=2, command=self.start)
        self.start_button.pack(side="left", padx=(145, 36), pady=8)

        self.stop_button = tk.Button(controls, text="STOP", width=12, height=2, command=self.stop)
        self.stop_button.pack(side="left", padx=18, pady=8)

        self.pause_button = tk.Button(controls, text="PAUSE", width=12, height=2, command=self.toggle_pause)
        self.pause_button.pack(side="left", padx=36, pady=8)

        self.after_id: str | None = None
        self.draw()

    def draw(self) -> None:
        self.canvas.delete("all")
        self.canvas.create_rectangle(2, 2, CANVAS_WIDTH - 2, CANVAS_HEIGHT - 2, outline="#111111", width=3)
        self.canvas.create_text(CANVAS_WIDTH - 22, 18, text="x", fill="#a00020", font=("Segoe UI", 22, "bold"), tags=("close",))
        self.canvas.tag_bind("close", "<Button-1>", lambda _event: self.destroy())
        self.canvas.create_text(700, 70, text="EDIT", fill="#111111", font=("Segoe UI", 16), tags=("edit",))
        self.canvas.tag_bind("edit", "<Button-1>", lambda _event: self.open_editor())

        marker_x = self.marker_x()
        self.canvas.create_text(marker_x - 58, 86, text="current time", fill="#111111", font=("Segoe UI", 15))
        self.canvas.create_line(marker_x, MARKER_TOP, marker_x, MARKER_BOTTOM, fill="#111111", width=8)
        self.canvas.create_polygon(marker_x + 3, MARKER_TOP + 4, marker_x + 58, MARKER_TOP + 19, marker_x + 3, MARKER_TOP + 34, fill="", outline="#111111", width=4)

        self.draw_timeline()

        elapsed_minutes = self.timer.elapsed_seconds // 60
        elapsed_seconds = self.timer.elapsed_seconds % 60
        active = "complete" if self.timer.complete else self.timer.phase_at().name
        self.canvas.create_text(
            CANVAS_WIDTH // 2,
            34,
            text=f"{elapsed_minutes:02d}:{elapsed_seconds:02d} / 60:00   {active}",
            fill="#222222",
            font=("Segoe UI", 15, "bold"),
        )

    def draw_timeline(self) -> None:
        self.canvas.create_rectangle(BAR_X, BAR_Y, BAR_X + BAR_WIDTH, BAR_Y + BAR_HEIGHT, outline="#111111", width=3)
        cursor = BAR_X
        for index, phase in enumerate(self.phases):
            width = BAR_WIDTH * phase.minutes / 60
            color = COLORS[index % len(COLORS)]
            self.canvas.create_rectangle(cursor, BAR_Y, cursor + width, BAR_Y + BAR_HEIGHT, fill=color, outline="")
            if width >= 78:
                label = phase.name
            elif width >= 30:
                label = str(index + 1)
            else:
                label = ""
            if label:
                self.canvas.create_text(
                    cursor + width / 2,
                    BAR_Y + BAR_HEIGHT / 2,
                    text=label,
                    fill="#111111",
                    font=("Segoe UI", 13, "bold"),
                    width=max(24, width - 8),
                )
            if width >= 46:
                self.canvas.create_text(
                    cursor + width / 2,
                    BAR_Y + BAR_HEIGHT + 24,
                    text=f"{phase.minutes} min",
                    fill="#111111",
                    font=("Segoe UI", 12),
                )
            cursor += width

    def marker_x(self) -> float:
        return BAR_X + (BAR_WIDTH * self.timer.elapsed_seconds / SESSION_SECONDS)

    def start(self) -> None:
        self.timer = SessionTimer(self.phases)
        self.timer.start()
        self.started_at = time.monotonic()
        self.paused_at = 0.0
        self.accumulated_pause = 0.0
        self.pause_button.configure(text="PAUSE")
        self.schedule_tick()

    def stop(self) -> None:
        self.cancel_tick()
        self.timer.stop()
        self.pause_button.configure(text="PAUSE")
        self.draw()

    def toggle_pause(self) -> None:
        if not self.timer.running and not self.timer.paused:
            return
        if self.timer.paused:
            self.accumulated_pause += time.monotonic() - self.paused_at
            self.timer.resume()
            self.pause_button.configure(text="PAUSE")
            self.schedule_tick()
        else:
            self.timer.pause()
            self.paused_at = time.monotonic()
            self.pause_button.configure(text="RESUME")
            self.cancel_tick()
        self.draw()

    def schedule_tick(self) -> None:
        self.cancel_tick()
        self.after_id = self.after(250, self.on_tick)

    def cancel_tick(self) -> None:
        if self.after_id is not None:
            self.after_cancel(self.after_id)
            self.after_id = None

    def on_tick(self) -> None:
        elapsed = int(time.monotonic() - self.started_at - self.accumulated_pause)
        alerts = self.timer.tick(elapsed)
        self.draw()
        for phase in alerts:
            self.alert_phase_finished(phase)
        if self.timer.running:
            self.schedule_tick()
        else:
            self.after_id = None

    def alert_phase_finished(self, phase: Phase) -> None:
        self.play_sound()
        next_phase = self.timer.next_phase_after(phase)
        if next_phase is None:
            message = f"{phase.name} finita.\nSessione da 60 minuti completata."
        else:
            message = f"{phase.name} finita.\nProssima fase: {next_phase.name} ({next_phase.minutes} min)."
        messagebox.showinfo("TimeFlagger", message, parent=self)

    def play_sound(self) -> None:
        if sys.platform.startswith("win"):
            try:
                import winsound

                winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
                return
            except Exception:
                pass
        self.bell()

    def open_editor(self) -> None:
        if self.timer.running:
            messagebox.showwarning("TimeFlagger", "Ferma la sessione prima di modificare le fasi.", parent=self)
            return
        PhaseEditor(self, self.phases, self.set_phases)

    def set_phases(self, phases: list[Phase]) -> None:
        self.phases = validate_phases(phases)
        self.timer = SessionTimer(self.phases)
        self.draw()


class PhaseEditor(tk.Toplevel):
    def __init__(self, parent: TimeFlaggerApp, phases: list[Phase], on_save) -> None:
        super().__init__(parent)
        self.title("Edit phases")
        self.geometry("420x420")
        self.resizable(False, False)
        self.configure(bg="white")
        self.transient(parent)
        self.grab_set()
        self.on_save = on_save
        self.rows: list[tuple[ttk.Entry, ttk.Spinbox]] = []

        header = ttk.Frame(self, padding=12)
        header.pack(fill="x")
        ttk.Label(header, text="Nome fase").grid(row=0, column=0, sticky="w", padx=(0, 12))
        ttk.Label(header, text="Minuti").grid(row=0, column=1, sticky="w")

        scroll_holder = ttk.Frame(self)
        scroll_holder.pack(fill="both", expand=True, padx=12)
        self.rows_canvas = tk.Canvas(scroll_holder, bg="white", highlightthickness=0)
        scrollbar = ttk.Scrollbar(scroll_holder, orient="vertical", command=self.rows_canvas.yview)
        self.rows_canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self.rows_canvas.pack(side="left", fill="both", expand=True)
        self.rows_frame = ttk.Frame(self.rows_canvas, padding=(0, 0, 0, 8))
        self.rows_window = self.rows_canvas.create_window((0, 0), window=self.rows_frame, anchor="nw")
        self.rows_frame.bind("<Configure>", self.update_scroll_region)
        self.rows_canvas.bind("<Configure>", self.update_rows_width)

        for phase in phases:
            self.add_row(phase.name, phase.minutes)

        buttons = ttk.Frame(self, padding=12)
        buttons.pack(fill="x")
        ttk.Button(buttons, text="Aggiungi fase", command=lambda: self.add_row("", 5)).pack(side="left")
        ttk.Button(buttons, text="Salva", command=self.save).pack(side="right")
        ttk.Button(buttons, text="Annulla", command=self.destroy).pack(side="right", padx=8)

    def add_row(self, name: str, minutes: int) -> None:
        row_index = len(self.rows)
        name_entry = ttk.Entry(self.rows_frame, width=28)
        name_entry.insert(0, name)
        name_entry.grid(row=row_index, column=0, padx=(0, 12), pady=4, sticky="ew")

        minutes_box = ttk.Spinbox(self.rows_frame, from_=1, to=60, width=6)
        minutes_box.set(str(minutes))
        minutes_box.grid(row=row_index, column=1, pady=4)

        remove_button = ttk.Button(self.rows_frame, text="Rimuovi", command=lambda: self.remove_row(name_entry, minutes_box, remove_button))
        remove_button.grid(row=row_index, column=2, padx=(12, 0), pady=4)

        self.rows.append((name_entry, minutes_box))
        self.update_scroll_region()

    def remove_row(self, name_entry: ttk.Entry, minutes_box: ttk.Spinbox, button: ttk.Button) -> None:
        self.rows = [(name, minutes) for name, minutes in self.rows if name is not name_entry]
        name_entry.destroy()
        minutes_box.destroy()
        button.destroy()
        self.update_scroll_region()

    def update_scroll_region(self, _event=None) -> None:
        self.rows_canvas.configure(scrollregion=self.rows_canvas.bbox("all"))

    def update_rows_width(self, event) -> None:
        self.rows_canvas.itemconfigure(self.rows_window, width=event.width)

    def save(self) -> None:
        phases: list[Phase] = []
        try:
            for name_entry, minutes_box in self.rows:
                phases.append(Phase(name_entry.get(), int(minutes_box.get())))
            self.on_save(phases)
        except ValueError:
            messagebox.showerror("TimeFlagger", "Le durate devono essere numeri interi.", parent=self)
            return
        except PhaseValidationError as exc:
            messagebox.showerror("TimeFlagger", str(exc), parent=self)
            return
        self.destroy()


def main() -> None:
    app = TimeFlaggerApp()
    app.mainloop()
