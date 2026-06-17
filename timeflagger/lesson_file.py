from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .core import Phase, validate_phases


LESSON_EXTENSION = ".tflesson"
LESSON_VERSION = 1
DEFAULT_LESSON_NAME = "Lezione TimeFlagger"


class LessonFileError(ValueError):
    """Raised when a lesson file cannot be parsed."""


@dataclass(frozen=True)
class Lesson:
    name: str
    phases: list[Phase]


def with_lesson_extension(path: str | Path) -> Path:
    lesson_path = Path(path)
    if lesson_path.suffix.lower() == LESSON_EXTENSION:
        return lesson_path
    return lesson_path.with_suffix(LESSON_EXTENSION)


def save_lesson(path: str | Path, phases: list[Phase], name: str = DEFAULT_LESSON_NAME) -> Path:
    lesson_path = with_lesson_extension(path)
    validated = validate_phases(phases)
    payload = {
        "version": LESSON_VERSION,
        "name": name.strip() or DEFAULT_LESSON_NAME,
        "phases": [
            {
                "name": phase.name,
                "minutes": phase.minutes,
                "notes": phase.notes,
            }
            for phase in validated
        ],
    }
    lesson_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return lesson_path


def load_lesson(path: str | Path) -> Lesson:
    lesson_path = Path(path)
    try:
        payload = json.loads(lesson_path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise LessonFileError(f"Cannot read lesson file: {lesson_path}") from exc
    except json.JSONDecodeError as exc:
        raise LessonFileError(f"Invalid lesson file: {lesson_path}") from exc

    if not isinstance(payload, dict):
        raise LessonFileError("Lesson file must contain a JSON object.")
    if payload.get("version") != LESSON_VERSION:
        raise LessonFileError(f"Unsupported lesson version: {payload.get('version')!r}.")

    raw_phases = payload.get("phases")
    if not isinstance(raw_phases, list):
        raise LessonFileError("Lesson file needs a phases list.")

    phases = validate_phases([_phase_from_payload(item, index) for index, item in enumerate(raw_phases, start=1)])
    name = payload.get("name")
    return Lesson(name.strip() if isinstance(name, str) and name.strip() else DEFAULT_LESSON_NAME, phases)


def _phase_from_payload(payload: Any, index: int) -> Phase:
    if not isinstance(payload, dict):
        raise LessonFileError(f"Phase {index} must be a JSON object.")
    try:
        name = payload["name"]
        minutes = payload["minutes"]
    except KeyError as exc:
        raise LessonFileError(f"Phase {index} is missing {exc.args[0]}.") from exc
    notes = payload.get("notes", "")
    if not isinstance(name, str):
        raise LessonFileError(f"Phase {index} name must be text.")
    if not isinstance(notes, str):
        raise LessonFileError(f"Phase {index} notes must be text.")
    try:
        duration = int(minutes)
    except (TypeError, ValueError) as exc:
        raise LessonFileError(f"Phase {index} minutes must be an integer.") from exc
    return Phase(name, duration, notes)
