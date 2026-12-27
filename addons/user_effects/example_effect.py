"""Copy this file to create a custom user effect."""

LAYERS = {
    "output": {"reuse": "shared.output"},
    "scratch": {"size": "leds", "initial": None},
}


def run(device):
    """The runner passes a device view with .layers and expects it back."""
    device.colors = device.layers["output"]
    return device
