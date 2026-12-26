# Contributing to OpenRGB Python Server

First of all, thank you for considering contributing to this project!

Contributions of all kinds are welcome, whether they involve fixing bugs, improving existing effects, adding support for new RGB devices, improving documentation, or suggesting new features.

The goal is to keep the project easy to maintain, extend, and use with different RGB hardware.

## Getting Started

Before contributing, make sure you have:

- Windows installed.
- Python installed.
- [OpenRGB](https://openrgb.org/) installed (needed for testing hardware-related changes).
- Git installed.

### 1. Fork the repository

Create your own fork of this repository on GitHub.

### 2. Clone your fork

```bash
git clone https://github.com/YOUR_USERNAME/OpenRGB_Python_Server.git
cd OpenRGB_Python_Server
```

### 3. Set up the development environment

Create and activate a virtual environment:

```bash
py -m venv .venv
.venv\Scripts\activate
```

Install the project dependencies:

```bash
python -m pip install -r requirements.txt
```

You are now ready to work on the project.

## Types of Contributions

Some examples of contributions that would be particularly useful:

- **Bug fixes:** Fix existing issues or improve reliability.
- **New lighting effects:** Implement new animations, gradients, or visual effects.
- **Device support:** Add support or custom configurations for additional RGB devices.
- **Audio visualization:** Improve existing audio-reactive effects or introduce new ones.
- **Performance improvements:** Reduce unnecessary updates and improve the efficiency of lighting calculations.
- **Documentation:** Improve explanations, examples, and installation instructions.
- **Suggestions:** Propose new features or improvements through GitHub Issues.

## Development Guidelines

When working on the codebase, please follow these general guidelines:

### Code Quality

- Follow standard Python conventions and use readable, descriptive names.
- Keep functions and classes focused on a single responsibility.
- Avoid unnecessary dependencies.
- Handle potential errors gracefully.
- Add comments or docstrings when they help explain non-obvious behavior.

### Project Structure

Try to keep new functionality organized within the existing `addons/` structure.

For example:

- `color.py` – Color management and color corrections.
- `devices.py` – Device handling and LED effect layers.
- `effects.py` – Lighting effects and color generation.
- `volume.py` – Audio monitoring and volume-related functionality.

The main application should primarily coordinate these components rather than contain all their implementation details.

### Device Compatibility

When adding support for new hardware:

- Avoid assuming all devices have the same LED layout.
- Account for differences in LED zones and device configurations.
- Prefer using device information provided by the OpenRGB SDK instead of relying on hardcoded LED counts.
- Document any device-specific configuration requirements.
- Include the device model and relevant zone information when reporting hardware-related bugs.

## Testing

Please test your changes before submitting a pull request.

The project uses Python's built-in `unittest` framework.

Run the existing test suite with:

```bash
python -m unittest discover -s tests
```

When introducing new functionality or fixing a bug, please add or update tests where appropriate.

Whenever possible, use mock devices and isolated tests rather than requiring physical RGB hardware. This makes it easier for other contributors to verify changes.

Changes involving actual OpenRGB hardware should also be tested manually when suitable hardware is available.

## Submitting Changes

### 1. Create a branch

Create a separate branch for your contribution.

For example:

```bash
git checkout -b feature/new-lighting-effect
```

Other examples:

- `fix/device-detection`
- `feature/new-device-support`
- `docs/update-installation-guide`

### 2. Make your changes

Keep changes focused and avoid mixing unrelated improvements into a single contribution.

### 3. Run the tests

Before submitting your changes, run:

```bash
python -m unittest discover -s tests
```

Make sure existing tests continue to pass.

### 4. Commit your changes

Use clear and descriptive commit messages.

For example:

```bash
git add .
git commit -m "Add support for new RGB device"
```

### 5. Push your branch

```bash
git push origin feature/new-lighting-effect
```

### 6. Open a Pull Request

Open a pull request against the `main` branch of the original repository.

Please include:

- A clear description of what you changed.
- Why the change is useful.
- Any relevant issues your contribution addresses.
- Tests performed and their results.
- Hardware models tested, when applicable.

For visual changes, screenshots or short recordings are appreciated.

## Reporting Bugs

Found something that isn't working correctly?

Please open a [GitHub Issue](https://github.com/carlosChanpio70/OpenRGB_Python_Server/issues).

When reporting a bug, include as much relevant information as possible:

- A description of the problem.
- Steps to reproduce it.
- Expected behavior.
- Actual behavior.
- Python version and operating system.
- OpenRGB version.
- Relevant hardware models.
- Error messages or logs, when available.

Please remove sensitive information from logs before sharing them.

## Feature Requests

Have an idea for a new feature or improvement?

Feature requests are welcome!

Open a GitHub Issue describing:

- What you would like to see added.
- Why you think it would be useful.
- How you imagine it working.

Discussion and feedback are appreciated before major changes are implemented.

## License

By contributing to this repository, you agree that your contributions will be distributed under the project's [MIT License](LICENSE).

Please ensure that any third-party code you introduce is compatible with the project's license and that applicable attribution notices are preserved.

---

Thank you for helping improve OpenRGB Python Server!

Every contribution, no matter how small, is appreciated.
