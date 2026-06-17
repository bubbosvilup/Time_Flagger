import json
import tempfile
import unittest
from pathlib import Path

from timeflagger.core import Phase, PhaseValidationError
from timeflagger.lesson_file import (
    DEFAULT_LESSON_NAME,
    LESSON_EXTENSION,
    LessonFileError,
    load_lesson,
    save_lesson,
    with_lesson_extension,
)


class LessonFileTests(unittest.TestCase):
    def test_saves_and_loads_tflesson_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "english.tflesson"
            phases = [
                Phase("Warm up", 10, "Questions"),
                Phase("Reading", 25, "Article notes\nline two"),
                Phase("Speaking", 25, ""),
            ]

            saved_path = save_lesson(path, phases, "English B2")
            lesson = load_lesson(saved_path)

        self.assertEqual(saved_path, path)
        self.assertEqual(lesson.name, "English B2")
        self.assertEqual(lesson.phases, phases)

    def test_adds_tflesson_extension_when_missing(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "lesson"

            saved_path = save_lesson(path, [Phase("Only phase", 60)], DEFAULT_LESSON_NAME)

        self.assertEqual(saved_path.name, "lesson.tflesson")
        self.assertEqual(with_lesson_extension("abc").suffix, LESSON_EXTENSION)

    def test_rejects_invalid_json_and_invalid_phase_totals(self):
        with tempfile.TemporaryDirectory() as directory:
            invalid_json = Path(directory) / "broken.tflesson"
            invalid_json.write_text("{bad json", encoding="utf-8")

            with self.assertRaises(LessonFileError):
                load_lesson(invalid_json)

            invalid_total = Path(directory) / "invalid-total.tflesson"
            invalid_total.write_text(
                json.dumps(
                    {
                        "version": 1,
                        "name": "Bad lesson",
                        "phases": [{"name": "Too short", "minutes": 30, "notes": ""}],
                    }
                ),
                encoding="utf-8",
            )

            with self.assertRaises(PhaseValidationError):
                load_lesson(invalid_total)


if __name__ == "__main__":
    unittest.main()
