import importlib.util
import unittest
from datetime import date
from importlib.machinery import SourceFileLoader
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, call, patch


ROOT = Path(__file__).resolve().parents[1]
LOADER = SourceFileLoader("rgb", str(ROOT / "RGB.pyw"))
SPEC = importlib.util.spec_from_loader(LOADER.name, LOADER)
rgb = importlib.util.module_from_spec(SPEC)
LOADER.exec_module(rgb)


class ColorSchemeTests(unittest.TestCase):
    def test_combined_schedule_applies_halloween_and_christmas_palettes(self):
        scheme = rgb.ColorScheme(rgb.Settings())

        halloween = scheme.get_palette(today=date(2026, 10, 31))
        christmas = scheme.get_palette(today=date(2026, 12, 25))
        self.assertEqual(
            [(color.red, color.green, color.blue) for color in halloween],
            [(255, 117, 24), (106, 13, 173)],
        )
        self.assertEqual(
            [(color.red, color.green, color.blue) for color in christmas],
            [(255, 0, 0), (0, 128, 0)],
        )

    def test_custom_schedule_and_default_palette_are_used(self):
        settings = rgb.Settings(
            default_palette=("#123456", "#abcdef"),
            active_yearly_schedules=["Custom"],
            custom_yearly_schedules={
                "Custom": [
                    {
                        "name": "Custom period",
                        "start_date": "01-01",
                        "end_date": "01-31",
                        "palette": ["#000000", "#ffffff"],
                    }
                ]
            },
        )
        scheme = rgb.ColorScheme(settings)
        january = scheme.get_palette(today=date(2026, 1, 31))
        february = scheme.get_palette(today=date(2026, 2, 1))

        self.assertEqual(
            [(color.red, color.green, color.blue) for color in january],
            [(0, 0, 0), (255, 255, 255)],
        )
        self.assertEqual(
            [(color.red, color.green, color.blue) for color in february],
            [(18, 52, 86), (171, 205, 239)],
        )

    def test_season_schedule_wraps_across_new_year(self):
        settings = rgb.Settings(active_yearly_schedules=["Seasons"])
        scheme = rgb.ColorScheme(settings)

        december = scheme.get_palette(
            today=date(2026, 12, 20),
            timezone_name="E. South America Standard Time",
        )
        january = scheme.get_palette(
            today=date(2027, 1, 10),
            timezone_name="E. South America Standard Time",
        )
        northern_december = scheme.get_palette(
            today=date(2026, 12, 20),
            timezone_name="Pacific Standard Time",
        )
        self.assertEqual(
            [(color.red, color.green, color.blue) for color in december],
            [(255, 209, 102), (6, 214, 160)],
        )
        self.assertEqual(
            [(color.red, color.green, color.blue) for color in january],
            [(255, 209, 102), (6, 214, 160)],
        )
        self.assertEqual(
            [(color.red, color.green, color.blue) for color in northern_december],
            [(232, 241, 242), (142, 202, 230)],
        )

    def test_priority_falls_through_to_seasons_or_default_palette(self):
        scheme = rgb.ColorScheme(rgb.Settings())

        self.assertEqual(set(scheme.available_schedules), {"Seasons", "Holidays"})
        july = scheme.get_palette(
            today=date(2026, 7, 15),
            timezone_name="E. South America Standard Time",
        )
        self.assertEqual(
            [(color.red, color.green, color.blue) for color in july],
            [(232, 241, 242), (142, 202, 230)],
        )

        scheme.select_schedules(("Holidays",))
        self.assertEqual(scheme.settings.active_yearly_schedules, ["Holidays"])
        fallback = scheme.get_palette(
            today=date(2026, 7, 15),
            timezone_name="E. South America Standard Time",
        )
        self.assertEqual(
            [(color.red, color.green, color.blue) for color in fallback],
            [(82, 0, 176), (255, 255, 255)],
        )
        with self.assertRaises(ValueError):
            scheme.select_schedules(("Missing",))


class DeviceGroupingTests(unittest.TestCase):
    def test_startup_groups_devices_by_type_without_using_hardware_names(self):
        ram_devices = [
            SimpleNamespace(
                type=rgb.DeviceType.DRAM,
                name="RAM model A",
                set_mode=Mock(),
                zones=[
                    SimpleNamespace(name="Zone A"),
                    SimpleNamespace(name="ARGB"),
                ],
            ),
            SimpleNamespace(
                type=rgb.DeviceType.DRAM,
                name="RAM model B",
                set_mode=Mock(),
                zones=[SimpleNamespace(name="RGB")],
            ),
        ]
        motherboard = SimpleNamespace(
            type=rgb.DeviceType.MOTHERBOARD,
            name="Board model",
            set_mode=Mock(),
            zones=[
                SimpleNamespace(name="ARGB"),
                SimpleNamespace(name="Zone B"),
            ],
        )
        other_device = SimpleNamespace(
            type=rgb.DeviceType.GPU,
            name="GPU model",
            set_mode=Mock(),
            zones=[SimpleNamespace(name="RGB")],
        )
        client = SimpleNamespace(devices=ram_devices + [motherboard, other_device])
        managed_devices = Mock()
        color_scheme = Mock()
        color_scheme.get_palette.return_value = ("primary", "secondary")

        with patch.object(rgb, "ColorScheme", return_value=color_scheme), \
                patch.object(rgb, "OpenRGBClient", return_value=client), \
                patch.object(rgb, "Devices", return_value=managed_devices):
            controller = rgb.RGB()
            returned_client, returned_devices = controller.startup()

        self.assertIs(returned_client, client)
        self.assertIs(returned_devices, managed_devices)
        self.assertEqual(controller.devices_by_id[rgb.DeviceType.DRAM], ram_devices)
        self.assertEqual(
            controller.devices_by_id[rgb.DeviceType.MOTHERBOARD], [motherboard]
        )
        self.assertEqual(controller.devices_by_id[rgb.DeviceType.GPU], [other_device])
        for device in ram_devices + [motherboard, other_device]:
            device.set_mode.assert_called_once_with(0)
        self.assertEqual(
            managed_devices.add_device.call_args_list,
            [
                call(device, "primary", "secondary", rgb.color_2_percentage)
                for device in ram_devices + [motherboard, other_device]
            ],
        )
        managed_devices.set_color_correction.assert_not_called()

    def test_startup_retries_connection_errors_and_empty_device_lists(self):
        device = SimpleNamespace(
            type=rgb.DeviceType.GPU,
            set_mode=Mock(),
            zones=[],
        )
        unavailable_client = SimpleNamespace(devices=[])
        ready_client = SimpleNamespace(devices=[device])
        managed_devices = Mock()
        color_scheme = Mock()
        color_scheme.get_palette.return_value = ("primary", "secondary")

        with patch.object(
            rgb,
            "OpenRGBClient",
            side_effect=[
                ConnectionError("not ready"),
                unavailable_client,
                ready_client,
            ],
        ), patch.object(
            rgb, "ColorScheme", return_value=color_scheme
        ), patch.object(
            rgb, "Devices", return_value=managed_devices
        ), patch.object(
            rgb.time, "sleep"
        ) as sleep, patch.object(
            rgb.traceback, "print_exc"
        ) as print_exc:
            controller = rgb.RGB()
            returned_client, returned_devices = controller.startup()

        self.assertIs(returned_client, ready_client)
        self.assertIs(returned_devices, managed_devices)
        self.assertEqual(controller.devices_by_id, {rgb.DeviceType.GPU: [device]})
        self.assertEqual(sleep.call_args_list, [call(1), call(1)])
        self.assertEqual(print_exc.call_count, 2)
        device.set_mode.assert_called_once_with(0)
        managed_devices.add_device.assert_called_once_with(
            device, "primary", "secondary", rgb.color_2_percentage
        )

    def test_update_effects_uses_openrgb_device_types(self):
        controller = rgb.RGB()
        managed_devices = Mock()
        ram = SimpleNamespace()
        motherboard = SimpleNamespace()
        other_device = SimpleNamespace()
        controller.color_scheme = Mock()
        controller.color_scheme.get_palette.return_value = ("primary", "secondary")
        controller.update_effects(ram, managed_devices, 0.5, rgb.DeviceType.DRAM)
        controller.update_effects(
            motherboard, managed_devices, 0.0, rgb.DeviceType.MOTHERBOARD
        )
        controller.update_effects(
            other_device, managed_devices, 0.0, rgb.DeviceType.GPU
        )

        self.assertEqual(managed_devices.effect_manager.run_effects.call_count, 3)
        managed_devices.effect_manager.run_effects.assert_any_call(
            ram,
            {
                "gradient_min_steps": 5,
                "gradient_max_steps": 7,
                "volume_level": 0.5,
                "primary_color": "primary",
                "final_position": None,
            },
        )
        managed_devices.effect_manager.run_effects.assert_any_call(
            motherboard,
            {
                "gradient_min_steps": 5,
                "gradient_max_steps": 7,
                "volume_level": 0.0,
                "primary_color": "primary",
                "final_position": 0,
            },
        )

    def test_startup_applies_global_hue_correction_to_every_zone(self):
        device = SimpleNamespace(
            type=rgb.DeviceType.GPU,
            name="GPU model",
            set_mode=Mock(),
            zones=[SimpleNamespace(name="RGB"), SimpleNamespace(name="ARGB")],
        )
        client = SimpleNamespace(devices=[device])
        managed_devices = Mock()
        color_scheme = Mock()
        color_scheme.get_palette.return_value = ("primary", "secondary")

        with patch.object(rgb, "ColorScheme", return_value=color_scheme), \
                patch.object(rgb, "OpenRGBClient", return_value=client), \
                patch.object(rgb, "Devices", return_value=managed_devices):
            controller = rgb.RGB(rgb.Settings(global_hue_correction=45.0))
            controller.startup()

        self.assertEqual(
            managed_devices.set_color_correction.call_args_list,
            [
                call(device, zone_index=0, hue_correction=45.0, color_index=2),
                call(device, zone_index=1, hue_correction=45.0, color_index=2),
            ],
        )


class MainLoopTests(unittest.TestCase):
    def test_main_initializes_and_runs_a_frame_for_each_device_group(self):
        ram = SimpleNamespace()
        gpu = SimpleNamespace()
        client = Mock()
        managed_devices = Mock()
        volume_monitor = Mock()
        volume_monitor.get_volume.return_value = 0.4
        controller = rgb.RGB(rgb.Settings(fps=60, updates_per_second=4))
        controller.devices_by_id = {
            rgb.DeviceType.DRAM: [ram],
            rgb.DeviceType.GPU: [gpu],
        }

        with patch.object(
            controller, "startup", return_value=(client, managed_devices)
        ) as startup, patch.object(
            controller, "update_effects"
        ) as update_effects, patch.object(
            rgb, "volume", volume_monitor, create=True
        ), patch.object(
            rgb.time, "perf_counter", side_effect=[1.0, 1.0]
        ), patch.object(
            rgb.time, "sleep", side_effect=KeyboardInterrupt
        ) as sleep:
            with self.assertRaises(KeyboardInterrupt):
                controller.main()

        startup.assert_called_once_with()
        volume_monitor.update_volume.assert_called_once_with()
        volume_monitor.get_volume.assert_called_once_with()
        client.show.assert_called_once_with()
        sleep.assert_called_once_with(1.0 / 60)
        self.assertEqual(
            update_effects.call_args_list,
            [
                call(ram, managed_devices, 0.4, rgb.DeviceType.DRAM),
                call(gpu, managed_devices, 0.4, rgb.DeviceType.GPU),
            ],
        )


if __name__ == "__main__":
    unittest.main()
