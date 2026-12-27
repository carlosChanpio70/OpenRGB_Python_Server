from typing import Optional

from openrgb.utils import RGBColor

from .color import ColorCorrection
from .effect_manager import EffectManager


class Devices:
    """Register devices and manage their shared effect layers."""

    def __init__(self, settings=None, device_effects=None) -> None:
        self.settings = settings
        self.device_effects = (
            device_effects
            if device_effects is not None
            else getattr(settings, "device_effects", {}) if settings is not None
            else {}
        )
        self.device_list = []
        self.colors = {}
        self.color_corrections = {}
        self.effect_manager = EffectManager(self)

    def set_layer(self, device, layer_name: str, layer: list) -> None:
        self.effect_manager.set_layer(device, layer_name, layer)

    def _get_corrections_for_position(self, device, position: int) -> list:
        records = self.color_corrections.get(device.id, [])
        applicable = []
        for pos, zidx, zname, correction in records:
            if pos == position:
                applicable.append(correction)
            elif pos is None:
                try:
                    zone = self._get_zone(device, zidx, zname)
                    if any(led.id == position for led in zone.leds):
                        applicable.append(correction)
                except ValueError:
                    pass
        return applicable

    def _get_color_index(
        self, device, color: RGBColor
    ) -> Optional[int]:
        for index, palette_color in enumerate(
            self.colors.get(device.id, [])[:2], start=1
        ):
            if color is palette_color:
                return index
        return None

    def _apply_all_corrections_to_color(
        self,
        device,
        color: RGBColor,
        position: int,
        color_index: Optional[int] = None,
    ) -> RGBColor:
        if color_index is None:
            color_index = self._get_color_index(device, color)
        for correction in self._get_corrections_for_position(device, position):
            if correction.applies_to(color_index):
                color = correction.apply(color)
        return color

    def _get_zone(self, device, zone_index=None, zone_name=None):
        if zone_index is not None:
            try:
                return device.zones[zone_index]
            except (IndexError, AttributeError):
                raise ValueError("invalid zone_index: {0}".format(zone_index))
        zone = next(
            (
                item
                for item in getattr(device, "zones", [])
                if getattr(item, "name", None) == zone_name
            ),
            None,
        )
        if zone is None:
            raise ValueError("invalid zone_name: {0}".format(zone_name))
        return zone

    def set_color_correction(
        self,
        device,
        position=None,
        zone_index=None,
        zone_name=None,
        hue_correction=0.0,
        saturation_correction=0.0,
        brightness_correction=0.0,
        color_index=ColorCorrection.ALL_COLORS,
    ):
        if sum([
            position is not None,
            zone_index is not None,
            zone_name is not None,
        ]) != 1:
            raise ValueError(
                "must specify exactly one of position, zone_index or zone_name"
            )
        correction = ColorCorrection(
            hue_correction,
            saturation_correction,
            brightness_correction,
            color_index,
        )
        record = (position, zone_index, zone_name, correction)
        self.color_corrections.setdefault(device.id, []).append(record)

    def get_colors(self, device) -> dict:
        return self.colors[device.id]

    def get_layer_names(self) -> list:
        return list(self.effect_manager.shared_layer_names)

    def get_layer(self, device, layer_name: str) -> list:
        return self.effect_manager.get_layer(device, layer_name)

    def get_device(self) -> list:
        return self.device_list

    def add_device(self, device, color1, color2, color_2_percentage) -> None:
        self.device_list.append(device)
        self.colors[device.id] = [color1, color2, color_2_percentage]
        self.effect_manager.register_device(device)
