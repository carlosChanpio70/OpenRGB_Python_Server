# OpenRGB Python Server

A Python-based RGB lighting controller that connects to [OpenRGB](https://openrgb.org/) and manages LED effects on compatible hardware.

The project uses the OpenRGB SDK through [`openrgb-python`](https://github.com/jath03/openrgb-python) to control RGB devices, generate animated color gradients, and create audio-reactive lighting effects.

Despite the repository name, this project does not implement its own network or HTTP server. It is a Python application that connects to the SDK server provided by OpenRGB.

## Features

- **Animated RGB effects:** Generates smooth, randomized color transitions across device LEDs.
- **Seasonal color schemes:** Automatically switches between purple and white for most of the year and red and yellow during November and December.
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

The application automatically selects its color palette based on the current month:

| Period | Primary color | Secondary color |
|---|---|---|
| January – October | Purple | White |
| November – December | Red | Yellow |

The colors are used to generate randomized LED patterns and animated gradients.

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
- `global_hue_correction` applies hue rotation in degrees to all device zones
  when set to a number. Device- and zone-specific values override it.
- `device_hue_corrections` maps device names to hue corrections.
- `zone_hue_corrections` maps device names to zone-name/correction objects.
- `jrainbow_hue_correction` preserves the existing default behavior when no
  global, device, or zone correction is configured: zones containing
  `JRAINBOW` receive this correction.

Hue corrections continue to apply to the secondary palette color, matching the
existing correction behavior. Setting `global_hue_correction` to `0` disables
the default JRAINBOW-specific correction and leaves all zones unshifted unless
overridden.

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
│   ├── devices.py       # Device management and LED effect layers
│   ├── effects.py       # Gradient, random color and volume effects
│   └── volume.py        # Windows system audio monitoring
│
└── tests/
    ├── test_rgb.py      # Tests for the main RGB controller
    ├── test_devices.py  # Tests for device and color correction logic
    └── test_effects.py  # Tests for lighting effects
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
