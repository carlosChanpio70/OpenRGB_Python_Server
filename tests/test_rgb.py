import importlib.util
import unittest
from importlib.machinery import SourceFileLoader
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch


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
            rgb.color_selector()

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
            rgb.color_selector()

        colors = [color.get_color() for color in rgb.colors]
        self.assertEqual(
            [(color.red, color.green, color.blue) for color in colors],
            [(82, 0, 176), (255, 255, 255)],
        )


if __name__ == "__main__":
    unittest.main()
