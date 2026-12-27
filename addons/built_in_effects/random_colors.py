from addons.built_in_plugins.shared_effects import set_random_color


LAYERS = {
    "target": {"share": "target", "size": "leds", "initial": None},
}


def run(device):
    target = device.layers["target"]
    color1, color2, probability = device.context["palette"]
    for zone in device.zones:
        for led in zone.leds:
            if target[led.id] is None:
                target[led.id] = set_random_color(
                    color1, color2, probability
                )
    return device
