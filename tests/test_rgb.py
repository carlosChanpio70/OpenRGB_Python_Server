import importlib.util
import unittest
from importlib.machinery import SourceFileLoader
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, call, patch


ROOT = Path(__file__).resolve().parents[1]
LOADER = SourceFileLoader("rgb", str(ROOT / "RGB.pyw"))
SPEC = importlib.util.spec_from_loader(LOADER.name, LOADER)
rgb = importlib.util.module_from_spec(SPEC)
LOADER.exec_module(rgb)


class ColorSelectorTests(unittest.TestCase):
    def test_november_29_does_not_construct_invalid_february_date(self):
        today = SimpleNamespace(year=2026, month=11, day=29)

        with patch.object(
            rgb.datetime,
            "date",
            SimpleNamespace(today=lambda: today),
        ):
            rgb.RGB().color_selector()

        colors = [color.get_color() for color in rgb.colors]
        self.assertEqual(
            [(color.red, color.green, color.blue) for color in colors],
            [(255, 0, 0), (255, 255, 0)],
        )

    def test_january_31_keeps_regular_colors(self):
        today = SimpleNamespace(year=2026, month=1, day=31)

        with patch.object(
            rgb.datetime,
            "date",
            SimpleNamespace(today=lambda: today),
        ):
            rgb.RGB().color_selector()

        colors = [color.get_color() for color in rgb.colors]
        self.assertEqual(
            [(color.red, color.green, color.blue) for color in colors],
            [(82, 0, 176), (255, 255, 255)],
        )


class DeviceGroupingTests(unittest.TestCase):
    def test_startup_groups_devices_by_type_without_using_hardware_names(self):
        ram_devices = [
            SimpleNamespace(
                type=rgb.DeviceType.DRAM,
                name="RAM model A",
                set_mode=Mock(),
                zones=[
                    SimpleNamespace(name="JRAINBOW1"),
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
                SimpleNamespace(name="JRAINBOW2"),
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
        colors = [
            SimpleNamespace(get_color=Mock(return_value="primary")),
            SimpleNamespace(get_color=Mock(return_value="secondary")),
        ]

        with patch.object(rgb, "OpenRGBClient", return_value=client), \
                patch.object(rgb, "Devices", return_value=managed_devices), \
                patch.object(rgb, "colors", colors, create=True):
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
        self.assertEqual(
            managed_devices.set_color_correction.call_args_list,
            [
                call(
                    ram_devices[0],
                    zone_index=0,
                    hue_correction=-30.0,
                    color_index=2,
                ),
                call(
                    motherboard,
                    zone_index=1,
                    hue_correction=-30.0,
                    color_index=2,
                ),
            ],
        )

    def test_startup_retries_connection_errors_and_empty_device_lists(self):
        device = SimpleNamespace(
            type=rgb.DeviceType.GPU,
            set_mode=Mock(),
            zones=[],
        )
        unavailable_client = SimpleNamespace(devices=[])
        ready_client = SimpleNamespace(devices=[device])
        managed_devices = Mock()
        colors = [
            SimpleNamespace(get_color=Mock(return_value="primary")),
            SimpleNamespace(get_color=Mock(return_value="secondary")),
        ]

        with patch.object(
            rgb,
            "OpenRGBClient",
            side_effect=[
                ConnectionError("not ready"),
                unavailable_client,
                ready_client,
            ],
        ), patch.object(
            rgb, "Devices", return_value=managed_devices
        ), patch.object(
            rgb, "colors", colors, create=True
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
        colors = [SimpleNamespace(get_color=Mock(return_value="primary"))]

        with patch.object(rgb, "colors", colors, create=True):
            controller.update_effects(
                ram, managed_devices, 0.5, rgb.DeviceType.DRAM
            )
            controller.update_effects(
                motherboard, managed_devices, 0.0, rgb.DeviceType.MOTHERBOARD
            )
            controller.update_effects(
                other_device, managed_devices, 0.0, rgb.DeviceType.GPU
            )

        managed_devices.set_volume.assert_called_once_with(ram, 0.5)
        managed_devices.set_gradient.assert_called_with(ram, 5, 7)
        managed_devices.set_color_final.assert_called_once_with(
            motherboard, "primary", 0
        )
        self.assertEqual(managed_devices.set_gradient.call_count, 3)
        self.assertEqual(managed_devices.apply_final_layer.call_count, 3)

    def test_startup_applies_global_hue_correction_to_every_zone(self):
        device = SimpleNamespace(
            type=rgb.DeviceType.GPU,
            name="GPU model",
            set_mode=Mock(),
            zones=[SimpleNamespace(name="RGB"), SimpleNamespace(name="ARGB")],
        )
        client = SimpleNamespace(devices=[device])
        managed_devices = Mock()
        colors = [
            SimpleNamespace(get_color=Mock(return_value="primary")),
            SimpleNamespace(get_color=Mock(return_value="secondary")),
        ]
        controller = rgb.RGB(rgb.Settings(global_hue_correction=45.0))

        with patch.object(rgb, "OpenRGBClient", return_value=client), \
                patch.object(rgb, "Devices", return_value=managed_devices), \
                patch.object(rgb, "colors", colors, create=True):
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
            controller, "color_selector"
        ) as color_selector, patch.object(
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
        color_selector.assert_called_once_with()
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
