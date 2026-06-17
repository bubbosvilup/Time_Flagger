from __future__ import annotations

from dataclasses import dataclass


SESSION_SECONDS = 60 * 60


class PhaseValidationError(ValueError):
    """Raised when phase configuration cannot form one 60-minute session."""


@dataclass(frozen=True)
class Phase:
    name: str
    minutes: int
    notes: str = ""

    @property
    def seconds(self) -> int:
        return self.minutes * 60


def phase_minutes_total(phases: list[Phase]) -> int:
    return sum(phase.minutes for phase in phases)


def reorder_phase(phases: list[Phase], from_index: int, to_index: int) -> list[Phase]:
    if from_index < 0 or from_index >= len(phases):
        raise IndexError("from_index out of range")
    if to_index < 0 or to_index >= len(phases):
        raise IndexError("to_index out of range")
    reordered = list(phases)
    phase = reordered.pop(from_index)
    reordered.insert(to_index, phase)
    return reordered


def validate_phases(phases: list[Phase]) -> list[Phase]:
    if not phases:
        raise PhaseValidationError("Add at least one phase.")

    cleaned: list[Phase] = []
    for index, phase in enumerate(phases, start=1):
        name = phase.name.strip()
        if not name:
            raise PhaseValidationError(f"Phase {index} needs a name.")
        if phase.minutes <= 0:
            raise PhaseValidationError(f"Phase {index} needs a positive duration.")
        cleaned.append(Phase(name, int(phase.minutes), phase.notes))

    total = phase_minutes_total(cleaned)
    if total != 60:
        raise PhaseValidationError(f"Phase durations must total 60 minutes, currently {total}.")

    return cleaned


class SessionTimer:
    def __init__(self, phases: list[Phase]) -> None:
        self.phases = validate_phases(phases)
        self.elapsed_seconds = 0
        self.running = False
        self.paused = False
        self.complete = False
        self._alerted_boundaries: set[int] = set()

    def start(self) -> None:
        self.elapsed_seconds = 0
        self.running = True
        self.paused = False
        self.complete = False
        self._alerted_boundaries.clear()

    def pause(self) -> None:
        if self.running and not self.complete:
            self.paused = True

    def resume(self) -> None:
        if self.running and not self.complete:
            self.paused = False

    def stop(self) -> None:
        self.elapsed_seconds = 0
        self.running = False
        self.paused = False
        self.complete = False
        self._alerted_boundaries.clear()

    def tick(self, elapsed_seconds: int) -> list[Phase]:
        if not self.running or self.paused or self.complete:
            return []

        previous = self.elapsed_seconds
        self.elapsed_seconds = max(0, min(int(elapsed_seconds), SESSION_SECONDS))
        alerts: list[Phase] = []

        for boundary, phase in self.phase_end_boundaries():
            if previous < boundary <= self.elapsed_seconds and boundary not in self._alerted_boundaries:
                alerts.append(phase)
                self._alerted_boundaries.add(boundary)

        if self.elapsed_seconds >= SESSION_SECONDS:
            self.complete = True
            self.running = False
            self.paused = False

        return alerts

    def phase_at(self, elapsed_seconds: int | None = None) -> Phase:
        elapsed = self.elapsed_seconds if elapsed_seconds is None else elapsed_seconds
        elapsed = max(0, min(int(elapsed), SESSION_SECONDS - 1))
        cursor = 0
        for phase in self.phases:
            cursor += phase.seconds
            if elapsed < cursor:
                return phase
        return self.phases[-1]

    def next_phase_after(self, phase: Phase) -> Phase | None:
        for index, candidate in enumerate(self.phases):
            if candidate == phase and index + 1 < len(self.phases):
                return self.phases[index + 1]
        return None

    def phase_end_boundaries(self) -> list[tuple[int, Phase]]:
        boundaries: list[tuple[int, Phase]] = []
        cursor = 0
        for phase in self.phases:
            cursor += phase.seconds
            boundaries.append((cursor, phase))
        return boundaries
