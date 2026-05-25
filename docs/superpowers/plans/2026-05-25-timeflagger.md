# TimeFlagger Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a compact Python/Tkinter desktop timer that splits 60 minutes into named phases and alerts at each phase boundary.

**Architecture:** Keep testable time and phase behavior in `timeflagger/core.py`; keep Tkinter drawing and dialogs in `timeflagger/app.py`. The UI redraws from core state instead of storing duplicated timeline state.

**Tech Stack:** Python standard library, Tkinter, unittest.

---

### Task 1: Core Logic

**Files:**
- Create: `timeflagger/core.py`
- Create: `tests/test_core.py`

- [ ] Write failing unittest coverage for phase validation, active phase lookup, phase boundary alerts, pause, stop, and completion.
- [ ] Run `python -m unittest tests.test_core -v` and confirm failures because `timeflagger.core` does not exist yet.
- [ ] Implement `Phase`, `PhaseValidationError`, `validate_phases`, and `SessionTimer`.
- [ ] Run `python -m unittest tests.test_core -v` and confirm all tests pass.

### Task 2: Desktop UI

**Files:**
- Create: `timeflagger/app.py`
- Create: `run_timeflagger.py`
- Create: `timeflagger/__init__.py`

- [ ] Build a fixed-size Tkinter window with a canvas-drawn layout matching the approved sketch in a stable, non-overlapping way.
- [ ] Add edit mode dialog for any number of phases with total duration validation.
- [ ] Wire start, pause, stop, and close controls.
- [ ] Play `winsound.MessageBeep()` on Windows and `root.bell()` elsewhere when a phase ends, then show a popup.

### Task 3: Verification

**Files:**
- Modify only if verification exposes defects.

- [ ] Run `python -m unittest discover -s tests -v`.
- [ ] Run a Python compile check over the app files.
- [ ] Provide manual test steps for `python run_timeflagger.py`.
