import json
import tempfile
import unittest
from pathlib import Path

from addons.settings import Settings


class SettingsTests(unittest.TestCase):
    def test_gradient_steps_derive_from_fps_with_one_step_variation(self):
        self.assertEqual(
            Settings(fps=24, updates_per_second=4).gradient_steps,
            (5, 7),
        )
        self.assertEqual(
            Settings(fps=24, updates_per_second=24).gradient_steps,
            (1, 2),
        )

    def test_hue_corrections_resolve_zone_then_device_then_global(self):
        settings = Settings(
            global_hue_correction=20.0,
            device_hue_corrections={"Keyboard": 30.0},
            zone_hue_corrections={"Keyboard": {"Left": 40.0}},
        )

        self.assertEqual(settings.get_hue_correction("Keyboard", "Left"), 40.0)
        self.assertEqual(settings.get_hue_correction("Keyboard", "Right"), 30.0)
        self.assertEqual(settings.get_hue_correction("Mouse", "RGB"), 20.0)

    def test_default_hue_correction_preserves_jrainbow_behavior(self):
        settings = Settings()

        self.assertEqual(settings.get_hue_correction("Board", "JRAINBOW1"), -30.0)
        self.assertEqual(settings.get_hue_correction("Board", "ARGB"), 0.0)
        self.assertEqual(
            Settings(global_hue_correction=0.0).get_hue_correction(
                "Board", "JRAINBOW1"
            ),
            0.0,
        )

    def test_settings_round_trip_and_missing_file_creation(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "settings.json"
            settings = Settings(
                fps=30,
                updates_per_second=5,
                global_hue_correction=12.5,
                device_hue_corrections={"Keyboard": 15.0},
                zone_hue_corrections={"Keyboard": {"Left": -10.0}},
            )

            settings.save(path)
            self.assertEqual(Settings.load(path).to_dict(), settings.to_dict())

            new_path = Path(temp_dir) / "new-settings.json"
            defaults = Settings.load(new_path)
            self.assertEqual(defaults.to_dict(), Settings().to_dict())
            self.assertEqual(
                json.loads(new_path.read_text(encoding="utf-8")),
                defaults.to_dict(),
            )

    def test_invalid_fps_and_invalid_zone_mapping_are_rejected(self):
        with self.assertRaises(ValueError):
            Settings(fps=0)
        with self.assertRaises(ValueError):
            Settings(zone_hue_corrections={"Keyboard": None})


if __name__ == "__main__":
    unittest.main()
