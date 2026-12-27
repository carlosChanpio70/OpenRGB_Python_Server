# OpenRGB Python Server

A Python-based RGB lighting controller that connects to [OpenRGB](https://openrgb.org/) and manages LED effects on compatible hardware.

The project uses the OpenRGB SDK through [`openrgb-python`](https://github.com/jath03/openrgb-python) to control RGB devices, generate animated color gradients, and create audio-reactive lighting effects.

Despite the repository name, this project does not implement its own network or HTTP server. It is a Python application that connects to the SDK server provided by OpenRGB.

## Features

- **Animated RGB effects:** Generates smooth, randomized color transitions across device LEDs.
- **Configurable color schemes:** Supports a default palette and month-specific palette overrides.
- **Audio-reactive lighting:** Uses Windows audio peak levels to create a volume indicator using RGB LEDs.
- **Device-specific customization:** Supports custom color corrections and effects for particular devices and LED zones.
- **Automatic device detection:** Connects to OpenRGB and initializes the detected RGB devices.
- **Configurable updates:** Refreshes lighting effects at a configurable frame rate.

## How It Works

The application communicates with OpenRGB through its SDK interface.

Once started, it detects the available RGB devices, initializes their lighting modes, and continuously updates their LED colors.

The lighting system uses multiple layers to generate its effects. These layers are combined to produce animated gradients and additional effects, such as the audio-reactive volume indicator.

### Device-Type Effects

Devices are grouped automatically using their OpenRGB device type:

| Device ID | OpenRGB type | Effect |
|---|---|---|
| `DRAM` | `DRAM` | Audio-reactive lighting that represents the current system audio volume. |
| `MOTHERBOARD` | `MOTHERBOARD` | Applies a custom color to the first LED. |
| Other detected devices | Other device types | Animated gradients using the active color palette. |

All devices OpenRGB reports as DRAM or motherboard are automatically assigned to
the corresponding ID, so multiple devices of either type are supported.

### Color Schemes

The `ColorScheme` addon combines two read-only prebuilt yearly schedules:

- `Seasons`: palettes for the local hemisphere's seasons. The hemisphere is
  inferred from the operating system's time-zone name; unrecognized names
  default to the northern hemisphere.
- `Holidays`: orange and purple for Halloween (October 25–31), and red and green
  for Christmas (December 1–26).

Yearly schedules use inclusive month/day ranges, including ranges that cross
New Year's Day. The default priority is Holidays, then Seasons, so seasonal
colors fill dates that have no holiday entry. Custom schedules remain editable;
the prebuilt schedules are not included in the editable settings.

### Audio Visualization

The project includes a Windows audio monitor implemented using `pycaw`.

It reads the system audio output's peak level and converts it into an LED-based volume indicator.

As the audio volume increases, more LEDs illuminate, creating a simple audio-reactive lighting effect.

## Requirements

- Windows
- Python
- [OpenRGB](https://openrgb.org/) installed and running
- OpenRGB SDK server enabled
- Compatible RGB hardware detected by OpenRGB

Python dependencies are listed in `requirements.txt`.

## Installation

### 1. Clone the repository

```bash
git clone https://github.com/carlosChanpio70/OpenRGB_Python_Server.git
cd OpenRGB_Python_Server
```

### 2. Create a virtual environment

```bash
py -m venv .venv
```

### 3. Activate the virtual environment

```bash
.venv\Scripts\activate
```

### 4. Install dependencies

```bash
python -m pip install -r requirements.txt
```

## Running

Before starting the application, make sure OpenRGB is running and its SDK server is enabled.

You can launch the application using:

```bash
python RGB.pyw
```

Alternatively, run:

```bash
run.bat
```

The batch file launches the application using the Python interpreter inside the `.venv` directory.

## Configuration

The application creates a `settings.json` file on first launch. It can be edited
directly or later by a GUI; no GUI is included yet.

- `fps` controls the lighting update frequency.
- `updates_per_second` derives the gradient duration from `fps`. The average
  number of frames per transition is `fps // updates_per_second`; each LED
  receives a randomized duration from one frame below to one frame above that
  value (with a minimum of one frame).
- `global_hue_correction` applies hue rotation in degrees to all device zones.
  Device- and zone-specific values override it.
- `device_hue_corrections` maps device names to hue corrections.
- `zone_hue_corrections` maps device names to zone-name/correction objects.
- `device_effects` maps device names or OpenRGB device types to ordered effect
  lists. Each entry can be an effect name or an object containing `effect`,
  `zones`, and optional `enabled`. The four default pipeline effects are
  `base_color`,
  `random_colors`, `gradient_blend`, and `volume`. Zones can be names, indexes,
  or `["all"]`/`"*"`; `"all"` is the default. The effect manager automatically
  sends the shared output layer to the device after running configured effects.
  Defaults use the first three effects for most devices and add `volume` for
  DRAM devices. The previous names `gradient`, `set_gradient`, and
  `set_volume` remain accepted as aliases. An empty `device_effects` object
  uses these defaults.
- `active_yearly_schedules` lists prebuilt or custom schedule names in priority
  order. The first
  schedule with a matching date wins; a schedule with no match falls through to
  the next one. The default order is `["Holidays", "Seasons"]`.
- `custom_yearly_schedules` contains user-editable schedules. Each schedule is a
  list of entries with a `name`, inclusive `start_date` and `end_date` in
  `MM-DD` format, and a two-color hex `palette`. Later matching entries within
  a schedule override earlier ones.
- `default_palette` supplies the colors when no schedule entry matches.

To add a custom schedule, add a named entry to `custom_yearly_schedules` and
place its key in `active_yearly_schedules` at the desired priority. If no active
schedule has a matching date, `default_palette` is used so a palette is always
available.

Example device effect configuration:

```json
"device_effects": {
  "Keyboard": [
    {"effect": "base_color", "zones": "all"},
    {"effect": "random_colors", "zones": "Left"},
    {"effect": "gradient_blend", "zones": ["Left", "Right"]}
  ],
  "DRAM": [
    {"effect": "base_color", "zones": "all"},
    {"effect": "random_colors", "zones": "all"},
    {"effect": "gradient_blend", "zones": "all"},
    {"effect": "volume", "zones": [0]}
  ]
}
```

### Custom Python Effects

Put a `.py` effect in `addons/user_effects/` or a plugin in
`addons/user_plugins/`. Each module defines `run(device)` and returns the
device view it receives. The view exposes the usual device attributes, the
configured `zones`, a `layers` mapping, and effect `context`. The effect
manager loads built-in and user modules, selects pipelines by device name or
OpenRGB device type, and runs each device's configured effects in list order.
Only load scripts you trust, since Python effect files can execute arbitrary
code.

Declare layers in the same file with `LAYERS`. To create a shared per-device
layer that other effects can reuse, declare it once with
`{"share": "animation", "size": "leds", "initial": None}`. Another effect can
request it with `{"reuse": "shared.animation"}`. A private per-device layer
uses `{"size": "leds", "initial": None}`. The built-in effects and plugins use
the same declarations; reusable gradient, random-color, and overlay helpers
are provided by `addons/built_in_plugins/shared_effects.py`. The bundled
`addons/user_effects/example_effect.py` demonstrates shared and private layers.

Configure a custom effect or plugin by using its file name without `.py` as
the effect name in `device_effects`, for example:

```json
"Keyboard": [
  {"effect": "example_effect", "zones": ["Left", "Right"]}
]
```

Hue corrections continue to apply to the secondary palette color, matching the
existing correction behavior. The default hue correction is `0` for all devices
and zones unless overridden.

## Project Structure

```text
OpenRGB_Python_Server/
│
├── RGB.pyw              # Main application and OpenRGB controller
├── run.bat              # Windows launcher
├── requirements.txt     # Python dependencies
│
├── addons/
│   ├── color.py         # Color management and color correction
│   ├── color_scheme.py  # Configurable yearly schedules and color palettes
│   ├── devices.py       # Device management and color correction
│   ├── effect_manager.py # Loads and runs per-device effect pipelines
│   ├── built_in_effects/ # Base color, random colors, and gradient blending
│   ├── built_in_plugins/ # Volume and shared effect helpers
│   ├── user_effects/    # User-provided effects
│   ├── user_plugins/    # User-provided plugins
│   └── volume.py        # Windows system audio monitoring
│
└── tests/
    ├── test_rgb.py      # Tests for the controller and color schemes
    ├── test_devices.py  # Tests for device and color correction logic
    ├── test_effects.py  # Tests for lighting effects
    └── test_settings.py # Tests for settings validation and persistence
```

## Running Tests

The project includes unit tests for its color management, device handling, and lighting effects.

Run the test suite from the repository root:

```bash
python -m unittest discover -s tests
```

## Dependencies

The main libraries used by this project are:

- **openrgb-python:** Communication with the OpenRGB SDK.
- **pycaw:** Access to Windows audio peak levels.
- **comtypes:** Windows COM interface support.
- **numpy:** Numerical operations.

See `requirements.txt` for the complete dependency list and pinned versions.

## License

This project is licensed under the MIT License.
See the [LICENSE](LICENSE) file for details.
