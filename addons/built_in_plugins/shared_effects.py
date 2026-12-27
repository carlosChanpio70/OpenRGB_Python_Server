import random

from openrgb.utils import RGBColor


PLUGIN_KIND = "library"


def interpolate_alpha(color1: RGBColor, color2: RGBColor, progress: float) -> float:
    alpha1 = getattr(color1, "alpha", 1.0)
    alpha2 = getattr(color2, "alpha", 1.0)
    return alpha1 * (1 - progress) + alpha2 * progress


def set_random_color(
    color1: RGBColor, color2: RGBColor, probability: float
) -> RGBColor:
    return color2 if random.random() < probability else color1


def overlay_layers(base_layer, overlay_layer) -> None:
    for index, overlay in enumerate(overlay_layer):
        if overlay is None:
            continue

        base = base_layer[index]
        overlay_alpha = max(
            0.0, min(1.0, float(getattr(overlay, "alpha", 1.0)))
        )
        base_alpha = (
            0.0
            if base is None
            else max(0.0, min(1.0, float(getattr(base, "alpha", 1.0))))
        )
        output_alpha = overlay_alpha + base_alpha * (1.0 - overlay_alpha)
        if output_alpha == 0.0:
            blended = RGBColor(0, 0, 0)
        else:
            base_red = 0 if base is None else base.red
            base_green = 0 if base is None else base.green
            base_blue = 0 if base is None else base.blue
            blended = RGBColor(
                int(
                    (
                        overlay.red * overlay_alpha
                        + base_red * base_alpha * (1.0 - overlay_alpha)
                    )
                    / output_alpha
                ),
                int(
                    (
                        overlay.green * overlay_alpha
                        + base_green * base_alpha * (1.0 - overlay_alpha)
                    )
                    / output_alpha
                ),
                int(
                    (
                        overlay.blue * overlay_alpha
                        + base_blue * base_alpha * (1.0 - overlay_alpha)
                    )
                    / output_alpha
                ),
            )
        setattr(blended, "alpha", output_alpha)
        base_layer[index] = blended


def set_gradient_effect(
    device,
    layers,
    layer_names,
    min_steps: int,
    max_steps: int,
    led_ids=None,
    correction_callback=None,
    palette=None,
):
    """Advance gradient state and produce the final gradient layer."""
    base = layers[layer_names[0]]
    target = layers[layer_names[1]]
    timing = layers[layer_names[2]]
    current = layers[layer_names[3]]
    color1, color2, probability = palette

    positions = (
        set(led_ids)
        if led_ids is not None
        else {led.id for zone in device.zones for led in zone.leds}
    )

    if all(current[position] is None for position in positions):
        for position in positions:
            random_timing = random.randint(min_steps, max_steps)
            current[position] = random_timing
            timing[position] = random_timing
    else:
        for position in positions:
            if current[position] is None:
                random_timing = random.randint(min_steps, max_steps)
                current[position] = random_timing
                timing[position] = random_timing
                continue
            timing[position] -= 1
            if timing[position] < 0:
                new_timing = random.randint(min_steps, max_steps)
                current[position] = new_timing
                timing[position] = new_timing
                base[position] = target[position]
                target[position] = set_random_color(
                    color1, color2, probability
                )

    def correct(color, position):
        if correction_callback is None:
            return color
        return correction_callback(device, color, position)

    def calculate(c1, c2, pct, position):
        c1 = correct(c1, position)
        c2 = correct(c2, position)
        progress = 1 - pct / 100
        color = RGBColor(
            int(c1.red * (1 - progress) + c2.red * progress),
            int(c1.green * (1 - progress) + c2.green * progress),
            int(c1.blue * (1 - progress) + c2.blue * progress),
        )
        setattr(color, "alpha", interpolate_alpha(c1, c2, progress))
        return color

    final_layer = layers[layer_names[4]]
    for position in positions:
        if current[position] == timing[position]:
            final_layer[position] = correct(base[position], position)
        else:
            pct = 100 * (timing[position] / current[position])
            final_layer[position] = calculate(
                base[position],
                target[position],
                pct,
                position,
            )
