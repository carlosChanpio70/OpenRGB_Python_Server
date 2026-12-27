import json
import tempfile
import unittest
from pathlib import Path

from addons.settings import DEFAULT_DEVICE_EFFECTS, Settings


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

    def test_default_hue_correction_is_zero_for_all_zones(self):
        settings = Settings()

        self.assertEqual(settings.get_hue_correction("Board", "Zone A"), 0.0)
        self.assertEqual(settings.get_hue_correction("Board", "ARGB"), 0.0)
        self.assertEqual(
            Settings(global_hue_correction=0.0).get_hue_correction(
                "Board", "Zone A"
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
                default_palette=("#123456", "#abcdef"),
                active_yearly_schedules=["Custom"],
                custom_yearly_schedules={
                    "Custom": [
                        {
                            "name": "Custom",
                            "start_date": "01-01",
                            "end_date": "01-31",
                            "palette": ["#000000", "#ffffff"],
                        }
                    ]
                },
            )

            settings.save(path)
            self.assertEqual(Settings.load(path).to_dict(), settings.to_dict())

            new_path = Path(temp_dir) / "new-settings.json"
            defaults = Settings.load(new_path)
            self.assertEqual(defaults.to_dict(), Settings().to_dict())
            self.assertEqual(
                Settings.from_dict(
                    json.loads(new_path.read_text(encoding="utf-8"))
                ).to_dict(),
                defaults.to_dict(),
            )

    def test_invalid_fps_and_invalid_zone_mapping_are_rejected(self):
        with self.assertRaises(ValueError):
            Settings(fps=0)
        with self.assertRaises(ValueError):
            Settings(zone_hue_corrections={"Keyboard": None})
        with self.assertRaises(ValueError):
            Settings(default_palette=("#123456", "not-a-color"))
        with self.assertRaises(ValueError):
            Settings(
                active_yearly_schedules=["Custom"],
                custom_yearly_schedules={
                    "Custom": [
                        {
                            "name": "Bad date",
                            "start_date": "02-30",
                            "end_date": "03-01",
                            "palette": ["#000000", "#ffffff"],
                        }
                    ]
                },
            )

    def test_device_effect_configuration_is_validated(self):
        settings = Settings(
            device_effects={
                "Keyboard": [
                    {"effect": "gradient", "zones": ["Left"]},
                    "volume",
                    {"effect": "apply", "enabled": False},
                ]
            }
        )
        self.assertEqual(
            settings.device_effects["Keyboard"][0]["zones"],
            ["Left"],
        )
        with self.assertRaises(ValueError):
            Settings(device_effects={"Keyboard": [{"effect": "gradient", "zones": [None]}]})

    def test_default_effect_pipeline_is_configured_and_independent(self):
        first = Settings()
        second = Settings(device_effects={})

        self.assertEqual(first.device_effects, second.device_effects)
        self.assertEqual(
            [entry["effect"] for entry in first.device_effects["DRAM"]],
            [entry["effect"] for entry in DEFAULT_DEVICE_EFFECTS["DRAM"]],
        )
        first.device_effects["DRAM"].clear()
        self.assertTrue(second.device_effects["DRAM"])

    def test_prebuilt_schedules_are_not_editable_configuration(self):
        settings = Settings()

        self.assertEqual(
            settings.active_yearly_schedules,
            ["Holidays", "Seasons"],
        )
        self.assertNotIn("Seasons", settings.custom_yearly_schedules)
        with self.assertRaises(ValueError):
            Settings(custom_yearly_schedules={"seasons": []})

    def test_old_schedule_config_migrates_only_user_schedules(self):
        settings = Settings.from_dict(
            {
                "yearly_schedules": {
                    "Seasons": [],
                    "Holidays": [],
                    "My Schedule": [],
                }
            }
        )

        self.assertEqual(
            settings.custom_yearly_schedules,
            {"My Schedule": []},
        )
        self.assertEqual(
            settings.active_yearly_schedules,
            ["Holidays", "Seasons"],
        )

    def test_legacy_device_specific_setting_is_ignored(self):
        settings = Settings.from_dict(
            {
                "global_hue_correction": None,
                "jrainbow_hue_correction": -30.0,
            }
        )

        self.assertEqual(settings.global_hue_correction, 0.0)
        self.assertEqual(settings.get_hue_correction("Board", "Zone A"), 0.0)


if __name__ == "__main__":
    unittest.main()
