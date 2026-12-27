LAYERS = {
    "base": {"share": "base", "size": "leds", "initial": None},
}


def run(device):
    base = device.layers["base"]
    color = device.context["palette"][0]
    for zone in device.zones:
        for led in zone.leds:
            if base[led.id] is None:
                base[led.id] = color
    return device
