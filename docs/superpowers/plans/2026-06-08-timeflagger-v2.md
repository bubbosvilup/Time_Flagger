# TimeFlagger V2 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add scalable windows, lesson save/load/export support, file-opening support, and package the app as `timeFlaggerV2.exe`.

**Architecture:** Keep timer validation in `timeflagger/core.py`. Add a focused JSON lesson file module for `.tflesson` persistence. Update `timeflagger/app.py` to use the new module, expose menu actions, accept an optional launch file path, and redraw the timeline from the current window size.

**Tech Stack:** Python, Tkinter, unittest, PyInstaller.

---

### Task 1: Lesson File Format

**Files:**
- Create: `timeflagger/lesson_file.py`
- Test: `tests/test_lesson_file.py`

- [ ] Write failing unittest coverage for saving and loading `.tflesson` files with phase names, minutes, and notes.
- [ ] Run `python -m unittest tests.test_lesson_file` and verify it fails because `timeflagger.lesson_file` does not exist.
- [ ] Implement JSON read/write helpers that validate loaded phases through `validate_phases`.
- [ ] Re-run `python -m unittest tests.test_lesson_file` and verify it passes.

### Task 2: App File Actions And Startup File

**Files:**
- Modify: `timeflagger/app.py`
- Modify: `run_timeflagger.py`

- [ ] Add `lesson_path` state and menu actions for open, save, save as/export, new default lesson, and Windows file association.
- [ ] Accept a file path from `sys.argv[1]` and load it at startup.
- [ ] Keep edits blocked while the timer is running, matching the existing editor behavior.
- [ ] Show clear Tkinter error dialogs for invalid or unreadable lesson files.

### Task 3: Scalable Windows

**Files:**
- Modify: `timeflagger/app.py`

- [ ] Make the main window and note/editor popups resizable.
- [ ] Redraw timeline dimensions from the canvas size instead of fixed constants.
- [ ] Use larger default note windows and let text widgets expand with their parent.
- [ ] Ensure controls stay usable at smaller sizes through minimum window sizes.

### Task 4: Package V2

**Files:**
- Modify: `TimeFlagger.spec`

- [ ] Rename the PyInstaller output to `timeFlaggerV2`.
- [ ] Run the unittest suite.
- [ ] Run PyInstaller.
- [ ] Confirm `dist/timeFlaggerV2.exe` exists.
