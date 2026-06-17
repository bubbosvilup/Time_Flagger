import unittest

from timeflagger.app import DEFAULT_NOTE_FONT_SIZE, clamp_note_font_size
from timeflagger.core import (
    Phase,
    PhaseValidationError,
    SessionTimer,
    phase_minutes_total,
    reorder_phase,
    validate_phases,
)


class PhaseValidationTests(unittest.TestCase):
    def test_accepts_any_number_of_phases_totaling_60_minutes(self):
        phases = validate_phases(
            [
                Phase("Research", 15, "Read brief"),
                Phase("Write", 25),
                Phase("Review", 20),
            ]
        )

        self.assertEqual([phase.name for phase in phases], ["Research", "Write", "Review"])
        self.assertEqual(phases[0].notes, "Read brief")

    def test_trims_phase_names_but_preserves_notes(self):
        phases = validate_phases([Phase("  Lesson intro  ", 60, "  keep spacing\nfor bullets  ")])

        self.assertEqual(phases[0].name, "Lesson intro")
        self.assertEqual(phases[0].notes, "  keep spacing\nfor bullets  ")

    def test_rejects_empty_names_non_positive_durations_and_wrong_total(self):
        with self.assertRaisesRegex(PhaseValidationError, "name"):
            validate_phases([Phase("", 60)])

        with self.assertRaisesRegex(PhaseValidationError, "positive"):
            validate_phases([Phase("Planning", 0), Phase("Work", 60)])

        with self.assertRaisesRegex(PhaseValidationError, "60"):
            validate_phases([Phase("Planning", 20), Phase("Work", 20)])


class PhaseUtilityTests(unittest.TestCase):
    def test_sums_phase_minutes(self):
        self.assertEqual(phase_minutes_total([Phase("A", 15), Phase("B", 45)]), 60)

    def test_reorders_phase_without_changing_phase_data(self):
        phases = [Phase("A", 15, "one"), Phase("B", 20, "two"), Phase("C", 25, "three")]

        reordered = reorder_phase(phases, 0, 2)

        self.assertEqual([phase.name for phase in reordered], ["B", "C", "A"])
        self.assertEqual(reordered[2].notes, "one")
        self.assertEqual(phase_minutes_total(reordered), 60)


class SessionTimerTests(unittest.TestCase):
    def test_finds_active_phase_from_elapsed_seconds(self):
        timer = SessionTimer([Phase("A", 10), Phase("B", 20), Phase("C", 30)])

        self.assertEqual(timer.phase_at(0).name, "A")
        self.assertEqual(timer.phase_at(10 * 60 - 1).name, "A")
        self.assertEqual(timer.phase_at(10 * 60).name, "B")
        self.assertEqual(timer.phase_at(30 * 60).name, "C")

    def test_tick_returns_finished_phase_once_at_boundary(self):
        timer = SessionTimer([Phase("A", 10), Phase("B", 50)])
        timer.start()

        self.assertEqual(timer.tick(9 * 60 + 59), [])
        alerts = timer.tick(10 * 60)
        self.assertEqual([phase.name for phase in alerts], ["A"])
        self.assertEqual(timer.tick(10 * 60 + 1), [])

    def test_pause_resume_and_stop_control_elapsed_time(self):
        timer = SessionTimer([Phase("A", 60)])
        timer.start()
        timer.tick(120)
        timer.pause()
        timer.tick(300)

        self.assertEqual(timer.elapsed_seconds, 120)

        timer.resume()
        timer.tick(180)
        self.assertEqual(timer.elapsed_seconds, 180)

        timer.stop()
        self.assertEqual(timer.elapsed_seconds, 0)
        self.assertFalse(timer.running)

    def test_marks_complete_at_60_minutes(self):
        timer = SessionTimer([Phase("A", 60)])
        timer.start()

        alerts = timer.tick(60 * 60)

        self.assertEqual([phase.name for phase in alerts], ["A"])
        self.assertTrue(timer.complete)
        self.assertEqual(timer.elapsed_seconds, 60 * 60)


class NoteFontSizeTests(unittest.TestCase):
    def test_clamps_note_font_size_to_readable_range(self):
        self.assertEqual(clamp_note_font_size(DEFAULT_NOTE_FONT_SIZE), DEFAULT_NOTE_FONT_SIZE)
        self.assertEqual(clamp_note_font_size(6), 12)
        self.assertEqual(clamp_note_font_size(40), 28)


if __name__ == "__main__":
    unittest.main()
