from __future__ import annotations

import sys
import time
from pathlib import Path
import tkinter as tk
import tkinter.font as tkfont
from tkinter import filedialog, messagebox, ttk

from .core import (
    SESSION_SECONDS,
    Phase,
    PhaseValidationError,
    SessionTimer,
    phase_minutes_total,
    reorder_phase,
    validate_phases,
)
from .lesson_file import DEFAULT_LESSON_NAME, LESSON_EXTENSION, LessonFileError, load_lesson, save_lesson


WINDOW_WIDTH = 820
WINDOW_HEIGHT = 500
MIN_WINDOW_WIDTH = 660
MIN_WINDOW_HEIGHT = 460
CANVAS_WIDTH = 820
CANVAS_HEIGHT = 430
BAR_X = 30
BAR_Y = 250
BAR_WIDTH = 760
BAR_HEIGHT = 46
MARKER_TOP = 112
MARKER_BOTTOM = BAR_Y - 12
COLORS = ["#25b84d", "#a00020", "#ffd129", "#4656d9", "#ff8a3d", "#12a7a7", "#8a58d6"]
BG_COLOR = "#f4f7fb"
PANEL_COLOR = "#ffffff"
TEXT_COLOR = "#111827"
MUTED_TEXT_COLOR = "#64748b"
ACCENT_COLOR = "#2563eb"
SUCCESS_COLOR = "#16a34a"
WARNING_COLOR = "#d97706"
APP_VERSION = "2.1"
DEFAULT_NOTE_FONT_SIZE = 16
MIN_NOTE_FONT_SIZE = 12
MAX_NOTE_FONT_SIZE = 28
NOTE_FONT_STEP = 2


def clamp_note_font_size(size: int) -> int:
    return max(MIN_NOTE_FONT_SIZE, min(MAX_NOTE_FONT_SIZE, int(size)))


class TimeFlaggerApp(tk.Tk):
    def __init__(self, lesson_path: str | Path | None = None) -> None:
        super().__init__()
        self.lesson_path: Path | None = None
        self.lesson_name = DEFAULT_LESSON_NAME
        self.dirty = False
        self.title(f"TimeFlagger v{APP_VERSION}")
        self.geometry(f"{WINDOW_WIDTH}x{WINDOW_HEIGHT}")
        self.minsize(MIN_WINDOW_WIDTH, MIN_WINDOW_HEIGHT)
        self.resizable(True, True)
        self.configure(bg=BG_COLOR)
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.note_font_size = DEFAULT_NOTE_FONT_SIZE
        self.phase_hitboxes: list[tuple[float, float, int]] = []
        self.drag_phase_index: int | None = None
        self.drag_target_index: int | None = None
        self.dragging_phase = False
        self.drag_start_x = 0
        self.configure_style()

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

        self.create_menu()

        self.canvas = tk.Canvas(self, width=CANVAS_WIDTH, height=CANVAS_HEIGHT, bg=BG_COLOR, highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<Configure>", lambda _event: self.draw())
        self.canvas.bind("<B1-Motion>", self.drag_phase)
        self.canvas.bind("<ButtonRelease-1>", self.end_phase_drag)

        controls = tk.Frame(self, bg=BG_COLOR)
        controls.pack(fill="x", pady=(0, 10))

        self.start_button = tk.Button(
            controls,
            text="START",
            width=14,
            height=2,
            bg=SUCCESS_COLOR,
            fg="white",
            activebackground="#15803d",
            activeforeground="white",
            relief="flat",
            font=("Segoe UI", 10, "bold"),
            command=self.start,
        )
        self.start_button.pack(side="left", padx=(145, 24), pady=8)

        self.stop_button = tk.Button(
            controls,
            text="STOP",
            width=12,
            height=2,
            bg="#e5e7eb",
            fg=TEXT_COLOR,
            activebackground="#cbd5e1",
            relief="flat",
            font=("Segoe UI", 10, "bold"),
            command=self.stop,
        )
        self.stop_button.pack(side="left", padx=18, pady=8)

        self.pause_button = tk.Button(
            controls,
            text="PAUSE",
            width=12,
            height=2,
            bg=ACCENT_COLOR,
            fg="white",
            activebackground="#1d4ed8",
            activeforeground="white",
            relief="flat",
            font=("Segoe UI", 10, "bold"),
            command=self.toggle_pause,
        )
        self.pause_button.pack(side="left", padx=24, pady=8)

        self.after_id: str | None = None
        if lesson_path is not None:
            self.load_lesson_file(Path(lesson_path))
        self.update_title()
        self.draw()

    def configure_style(self) -> None:
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("TFrame", background=PANEL_COLOR)
        style.configure("TLabel", background=PANEL_COLOR, foreground="#1f2933", font=("Segoe UI", 10))
        style.configure("TButton", font=("Segoe UI", 10), padding=(10, 6))
        style.configure("Accent.TButton", font=("Segoe UI", 10, "bold"), padding=(12, 7))
        style.configure("Title.TLabel", background="white", foreground="#111827", font=("Segoe UI", 13, "bold"))
        style.configure("NoteTools.TLabel", background="white", foreground="#4b5563", font=("Segoe UI", 10, "bold"))

    def create_menu(self) -> None:
        menu = tk.Menu(self)
        file_menu = tk.Menu(menu, tearoff=False)
        file_menu.add_command(label="Nuova lezione predefinita", command=self.new_default_lesson)
        file_menu.add_command(label="Apri lezione...", command=self.open_lesson)
        file_menu.add_separator()
        file_menu.add_command(label="Salva", command=self.save_current_lesson)
        file_menu.add_command(label="Salva con nome / Esporta...", command=self.save_lesson_as)
        if sys.platform.startswith("win"):
            file_menu.add_separator()
            file_menu.add_command(label="Associa .tflesson a TimeFlagger", command=self.register_file_association)
        file_menu.add_separator()
        file_menu.add_command(label="Esci", command=self.close)
        menu.add_cascade(label="File", menu=file_menu)
        self.configure(menu=menu)

    def draw(self) -> None:
        canvas_width = max(self.canvas.winfo_width(), MIN_WINDOW_WIDTH)
        canvas_height = max(self.canvas.winfo_height(), CANVAS_HEIGHT)
        layout = self.timeline_layout(canvas_width, canvas_height)
        self.canvas.delete("all")
        self.canvas.create_rectangle(0, 0, canvas_width, canvas_height, fill=BG_COLOR, outline="")

        self.canvas.create_text(32, 32, text="TimeFlagger", fill=TEXT_COLOR, font=("Segoe UI", 24, "bold"), anchor="w")
        self.canvas.create_text(
            34,
            63,
            text="lezioni da 60 minuti, note leggibili e scaletta riordinabile",
            fill=MUTED_TEXT_COLOR,
            font=("Segoe UI", 10),
            anchor="w",
        )

        self.canvas.create_rectangle(canvas_width - 58, 18, canvas_width - 24, 52, fill="#fee2e2", outline="", tags=("close",))
        self.canvas.create_text(canvas_width - 41, 34, text="x", fill="#b91c1c", font=("Segoe UI", 17, "bold"), tags=("close",))
        self.canvas.tag_bind("close", "<Button-1>", lambda _event: self.close())

        self.canvas.create_rectangle(canvas_width - 148, 22, canvas_width - 76, 50, fill=ACCENT_COLOR, outline="", tags=("edit",))
        self.canvas.create_text(canvas_width - 112, 36, text="EDIT", fill="white", font=("Segoe UI", 10, "bold"), tags=("edit",))
        self.canvas.tag_bind("edit", "<Button-1>", lambda _event: self.open_editor())

        elapsed_minutes = self.timer.elapsed_seconds // 60
        elapsed_seconds = self.timer.elapsed_seconds % 60
        active = "COMPLETA" if self.timer.complete else self.timer.phase_at().name
        status_fill = "#dcfce7" if self.timer.running else "#e0f2fe"
        status_text = SUCCESS_COLOR if self.timer.running else "#0369a1"
        self.canvas.create_rectangle(32, 92, canvas_width - 32, 168, fill=PANEL_COLOR, outline="#dbe3ef", width=1)
        self.canvas.create_text(
            56,
            116,
            text=f"{elapsed_minutes:02d}:{elapsed_seconds:02d}",
            fill=TEXT_COLOR,
            font=("Segoe UI", 24, "bold"),
            anchor="w",
        )
        self.canvas.create_text(56, 145, text="su 60:00", fill=MUTED_TEXT_COLOR, font=("Segoe UI", 10), anchor="w")
        self.canvas.create_rectangle(canvas_width - 220, 112, canvas_width - 56, 146, fill=status_fill, outline="")
        self.canvas.create_text(
            canvas_width - 138,
            129,
            text=active,
            fill=status_text,
            font=("Segoe UI", 11, "bold"),
        )

        self.canvas.create_rectangle(32, 188, canvas_width - 32, canvas_height - 28, fill=PANEL_COLOR, outline="#dbe3ef", width=1)
        self.canvas.create_text(56, 216, text="Scaletta", fill=TEXT_COLOR, font=("Segoe UI", 16, "bold"), anchor="w")
        self.canvas.create_text(
            canvas_width - 56,
            218,
            text="trascina una sezione per cambiarne l'ordine",
            fill=MUTED_TEXT_COLOR,
            font=("Segoe UI", 10),
            anchor="e",
        )

        marker_x = self.marker_x(layout)
        self.canvas.create_text(marker_x, layout["marker_top"] - 22, text="ORA", fill=TEXT_COLOR, font=("Segoe UI", 10, "bold"))
        self.canvas.create_line(marker_x, layout["marker_top"], marker_x, layout["marker_bottom"], fill=TEXT_COLOR, width=4)
        self.canvas.create_polygon(
            marker_x - 9,
            layout["marker_top"],
            marker_x + 9,
            layout["marker_top"],
            marker_x,
            layout["marker_top"] + 13,
            fill=TEXT_COLOR,
            outline=TEXT_COLOR,
        )

        self.draw_timeline(layout)

    def timeline_layout(self, canvas_width: int, canvas_height: int) -> dict[str, float]:
        bar_x = max(24, canvas_width * 0.04)
        bar_width = max(420, canvas_width - bar_x * 2)
        bar_height = max(42, min(62, canvas_height * 0.11))
        bar_y = max(260, min(canvas_height - 120, canvas_height * 0.62))
        return {
            "bar_x": bar_x,
            "bar_y": bar_y,
            "bar_width": bar_width,
            "bar_height": bar_height,
            "marker_top": 238,
            "marker_bottom": bar_y - 14,
        }

    def draw_timeline(self, layout: dict[str, float]) -> None:
        bar_x = layout["bar_x"]
        bar_y = layout["bar_y"]
        bar_width = layout["bar_width"]
        bar_height = layout["bar_height"]
        self.phase_hitboxes = []
        self.canvas.create_rectangle(bar_x, bar_y, bar_x + bar_width, bar_y + bar_height, fill="#e2e8f0", outline="")
        cursor = bar_x
        for index, phase in enumerate(self.phases):
            width = bar_width * phase.minutes / 60
            color = COLORS[index % len(COLORS)]
            tag = f"phase_{index}"
            outline = TEXT_COLOR if self.drag_target_index == index else PANEL_COLOR
            outline_width = 3 if self.drag_target_index == index else 1
            y_offset = -8 if self.drag_phase_index == index and self.dragging_phase else 0
            self.canvas.create_rectangle(
                cursor,
                bar_y + y_offset,
                cursor + width,
                bar_y + bar_height + y_offset,
                fill=color,
                outline=outline,
                width=outline_width,
                tags=(tag,),
            )
            self.phase_hitboxes.append((cursor, cursor + width, index))
            self.canvas.tag_bind(tag, "<ButtonPress-1>", lambda event, selected=index: self.begin_phase_drag(event, selected))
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
                    bar_y + bar_height / 2 + y_offset,
                    text=label,
                    fill=TEXT_COLOR,
                    font=("Segoe UI", 13, "bold"),
                    width=max(24, width - 8),
                    tags=(tag,),
                )
            if width >= 46:
                self.canvas.create_text(
                    cursor + width / 2,
                    bar_y + bar_height + 26,
                    text=f"{phase.minutes} min",
                    fill=MUTED_TEXT_COLOR,
                    font=("Segoe UI", 12),
                    tags=(tag,),
                )
            cursor += width
        self.canvas.create_rectangle(bar_x, bar_y, bar_x + bar_width, bar_y + bar_height, outline="#cbd5e1", width=1)

    def begin_phase_drag(self, event, index: int) -> None:
        self.drag_phase_index = index
        self.drag_target_index = index
        self.dragging_phase = False
        self.drag_start_x = event.x

    def drag_phase(self, event) -> None:
        if self.drag_phase_index is None:
            return
        if self.timer.running:
            return
        if abs(event.x - self.drag_start_x) > 8:
            self.dragging_phase = True
            self.canvas.configure(cursor="fleur")
        target = self.phase_index_at_x(event.x)
        if target is not None and target != self.drag_target_index:
            self.drag_target_index = target
            self.draw()

    def end_phase_drag(self, event) -> None:
        if self.drag_phase_index is None:
            return
        selected_index = self.drag_phase_index
        target_index = self.phase_index_at_x(event.x)
        was_dragging = self.dragging_phase
        self.drag_phase_index = None
        self.drag_target_index = None
        self.dragging_phase = False
        if was_dragging:
            if self.timer.running:
                messagebox.showwarning("TimeFlagger", "Ferma la sessione prima di riordinare le fasi.", parent=self)
            elif target_index is not None and target_index != selected_index:
                self.phases = reorder_phase(self.phases, selected_index, target_index)
                self.timer = SessionTimer(self.phases)
                self.dirty = True
                self.update_title()
        else:
            self.show_phase_notes(self.phases[selected_index])
        self.canvas.configure(cursor="")
        self.draw()

    def phase_index_at_x(self, x_position: int) -> int | None:
        for start, end, index in self.phase_hitboxes:
            if start <= x_position <= end:
                return index
        if not self.phase_hitboxes:
            return None
        if x_position < self.phase_hitboxes[0][0]:
            return self.phase_hitboxes[0][2]
        if x_position > self.phase_hitboxes[-1][1]:
            return self.phase_hitboxes[-1][2]
        return None

    def show_phase_notes(self, phase: Phase) -> None:
        NotesViewer(self, phase)

    def marker_x(self, layout: dict[str, float]) -> float:
        return layout["bar_x"] + (layout["bar_width"] * self.timer.elapsed_seconds / SESSION_SECONDS)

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
        self.dirty = True
        self.update_title()
        self.draw()

    def update_title(self) -> None:
        name = self.lesson_path.stem if self.lesson_path else self.lesson_name
        dirty_mark = "*" if self.dirty else ""
        self.title(f"TimeFlagger v{APP_VERSION} - {name}{dirty_mark}")

    def block_file_change_while_running(self) -> bool:
        if self.timer.running:
            messagebox.showwarning("TimeFlagger", "Ferma la sessione prima di cambiare lezione.", parent=self)
            return True
        return False

    def new_default_lesson(self) -> None:
        if self.block_file_change_while_running() or not self.confirm_discard_unsaved():
            return
        self.phases = [
            Phase("FASE 1", 20),
            Phase("FASE 2", 10),
            Phase("FASE 3", 15),
            Phase("FASE 4", 15),
        ]
        self.lesson_path = None
        self.lesson_name = DEFAULT_LESSON_NAME
        self.timer = SessionTimer(self.phases)
        self.dirty = False
        self.update_title()
        self.draw()

    def open_lesson(self) -> None:
        if self.block_file_change_while_running() or not self.confirm_discard_unsaved():
            return
        selected = filedialog.askopenfilename(
            parent=self,
            title="Apri lezione",
            filetypes=[("TimeFlagger lessons", f"*{LESSON_EXTENSION}"), ("JSON files", "*.json"), ("All files", "*.*")],
        )
        if selected:
            self.load_lesson_file(Path(selected))

    def load_lesson_file(self, path: Path, show_errors: bool = True) -> None:
        try:
            lesson = load_lesson(path)
        except (LessonFileError, PhaseValidationError) as exc:
            if show_errors:
                messagebox.showerror("TimeFlagger", str(exc), parent=self)
            return
        self.phases = lesson.phases
        self.lesson_name = lesson.name
        self.lesson_path = path
        self.timer = SessionTimer(self.phases)
        self.dirty = False
        self.update_title()
        self.draw()

    def save_current_lesson(self) -> None:
        if self.lesson_path is None:
            self.save_lesson_as()
            return
        self.write_lesson(self.lesson_path)

    def save_lesson_as(self) -> None:
        selected = filedialog.asksaveasfilename(
            parent=self,
            title="Salva o esporta lezione",
            defaultextension=LESSON_EXTENSION,
            filetypes=[("TimeFlagger lessons", f"*{LESSON_EXTENSION}"), ("All files", "*.*")],
            initialfile=(self.lesson_path.name if self.lesson_path else "lezione.tflesson"),
        )
        if selected:
            self.write_lesson(Path(selected))

    def write_lesson(self, path: Path) -> None:
        try:
            saved_path = save_lesson(path, self.phases, self.lesson_name)
        except (OSError, PhaseValidationError) as exc:
            messagebox.showerror("TimeFlagger", str(exc), parent=self)
            return
        self.lesson_path = saved_path
        self.lesson_name = saved_path.stem
        self.dirty = False
        self.update_title()

    def confirm_discard_unsaved(self) -> bool:
        if not self.dirty:
            return True
        return messagebox.askyesno(
            "TimeFlagger",
            "Ci sono modifiche non salvate. Vuoi continuare senza salvarle?",
            parent=self,
        )

    def register_file_association(self) -> None:
        if not sys.platform.startswith("win"):
            return
        try:
            import winreg

            app_path = Path(sys.executable if getattr(sys, "frozen", False) else Path(sys.argv[0]).resolve())
            command = f'"{app_path}" "%1"'
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf"Software\Classes\{LESSON_EXTENSION}") as key:
                winreg.SetValueEx(key, "", 0, winreg.REG_SZ, "TimeFlagger.lesson")
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Classes\TimeFlagger.lesson") as key:
                winreg.SetValueEx(key, "", 0, winreg.REG_SZ, "TimeFlagger Lesson")
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Classes\TimeFlagger.lesson\shell\open\command") as key:
                winreg.SetValueEx(key, "", 0, winreg.REG_SZ, command)
        except OSError as exc:
            messagebox.showerror("TimeFlagger", f"Associazione non riuscita: {exc}", parent=self)
            return
        messagebox.showinfo("TimeFlagger", f"I file {LESSON_EXTENSION} ora si aprono con TimeFlagger.", parent=self)

    def close(self) -> None:
        if self.confirm_discard_unsaved():
            self.destroy()


class PhaseEditor(tk.Toplevel):
    def __init__(self, parent: TimeFlaggerApp, phases: list[Phase], on_save) -> None:
        super().__init__(parent)
        self.title("Edit phases")
        self.geometry("760x560")
        self.minsize(600, 420)
        self.resizable(True, True)
        self.configure(bg=BG_COLOR)
        self.transient(parent)
        self.grab_set()
        self.on_save = on_save
        self.rows: list[dict[str, object]] = []

        header = ttk.Frame(self, padding=(16, 16, 16, 10))
        header.pack(fill="x")
        ttk.Label(header, text="Modifica scaletta", style="Title.TLabel").pack(side="left")
        self.total_label = ttk.Label(header, text="", style="NoteTools.TLabel")
        self.total_label.pack(side="right")

        scroll_holder = ttk.Frame(self)
        scroll_holder.pack(fill="both", expand=True, padx=16, pady=(0, 8))
        self.rows_canvas = tk.Canvas(scroll_holder, bg=PANEL_COLOR, highlightthickness=0)
        scrollbar = ttk.Scrollbar(scroll_holder, orient="vertical", command=self.rows_canvas.yview)
        self.rows_canvas.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self.rows_canvas.pack(side="left", fill="both", expand=True)
        self.rows_frame = ttk.Frame(self.rows_canvas, padding=(0, 0, 0, 8))
        self.rows_window = self.rows_canvas.create_window((0, 0), window=self.rows_frame, anchor="nw")
        self.rows_frame.bind("<Configure>", self.update_scroll_region)
        self.rows_canvas.bind("<Configure>", self.update_rows_width)

        column_header = ttk.Frame(self.rows_frame, padding=(0, 0, 0, 6))
        column_header.grid(row=0, column=0, columnspan=4, sticky="ew")
        ttk.Label(column_header, text="Nome fase", style="NoteTools.TLabel", width=32).pack(side="left", padx=(0, 12))
        ttk.Label(column_header, text="Minuti", style="NoteTools.TLabel", width=8).pack(side="left")
        ttk.Label(column_header, text="Note", style="NoteTools.TLabel", width=8).pack(side="left", padx=(12, 0))

        for phase in phases:
            self.add_row(phase.name, phase.minutes, phase.notes)

        buttons = ttk.Frame(self, padding=(16, 4, 16, 16))
        buttons.pack(fill="x")
        ttk.Button(buttons, text="Aggiungi fase", command=lambda: self.add_row("", 5, "")).pack(side="left")
        ttk.Button(buttons, text="Salva", style="Accent.TButton", command=self.save).pack(side="right")
        ttk.Button(buttons, text="Annulla", command=self.destroy).pack(side="right", padx=8)
        self.update_total_label()

    def add_row(self, name: str, minutes: int, notes: str) -> None:
        row_index = len(self.rows) + 1
        name_entry = ttk.Entry(self.rows_frame, width=28)
        name_entry.insert(0, name)
        name_entry.grid(row=row_index, column=0, padx=(0, 12), pady=6, sticky="ew")

        minutes_box = ttk.Spinbox(self.rows_frame, from_=1, to=60, width=6, command=self.update_total_label)
        minutes_box.set(str(minutes))
        minutes_box.grid(row=row_index, column=1, pady=6)
        minutes_box.bind("<KeyRelease>", lambda _event: self.update_total_label())
        minutes_box.bind("<<Increment>>", lambda _event: self.update_total_label())
        minutes_box.bind("<<Decrement>>", lambda _event: self.update_total_label())

        remove_button = ttk.Button(self.rows_frame, text="Rimuovi", command=lambda: self.remove_row(name_entry, minutes_box, remove_button))
        remove_button.grid(row=row_index, column=3, padx=(8, 0), pady=6)

        notes_button = ttk.Button(self.rows_frame, text="Note", command=lambda: self.edit_notes(name_entry))
        notes_button.grid(row=row_index, column=2, padx=(12, 0), pady=6)

        self.rows.append({"name": name_entry, "minutes": minutes_box, "notes": notes, "notes_button": notes_button, "remove_button": remove_button})
        self.update_scroll_region()
        self.update_total_label()

    def remove_row(self, name_entry: ttk.Entry, minutes_box: ttk.Spinbox, button: ttk.Button) -> None:
        row = self.row_for(name_entry)
        self.rows = [candidate for candidate in self.rows if candidate["name"] is not name_entry]
        name_entry.destroy()
        minutes_box.destroy()
        if row is not None:
            row["notes_button"].destroy()
        button.destroy()
        self.update_scroll_region()
        self.update_total_label()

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

    def current_total_minutes(self) -> int | None:
        total = 0
        for row in self.rows:
            minutes_box = row["minutes"]
            try:
                total += int(minutes_box.get())
            except ValueError:
                return None
        return total

    def update_total_label(self) -> None:
        total = self.current_total_minutes()
        if total is None:
            self.total_label.configure(text="Minuti non validi", foreground="#b91c1c")
            return
        color = SUCCESS_COLOR if total == 60 else WARNING_COLOR
        self.total_label.configure(text=f"{total} / 60 minuti", foreground=color)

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
        self.geometry("820x620")
        self.minsize(480, 320)
        self.resizable(True, True)
        self.configure(bg="white")
        self.transient(parent)
        self.grab_set()
        self.on_save = on_save
        self.font_owner = self.find_font_owner(parent)
        self.note_font_size = clamp_note_font_size(getattr(self.font_owner, "note_font_size", DEFAULT_NOTE_FONT_SIZE))
        self.note_font = tkfont.Font(self, family="Segoe UI", size=self.note_font_size)

        header = ttk.Frame(self, padding=(14, 14, 14, 0))
        header.pack(fill="x")
        ttk.Label(header, text=phase_name, style="Title.TLabel").pack(side="left", anchor="w")
        tools = ttk.Frame(header)
        tools.pack(side="right")
        ttk.Button(tools, text="A-", width=4, command=lambda: self.adjust_note_font(-NOTE_FONT_STEP)).pack(side="left", padx=(0, 4))
        ttk.Button(tools, text="A+", width=4, command=lambda: self.adjust_note_font(NOTE_FONT_STEP)).pack(side="left")
        self.font_label = ttk.Label(tools, text="", style="NoteTools.TLabel", width=9, anchor="e")
        self.font_label.pack(side="left", padx=(8, 0))

        self.text = tk.Text(
            self,
            wrap="word",
            height=18,
            width=82,
            font=self.note_font,
            bg="#fbfdff",
            fg="#111827",
            insertbackground="#111827",
            relief="solid",
            borderwidth=1,
            padx=12,
            pady=10,
        )
        self.text.pack(fill="both", expand=True, padx=14, pady=10)
        self.text.insert("1.0", notes)
        self.update_font_label()

        buttons = ttk.Frame(self, padding=(14, 4, 14, 14))
        buttons.pack(fill="x")
        ttk.Button(buttons, text="Salva note", style="Accent.TButton", command=self.save).pack(side="right")
        ttk.Button(buttons, text="Annulla", command=self.destroy).pack(side="right", padx=8)

    def find_font_owner(self, parent: tk.Misc) -> tk.Misc:
        owner = parent
        while owner is not None:
            if hasattr(owner, "note_font_size"):
                return owner
            owner = getattr(owner, "master", None)
        return parent

    def adjust_note_font(self, delta: int) -> None:
        self.note_font_size = clamp_note_font_size(self.note_font_size + delta)
        setattr(self.font_owner, "note_font_size", self.note_font_size)
        self.note_font.configure(size=self.note_font_size)
        self.update_font_label()

    def update_font_label(self) -> None:
        self.font_label.configure(text=f"{self.note_font_size} pt")

    def save(self) -> None:
        self.on_save(self.text.get("1.0", "end-1c"))
        self.destroy()


class NotesViewer(tk.Toplevel):
    def __init__(self, parent: tk.Tk, phase: Phase) -> None:
        super().__init__(parent)
        self.title(f"{phase.name} - Note")
        self.geometry("820x600")
        self.minsize(480, 300)
        self.resizable(True, True)
        self.configure(bg="white")
        self.transient(parent)
        self.font_owner = parent
        self.note_font_size = clamp_note_font_size(getattr(parent, "note_font_size", DEFAULT_NOTE_FONT_SIZE))
        self.note_font = tkfont.Font(self, family="Segoe UI", size=self.note_font_size)

        header = ttk.Frame(self, padding=(14, 14, 14, 0))
        header.pack(fill="x")
        ttk.Label(header, text=f"{phase.name} ({phase.minutes} min)", style="Title.TLabel").pack(side="left", anchor="w")
        tools = ttk.Frame(header)
        tools.pack(side="right")
        ttk.Button(tools, text="A-", width=4, command=lambda: self.adjust_note_font(-NOTE_FONT_STEP)).pack(side="left", padx=(0, 4))
        ttk.Button(tools, text="A+", width=4, command=lambda: self.adjust_note_font(NOTE_FONT_STEP)).pack(side="left")
        self.font_label = ttk.Label(tools, text="", style="NoteTools.TLabel", width=9, anchor="e")
        self.font_label.pack(side="left", padx=(8, 0))

        self.text = tk.Text(
            self,
            wrap="word",
            height=16,
            width=82,
            font=self.note_font,
            bg="#fbfdff",
            fg="#111827",
            relief="solid",
            borderwidth=1,
            padx=12,
            pady=10,
        )
        self.text.pack(fill="both", expand=True, padx=14, pady=10)
        self.text.insert("1.0", phase.notes.strip() or "Nessuna nota per questa fase.")
        self.text.configure(state="disabled")
        self.update_font_label()

        buttons = ttk.Frame(self, padding=(14, 4, 14, 14))
        buttons.pack(fill="x")
        ttk.Button(buttons, text="Chiudi", command=self.destroy).pack(side="right")

    def adjust_note_font(self, delta: int) -> None:
        self.note_font_size = clamp_note_font_size(self.note_font_size + delta)
        self.font_owner.note_font_size = self.note_font_size
        self.note_font.configure(size=self.note_font_size)
        self.update_font_label()

    def update_font_label(self) -> None:
        self.font_label.configure(text=f"{self.note_font_size} pt")


def main(lesson_path: str | Path | None = None) -> None:
    app = TimeFlaggerApp(lesson_path or (sys.argv[1] if len(sys.argv) > 1 else None))
    app.mainloop()
