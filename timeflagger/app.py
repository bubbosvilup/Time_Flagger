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
            tag = f"phase_{index}"
            self.canvas.create_rectangle(cursor, BAR_Y, cursor + width, BAR_Y + BAR_HEIGHT, fill=color, outline="", tags=(tag,))
            self.canvas.tag_bind(tag, "<Button-1>", lambda _event, selected=phase: self.show_phase_notes(selected))
            self.canvas.tag_bind(tag, "<Enter>", lambda _event: self.canvas.configure(cursor="hand2"))
            self.canvas.tag_bind(tag, "<Leave>", lambda _event: self.canvas.configure(cursor=""))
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
                    tags=(tag,),
                )
            if width >= 46:
                self.canvas.create_text(
                    cursor + width / 2,
                    BAR_Y + BAR_HEIGHT + 24,
                    text=f"{phase.minutes} min",
                    fill="#111111",
                    font=("Segoe UI", 12),
                    tags=(tag,),
                )
            cursor += width

    def show_phase_notes(self, phase: Phase) -> None:
        NotesViewer(self, phase)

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
        self.geometry("500x420")
        self.resizable(False, False)
        self.configure(bg="white")
        self.transient(parent)
        self.grab_set()
        self.on_save = on_save
        self.rows: list[dict[str, object]] = []

        header = ttk.Frame(self, padding=12)
        header.pack(fill="x")
        ttk.Label(header, text="Nome fase").grid(row=0, column=0, sticky="w", padx=(0, 12))
        ttk.Label(header, text="Minuti").grid(row=0, column=1, sticky="w")
        ttk.Label(header, text="Note").grid(row=0, column=2, sticky="w", padx=(12, 0))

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
            self.add_row(phase.name, phase.minutes, phase.notes)

        buttons = ttk.Frame(self, padding=12)
        buttons.pack(fill="x")
        ttk.Button(buttons, text="Aggiungi fase", command=lambda: self.add_row("", 5, "")).pack(side="left")
        ttk.Button(buttons, text="Salva", command=self.save).pack(side="right")
        ttk.Button(buttons, text="Annulla", command=self.destroy).pack(side="right", padx=8)

    def add_row(self, name: str, minutes: int, notes: str) -> None:
        row_index = len(self.rows)
        name_entry = ttk.Entry(self.rows_frame, width=28)
        name_entry.insert(0, name)
        name_entry.grid(row=row_index, column=0, padx=(0, 12), pady=4, sticky="ew")

        minutes_box = ttk.Spinbox(self.rows_frame, from_=1, to=60, width=6)
        minutes_box.set(str(minutes))
        minutes_box.grid(row=row_index, column=1, pady=4)

        remove_button = ttk.Button(self.rows_frame, text="Rimuovi", command=lambda: self.remove_row(name_entry, minutes_box, remove_button))
        remove_button.grid(row=row_index, column=3, padx=(8, 0), pady=4)

        notes_button = ttk.Button(self.rows_frame, text="Note", command=lambda: self.edit_notes(name_entry))
        notes_button.grid(row=row_index, column=2, padx=(12, 0), pady=4)

        self.rows.append({"name": name_entry, "minutes": minutes_box, "notes": notes, "notes_button": notes_button, "remove_button": remove_button})
        self.update_scroll_region()

    def remove_row(self, name_entry: ttk.Entry, minutes_box: ttk.Spinbox, button: ttk.Button) -> None:
        row = self.row_for(name_entry)
        self.rows = [candidate for candidate in self.rows if candidate["name"] is not name_entry]
        name_entry.destroy()
        minutes_box.destroy()
        if row is not None:
            row["notes_button"].destroy()
        button.destroy()
        self.update_scroll_region()

    def row_for(self, name_entry: ttk.Entry) -> dict[str, object] | None:
        for row in self.rows:
            if row["name"] is name_entry:
                return row
        return None

    def edit_notes(self, name_entry: ttk.Entry) -> None:
        row = self.row_for(name_entry)
        if row is None:
            return
        title = name_entry.get().strip() or "Fase senza nome"
        NoteEditor(self, title, str(row["notes"]), lambda notes: self.set_row_notes(row, notes))

    def set_row_notes(self, row: dict[str, object], notes: str) -> None:
        row["notes"] = notes

    def update_scroll_region(self, _event=None) -> None:
        self.rows_canvas.configure(scrollregion=self.rows_canvas.bbox("all"))

    def update_rows_width(self, event) -> None:
        self.rows_canvas.itemconfigure(self.rows_window, width=event.width)

    def save(self) -> None:
        phases: list[Phase] = []
        try:
            for row in self.rows:
                name_entry = row["name"]
                minutes_box = row["minutes"]
                phases.append(Phase(name_entry.get(), int(minutes_box.get()), str(row["notes"])))
            self.on_save(phases)
        except ValueError:
            messagebox.showerror("TimeFlagger", "Le durate devono essere numeri interi.", parent=self)
            return
        except PhaseValidationError as exc:
            messagebox.showerror("TimeFlagger", str(exc), parent=self)
            return
        self.destroy()


class NoteEditor(tk.Toplevel):
    def __init__(self, parent: tk.Toplevel, phase_name: str, notes: str, on_save) -> None:
        super().__init__(parent)
        self.title(f"Note - {phase_name}")
        self.geometry("520x360")
        self.resizable(False, False)
        self.configure(bg="white")
        self.transient(parent)
        self.grab_set()
        self.on_save = on_save

        ttk.Label(self, text=phase_name, font=("Segoe UI", 12, "bold")).pack(anchor="w", padx=12, pady=(12, 4))
        self.text = tk.Text(self, wrap="word", height=13, width=58, font=("Segoe UI", 10))
        self.text.pack(fill="both", expand=True, padx=12, pady=8)
        self.text.insert("1.0", notes)

        buttons = ttk.Frame(self, padding=12)
        buttons.pack(fill="x")
        ttk.Button(buttons, text="Salva note", command=self.save).pack(side="right")
        ttk.Button(buttons, text="Annulla", command=self.destroy).pack(side="right", padx=8)

    def save(self) -> None:
        self.on_save(self.text.get("1.0", "end-1c"))
        self.destroy()


class NotesViewer(tk.Toplevel):
    def __init__(self, parent: tk.Tk, phase: Phase) -> None:
        super().__init__(parent)
        self.title(f"{phase.name} - Note")
        self.geometry("520x340")
        self.resizable(False, False)
        self.configure(bg="white")
        self.transient(parent)

        ttk.Label(self, text=f"{phase.name} ({phase.minutes} min)", font=("Segoe UI", 13, "bold")).pack(anchor="w", padx=12, pady=(12, 4))
        text = tk.Text(self, wrap="word", height=12, width=58, font=("Segoe UI", 10))
        text.pack(fill="both", expand=True, padx=12, pady=8)
        text.insert("1.0", phase.notes.strip() or "Nessuna nota per questa fase.")
        text.configure(state="disabled")

        buttons = ttk.Frame(self, padding=12)
        buttons.pack(fill="x")
        ttk.Button(buttons, text="Chiudi", command=self.destroy).pack(side="right")


def main() -> None:
    app = TimeFlaggerApp()
    app.mainloop()
