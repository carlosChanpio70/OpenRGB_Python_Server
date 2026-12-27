"""Blend the shared base/target layers into the output layer."""

from addons.built_in_plugins.shared_effects import set_gradient_effect


LAYERS = {
    "base": {"reuse": "shared.base"},
    "target": {"reuse": "shared.target"},
    "timing": {"share": "timing", "size": "leds", "initial": None},
    "current": {"share": "current", "size": "leds", "initial": None},
    "output": {"share": "output", "size": "leds", "initial": None},
}


def run(device):
    led_ids = {
        led.id
        for zone in device.zones
        for led in zone.leds
    }
    set_gradient_effect(
        device,
        device.layers,
        ("base", "target", "timing", "current", "output"),
        device.context.get("gradient_min_steps", 1),
        device.context.get("gradient_max_steps", 4),
        led_ids=led_ids,
        correction_callback=lambda _device, color, position:
            device.apply_color_correction(color, position),
        palette=device.context["palette"],
    )
    final_position = device.context.get("final_position")
    primary_color = device.context.get("primary_color")
    if (
        final_position is not None
        and primary_color is not None
        and 0 <= final_position < len(device.layers["output"])
    ):
        device.layers["output"][final_position] = device.apply_color_correction(
            primary_color, final_position
        )
    return device
