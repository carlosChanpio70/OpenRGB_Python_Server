import tempfile
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from openrgb.utils import RGBColor

from addons.color import ColorCorrection
from addons.devices import Devices
from addons.effect_manager import EffectManager
from addons.built_in_effects import gradient_blend
from addons.settings import Settings


class DeviceEffectConfigurationTests(unittest.TestCase):
    def test_settings_default_effects_are_selected_by_device_type(self):
        devices = Devices(settings=Settings())
        self.assertIn("base_color", devices.effect_manager.effects)
        self.assertIn("volume", devices.effect_manager.effects)
        self.assertIn("example_effect", devices.effect_manager.effects)
        self.assertNotIn("shared_effects", devices.effect_manager.effects)
        device_types = {
            "DRAM": SimpleNamespace(name="DRAM"),
            "MOTHERBOARD": SimpleNamespace(name="MOTHERBOARD"),
            "GPU": SimpleNamespace(name="GPU"),
        }

        self.assertEqual(
            [
                entry["effect"]
                for entry in devices.effect_manager._resolve_effect_entries(
                    SimpleNamespace(name="RAM", type=device_types["DRAM"])
                )
            ],
            ["base_color", "random_colors", "gradient_blend", "volume"],
        )
        self.assertEqual(
            [
                entry["effect"]
                for entry in devices.effect_manager._resolve_effect_entries(
                    SimpleNamespace(name="Board", type=device_types["MOTHERBOARD"])
                )
            ],
            ["base_color", "random_colors", "gradient_blend"],
        )
        self.assertEqual(
            [
                entry["effect"]
                for entry in devices.effect_manager._resolve_effect_entries(
                    SimpleNamespace(name="GPU", type=device_types["GPU"])
                )
            ],
            ["base_color", "random_colors", "gradient_blend"],
        )

    def test_builtin_gradient_and_volume_use_declared_effect_layers(self):
        leds = [SimpleNamespace(id=index) for index in range(5)]
        device = SimpleNamespace(
            id=13,
            name="RAM",
            type=SimpleNamespace(name="DRAM"),
            leds=leds,
            zones=[SimpleNamespace(name="Memory", leds=leds)],
            colors=[],
        )
        devices = Devices(
            device_effects={
                "RAM": [
                    {"effect": "base_color"},
                    {"effect": "random_colors"},
                    {"effect": "gradient_blend"},
                    {"effect": "volume"},
                ]
            }
        )
        devices.add_device(
            device,
            RGBColor(255, 0, 0),
            RGBColor(0, 0, 255),
            0.0,
        )
        self.assertTrue(
            all(color is None for color in devices.get_layer(device, "base"))
        )
        self.assertTrue(
            all(color is None for color in devices.get_layer(device, "target"))
        )

        updated = devices.effect_manager.run_effects(
            device,
            {
                "gradient_min_steps": 1,
                "gradient_max_steps": 1,
                "volume_level": 0.5,
            },
        )

        self.assertIs(updated, device)
        self.assertIs(device.colors, devices.get_layer(device, "output"))
        self.assertTrue(
            all(color is not None for color in devices.get_layer(device, "base"))
        )
        self.assertTrue(
            all(color is not None for color in devices.get_layer(device, "target"))
        )
        gradient_layers = devices.effect_manager._get_effect_layers(
            devices.effect_manager.effects["gradient_blend"], device
        )
        volume_effect = devices.effect_manager.effects["volume"]
        volume_layers = devices.effect_manager._get_effect_layers(volume_effect, device)
        self.assertIs(gradient_layers["output"], devices.get_layer(device, "output"))
        self.assertIs(volume_layers["output"], devices.get_layer(device, "output"))
        self.assertNotIn(
            volume_layers["overlay"],
            devices.effect_manager.device_layers[device.id]["shared"].values(),
        )
        self.assertTrue(any(color is not None for color in volume_layers["overlay"]))

    def test_effect_entries_use_device_name_then_type_then_wildcard(self):
        led = SimpleNamespace(id=0)
        zones = [
            SimpleNamespace(name="Left", leds=[led]),
            SimpleNamespace(name="Right", leds=[SimpleNamespace(id=1)]),
        ]
        device = SimpleNamespace(
            id=10,
            name="Keyboard",
            type=SimpleNamespace(name="KEYBOARD"),
            leds=[led],
            zones=zones,
        )
        devices = Devices(
            device_effects={
                "Keyboard": ["gradient_blend", "apply"],
            }
        )

        self.assertEqual(
            [
                entry["effect"]
                for entry in devices.effect_manager._resolve_effect_entries(device)
            ],
            ["gradient_blend", "apply"],
        )
        self.assertEqual(
            devices.effect_manager._resolve_zones(device, ["Right"]), {1}
        )
        self.assertEqual(devices.effect_manager._resolve_zones(device, "all"), {0, 1})

    def test_unknown_effect_is_rejected_when_run(self):
        led = SimpleNamespace(id=0)
        device = SimpleNamespace(
            id=11,
            name="Keyboard",
            type=SimpleNamespace(name="KEYBOARD"),
            leds=[led],
            zones=[SimpleNamespace(name="Left", leds=[led])],
        )
        devices = Devices(
            device_effects={
                "Keyboard": [{"effect": "not-an-effect", "zones": "all"}]
            }
        )
        devices.add_device(
            device,
            RGBColor(255, 0, 0),
            RGBColor(0, 0, 255),
            0.0,
        )
        with self.assertRaisesRegex(ValueError, "unknown device effect"):
            devices.effect_manager.run_effects(device)

    def test_custom_effect_uses_declared_layers_and_returns_updated_device(self):
        led = SimpleNamespace(id=0)
        second_led = SimpleNamespace(id=1)
        device = SimpleNamespace(
            id=12,
            name="Keyboard",
            type=SimpleNamespace(name="KEYBOARD"),
            leds=[led, second_led],
            zones=[
                SimpleNamespace(name="Left", leds=[led]),
                SimpleNamespace(name="Right", leds=[second_led]),
            ],
            colors=[],
        )
        devices = Devices(
            device_effects={
                "Keyboard": [
                    {"effect": "custom_test_effect", "zones": ["Right"]}
                ]
            }
        )
        devices.add_device(
            device,
            RGBColor(255, 0, 0),
            RGBColor(0, 0, 255),
            0.0,
        )
        with tempfile.TemporaryDirectory() as temp_dir:
            effect_file = Path(temp_dir) / "custom_test_effect.py"
            effect_file.write_text(
                "LAYERS = {'scratch': {'size': 'leds', 'initial': 0}, "
                "'output': {'reuse': 'final'}}\n"
                "def run(device):\n"
                "    assert [zone.name for zone in device.zones] == ['Right']\n"
                "    device.layers['scratch'][1] += 1\n"
                "    device.layers['output'][1] = device.layers['scratch'][1]\n"
                "    device.colors = device.layers['output']\n"
                "    return device\n",
                encoding="utf-8",
            )
            manager = EffectManager(devices, user_effects_dir=temp_dir)
            manager.register_device(device)
            devices.effect_manager = manager
            self.assertIs(devices.effect_manager.run_effects(device), device)
            self.assertEqual(device.colors, [None, 1])
            self.assertIs(devices.effect_manager.run_effects(device), device)
            self.assertEqual(device.colors, [None, 2])

    def test_shared_effect_layers_are_dynamic_and_per_device(self):
        def make_device(device_id, name):
            led = SimpleNamespace(id=0)
            return SimpleNamespace(
                id=device_id,
                name=name,
                type=SimpleNamespace(name="KEYBOARD"),
                leds=[led],
                zones=[SimpleNamespace(name="Zone", leds=[led])],
                colors=[],
            )

        device_effects = {"*": ["state_writer", "state_reader"]}
        devices = Devices(device_effects=device_effects)
        first_device = make_device(20, "First")
        second_device = make_device(21, "Second")
        for device in (first_device, second_device):
            devices.add_device(
                device,
                RGBColor(255, 0, 0),
                RGBColor(0, 0, 255),
                0.0,
            )

        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir)
            (path / "state_writer.py").write_text(
                "LAYERS = {'state': {'share': 'custom_state', "
                "'size': 'leds', 'initial': 0}, "
                "'scratch': {'size': 'leds', 'initial': 0}, "
                "'output': {'reuse': 'shared.output'}}\n"
                "def run(device):\n"
                "    for zone in device.zones:\n"
                "        for led in zone.leds:\n"
                "            device.layers['state'][led.id] += 1\n"
                "            device.layers['scratch'][led.id] += 1\n"
                "            device.layers['output'][led.id] = "
                "device.layers['scratch'][led.id]\n"
                "    return device\n",
                encoding="utf-8",
            )
            (path / "state_reader.py").write_text(
                "LAYERS = {'state': {'reuse': 'shared.custom_state'}, "
                "'output': {'reuse': 'shared.output'}}\n"
                "def run(device):\n"
                "    for zone in device.zones:\n"
                "        for led in zone.leds:\n"
                "            assert device.layers['output'][led.id] == "
                "device.layers['state'][led.id]\n"
                "    return device\n",
                encoding="utf-8",
            )
            manager = EffectManager(devices, user_effects_dir=path)
            for device in (first_device, second_device):
                manager.register_device(device)
            devices.effect_manager = manager

            manager.run_effects(first_device)
            manager.run_effects(first_device)
            manager.run_effects(second_device)

            self.assertEqual(manager.get_layer(first_device, "custom_state"), [2])
            self.assertEqual(manager.get_layer(second_device, "custom_state"), [1])
            self.assertEqual(first_device.colors, [2])
            self.assertEqual(second_device.colors, [1])
            writer = manager.effects["state_writer"]
            first_private = manager._get_effect_layers(
                writer, first_device
            )["scratch"]
            second_private = manager._get_effect_layers(
                writer, second_device
            )["scratch"]
            self.assertEqual(first_private, [2])
            self.assertEqual(second_private, [1])
            self.assertIsNot(first_private, second_private)


class ApplyCorrectionTests(unittest.TestCase):
    def create_gradient_device(self):
        led = SimpleNamespace(id=0)
        device = SimpleNamespace(
            id=1,
            leds=[led],
            zones=[SimpleNamespace(leds=[led])],
        )
        first_color = RGBColor(255, 0, 0)
        second_color = RGBColor(0, 0, 255)
        devices = Devices()
        devices.add_device(device, first_color, second_color, 0.0)
        layers = devices.effect_manager.device_layers[device.id]["shared"]
        layers["base"] = [first_color]
        layers["target"] = [second_color]
        layers["timing"] = [3]
        layers["current"] = [4]
        return devices, device

    def test_hue_correction_rotates_hue_and_wraps(self):
        red = RGBColor(255, 0, 0)

        shifted_forward = ColorCorrection(hue_correction=120.0).apply(red)
        shifted_backward = ColorCorrection(hue_correction=-120.0).apply(red)
        full_rotation = ColorCorrection(hue_correction=360.0).apply(red)
        shifted_purple = ColorCorrection(hue_correction=-80.0).apply(RGBColor(82, 0, 176))

        self.assertEqual(
            (shifted_forward.red, shifted_forward.green, shifted_forward.blue),
            (0, 255, 0),
        )
        self.assertEqual(
            (shifted_backward.red, shifted_backward.green, shifted_backward.blue),
            (0, 0, 255),
        )
        self.assertEqual(
            (full_rotation.red, full_rotation.green, full_rotation.blue),
            (255, 0, 0),
        )
        self.assertEqual(
            (shifted_purple.red, shifted_purple.green, shifted_purple.blue),
            (0, 153, 176),
        )

    def test_color_index_correction_applies_before_blending(self):
        devices, device = self.create_gradient_device()
        devices.set_color_correction(
            device, zone_index=0, hue_correction=120.0, color_index=1
        )

        devices.effect_manager.run_effects(
            device,
            {"gradient_min_steps": 1, "gradient_max_steps": 4},
        )

        color = devices.get_layer(
            device, "output"
        )[0]
        self.assertEqual((color.red, color.green, color.blue), (0, 127, 127))

        devices, device = self.create_gradient_device()
        devices.set_color_correction(
            device, zone_index=0, hue_correction=120.0, color_index=2
        )

        devices.effect_manager.run_effects(
            device,
            {"gradient_min_steps": 1, "gradient_max_steps": 4},
        )

        color = devices.get_layer(
            device, "output"
        )[0]
        self.assertEqual((color.red, color.green, color.blue), (255, 0, 0))

    def test_zero_or_none_disables_correction_and_omission_keeps_legacy_scope(self):
        for color_index in (0, None):
            with self.subTest(color_index=color_index):
                devices, device = self.create_gradient_device()
                devices.set_color_correction(
                    device, zone_index=0, hue_correction=120.0, color_index=color_index
                )

                devices.effect_manager.run_effects(
                    device,
                    {"gradient_min_steps": 1, "gradient_max_steps": 4},
                )

                color = devices.get_layer(
                    device, "output"
                )[0]
                self.assertEqual((color.red, color.green, color.blue), (127, 0, 127))

        devices, device = self.create_gradient_device()
        devices.set_color_correction(device, zone_index=0, hue_correction=120.0)

        devices.effect_manager.run_effects(
            device,
            {"gradient_min_steps": 1, "gradient_max_steps": 4},
        )

        color = devices.get_layer(
            device, "output"
        )[0]
        self.assertEqual((color.red, color.green, color.blue), (127, 127, 0))


if __name__ == "__main__":
    unittest.main()
