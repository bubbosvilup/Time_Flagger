# TimeFlagger Design

## Goal
Build a small local desktop app that divides a fixed 60-minute session into any number of named phases. The app shows a clean horizontal timeline, a current-time marker, and controls for start, pause, stop, and edit.

## User Flow
The user edits phases before starting. Each phase has a name and a duration in minutes. The app accepts any number of phases as long as the total is 60 minutes. During playback, the timeline marker advances across the 60-minute bar. When a phase ends, the app plays a short system beep and shows a popup with the finished phase name and the next phase when available.

## Desktop UI
The app uses Python and Tkinter. The window is fixed at a compact desktop size, with a white canvas area, a top-right close button, an edit toggle, a center current-time marker, a 60-minute segmented bar, and bottom controls. The layout must use explicit canvas coordinates and stable dimensions so controls do not drift or overlap.

## Files
- `timeflagger/core.py`: phase validation and timer state logic.
- `timeflagger/app.py`: Tkinter window, canvas drawing, controls, edit dialog, alerts.
- `tests/test_core.py`: unit tests for validation and timer transitions.
- `run_timeflagger.py`: app entry point.

## Verification
Run `python -m unittest discover -s tests -v` for automated logic tests. Run `python run_timeflagger.py` for manual UI testing.
