from typing import List, Optional

from openrgb.utils import RGBColor

from addons.built_in_plugins.shared_effects import interpolate_alpha, overlay_layers


LAYERS = {
    "overlay": {"size": "leds", "initial": None},
    "output": {"reuse": "shared.output"},
}


def set_volume(
    device,
    color1: RGBColor,
    color2: RGBColor,
    volume,
    zone_ids=None,
) -> list:
    """Create a volume-effect layer for all LEDs or the selected zones."""
    volume = max(0.0, min(1.0, float(volume)))
    if volume <= 0.001:
        return [None] * len(device.leds)

    colors: List[Optional[RGBColor]] = [None] * len(device.leds)
    if zone_ids is None:
        zones = list(getattr(device, "zones", []))
    else:
        zones = [
            zone for zone_index, zone in enumerate(getattr(device, "zones", []))
            if zone_index in zone_ids
        ]

    def volume_gradient(percent: float) -> RGBColor:
        color = RGBColor(color2.red, color2.green, color2.blue)
        setattr(color, "alpha", interpolate_alpha(color1, color2, percent))
        return color

    for zone in zones:
        leds = zone.leds[1:-1]
        size = len(leds)
        displayed_volume = size * volume
        filled_leds = int(displayed_volume)
        for position, led in enumerate(leds):
            if position < filled_leds:
                color = RGBColor(color2.red, color2.green, color2.blue)
                setattr(color, "alpha", getattr(color1, "alpha", 1.0))
                colors[led.id] = color
            elif position == filled_leds and displayed_volume > filled_leds:
                colors[led.id] = volume_gradient(displayed_volume - filled_leds)
            else:
                break

    return colors


def run(device):
    color1, color2, _ = device.context["palette"]
    overlay = set_volume(
        device,
        color1,
        color2,
        device.context.get("volume_level", 0.0),
    )
    device.layers["overlay"][:] = overlay
    overlay_layers(device.layers["output"], device.layers["overlay"])
    device.colors = device.layers["output"]
    return device
