import copy
import importlib.util
import inspect
from pathlib import Path
import sys

from .settings import DEFAULT_DEVICE_EFFECTS


_LEGACY_SHARED_LAYERS = {
    "base": "base",
    "target": "target",
    "timing": "timing",
    "current": "current",
    "final": "output",
    "output": "output",
    "gradient": "output",
}


class _EffectDevice:
    def __init__(self, device, layers, zones, context, correction_callback):
        object.__setattr__(self, "_device", device)
        object.__setattr__(self, "layers", layers)
        object.__setattr__(self, "_zones", zones)
        object.__setattr__(self, "context", context)
        object.__setattr__(self, "apply_color_correction", correction_callback)

    def __getattr__(self, name):
        if name == "zones":
            return self._zones
        return getattr(self._device, name)

    def __setattr__(self, name, value):
        if name in {
            "_device",
            "layers",
            "_zones",
            "context",
            "apply_color_correction",
        }:
            object.__setattr__(self, name, value)
        else:
            setattr(self._device, name, value)


class EffectManager:
    """Load effects, resolve device pipelines, and manage per-device layers."""

    def __init__(
        self,
        devices,
        user_effects_dir=None,
        user_plugins_dir=None,
    ) -> None:
        self.devices = devices
        addon_dir = Path(__file__).resolve().parent
        self.effect_dirs = [
            ("built_in_effects", addon_dir / "built_in_effects"),
            ("built_in_plugins", addon_dir / "built_in_plugins"),
            ("user_effects", addon_dir / "user_effects"),
            ("user_plugins", addon_dir / "user_plugins"),
        ]
        if user_effects_dir is not None:
            self.effect_dirs.append(
                ("custom_user_effects", Path(user_effects_dir))
            )
        if user_plugins_dir is not None:
            self.effect_dirs.append(
                ("custom_user_plugins", Path(user_plugins_dir))
            )

        self.effects = self._load_effects()
        self.shared_layer_specs = self._collect_shared_layers()
        self._validate_layer_references()
        self.shared_layer_names = tuple(self.shared_layer_specs)
        self.device_layers = {}

    def _load_effects(self):
        effects = {}
        for category, effect_dir in self.effect_dirs:
            if not effect_dir.exists():
                continue
            for path in sorted(effect_dir.glob("*.py")):
                if path.name.startswith("_") or path.name == "__init__.py":
                    continue
                effect_name = path.stem.casefold().replace("-", "_")
                if effect_name in effects:
                    raise ValueError("duplicate effect: {0}".format(effect_name))
                module_name = "openrgb_effect_{0}_{1}".format(
                    category, path.stem
                )
                spec = importlib.util.spec_from_file_location(module_name, path)
                if spec is None or spec.loader is None:
                    raise ImportError("cannot load effect: {0}".format(path))
                module = importlib.util.module_from_spec(spec)
                sys.modules[module_name] = module
                try:
                    spec.loader.exec_module(module)
                    if (
                        category == "built_in_plugins"
                        and getattr(module, "PLUGIN_KIND", None) == "library"
                    ):
                        continue
                    if not callable(getattr(module, "run", None)):
                        raise ValueError(
                            "{0} must define a callable run(device)".format(
                                path.name
                            )
                        )
                    self._validate_effect(path, module)
                except Exception:
                    sys.modules.pop(module_name, None)
                    raise

                effects[effect_name] = module
        return effects

    def _validate_effect(self, path, module):
        parameters = tuple(inspect.signature(module.run).parameters.values())
        if (
            len(parameters) != 1
            or parameters[0].kind
            not in (
                inspect.Parameter.POSITIONAL_ONLY,
                inspect.Parameter.POSITIONAL_OR_KEYWORD,
            )
        ):
            raise ValueError(
                "{0}.run must accept exactly one device argument".format(
                    path.name
                )
            )

        declarations = getattr(module, "LAYERS", {})
        if not isinstance(declarations, dict):
            raise ValueError("{0}.LAYERS must be a dictionary".format(path.name))
        for layer_name, declaration in declarations.items():
            if not isinstance(layer_name, str) or not layer_name:
                raise ValueError("effect layer names must be non-empty strings")
            self._validate_layer_declaration(path, declaration)

    @staticmethod
    def _validate_layer_declaration(path, declaration):
        if isinstance(declaration, str):
            declaration = {"reuse": declaration}
        if not isinstance(declaration, dict):
            raise ValueError(
                "{0}.LAYERS declarations must be objects or shared-layer names"
                .format(path.name)
            )
        if "reuse" in declaration:
            if set(declaration) != {"reuse"} or not isinstance(
                declaration["reuse"], str
            ):
                raise ValueError(
                    "reused layer declarations only accept a shared-layer name"
                )
            return
        if "share" in declaration:
            allowed = {"share", "size", "initial"}
            if (
                set(declaration) - allowed
                or not isinstance(declaration["share"], str)
                or not declaration["share"]
                or declaration.get("size", "leds") != "leds"
            ):
                raise ValueError(
                    "shared layers require a name and size='leds'"
                )
            return
        if (
            set(declaration) - {"size", "initial"}
            or declaration.get("size", "leds") != "leds"
        ):
            raise ValueError(
                "private layers must use size='leds' and optional initial"
            )

    def _collect_shared_layers(self):
        shared_layers = {}
        for module in self.effects.values():
            for declaration in getattr(module, "LAYERS", {}).values():
                if isinstance(declaration, dict) and "share" in declaration:
                    name = declaration["share"]
                    if name in shared_layers:
                        raise ValueError("duplicate shared layer: {0}".format(name))
                    shared_layers[name] = {
                        "initial": copy.deepcopy(declaration.get("initial")),
                    }
        return shared_layers

    def _resolve_shared_name(self, layer_name):
        if layer_name.startswith("shared."):
            return layer_name[len("shared."):]
        return _LEGACY_SHARED_LAYERS.get(layer_name, layer_name)

    def _validate_layer_references(self):
        for module in self.effects.values():
            for declaration in getattr(module, "LAYERS", {}).values():
                if isinstance(declaration, str):
                    reference = declaration
                elif isinstance(declaration, dict):
                    reference = declaration.get("reuse")
                else:
                    reference = None
                if reference is None:
                    continue
                shared_name = self._resolve_shared_name(reference)
                if shared_name not in self.shared_layer_specs:
                    raise ValueError(
                        "unknown shared layer: {0}".format(reference)
                    )

    def register_device(self, device):
        if device.id in self.device_layers:
            return
        shared = {
            name: [
                copy.deepcopy(spec["initial"])
                for _ in device.leds
            ]
            for name, spec in self.shared_layer_specs.items()
        }
        self.device_layers[device.id] = {
            "shared": shared,
            "private": {},
        }

    def get_layer(self, device, layer_name):
        self.register_device(device)
        shared_name = self._resolve_shared_name(layer_name)
        if shared_name not in self.shared_layer_specs:
            raise KeyError("unknown shared layer: {0}".format(layer_name))
        return self.device_layers[device.id]["shared"][shared_name]

    def set_layer(self, device, layer_name, layer):
        self.register_device(device)
        shared_name = self._resolve_shared_name(layer_name)
        if shared_name not in self.shared_layer_specs:
            raise KeyError("unknown shared layer: {0}".format(layer_name))
        self.device_layers[device.id]["shared"][shared_name] = layer

    def _get_effect_layers(self, module, device):
        self.register_device(device)
        device_layers = self.device_layers[device.id]
        layers = {}
        for layer_name, declaration in getattr(module, "LAYERS", {}).items():
            if isinstance(declaration, str):
                declaration = {"reuse": declaration}
            if "reuse" in declaration:
                shared_name = self._resolve_shared_name(declaration["reuse"])
                layers[layer_name] = device_layers["shared"][shared_name]
            elif "share" in declaration:
                layers[layer_name] = device_layers["shared"][
                    declaration["share"]
                ]
            else:
                key = (module.__name__, layer_name)
                if key not in device_layers["private"]:
                    initial = copy.deepcopy(declaration.get("initial"))
                    device_layers["private"][key] = [
                        copy.deepcopy(initial) for _ in device.leds
                    ]
                layers[layer_name] = device_layers["private"][key]
        return layers

    def _run_effect_module(self, effect_name, device, zones, context):
        module = self.effects[effect_name]
        effect_context = dict(context)
        effect_context["palette"] = self.devices.get_colors(device)
        correction_callback = lambda color, position: (
            self.devices._apply_all_corrections_to_color(
                device,
                color,
                position,
                self.devices._get_color_index(device, color),
            )
        )
        device_view = _EffectDevice(
            device,
            self._get_effect_layers(module, device),
            [device.zones[index] for index in sorted(zones)],
            effect_context,
            correction_callback,
        )
        result = module.run(device_view)
        if result is not device_view:
            raise TypeError(
                "{0}.run must return the device it was given".format(effect_name)
            )
        return device_view._device

    def _resolve_zones(self, device, zones) -> set:
        if zones is None:
            return set(range(len(device.zones)))
        if isinstance(zones, str):
            zones = [zones]
        elif isinstance(zones, int):
            zones = [zones]
        if not isinstance(zones, (list, tuple)):
            raise ValueError("zones must be a zone name, index, or list")

        resolved = set()
        for zone in zones:
            if isinstance(zone, str):
                normalized = zone.strip().casefold()
                if normalized in ("all", "*"):
                    return set(range(len(device.zones)))
                matches = [
                    index
                    for index, item in enumerate(device.zones)
                    if getattr(item, "name", "").casefold() == normalized
                ]
                if not matches:
                    raise ValueError("unknown zone name: {0}".format(zone))
                resolved.update(matches)
            elif isinstance(zone, int):
                if zone < 0 or zone >= len(device.zones):
                    raise ValueError("invalid zone_index: {0}".format(zone))
                resolved.add(zone)
        return resolved

    def _resolve_effect_entries(self, device):
        device_name = getattr(device, "name", "")
        device_type = getattr(device, "type", None)
        type_name = getattr(device_type, "name", None)
        configured_effects = self.devices.device_effects

        if device_name and device_name in configured_effects:
            entries = configured_effects[device_name]
        elif type_name and type_name in configured_effects:
            entries = configured_effects[type_name]
        elif str(device_type) in configured_effects:
            entries = configured_effects[str(device_type)]
        elif "*" in configured_effects:
            entries = configured_effects["*"]
        else:
            entries = DEFAULT_DEVICE_EFFECTS.get(
                type_name, DEFAULT_DEVICE_EFFECTS["*"]
            )
        return [
            {"effect": entry, "zones": None, "enabled": True}
            if isinstance(entry, str)
            else entry
            for entry in entries
        ]

    def run_effects(self, device, context=None):
        """Run this device's configured effect pipeline in order."""
        context = context or {}
        self.register_device(device)
        for entry in self._resolve_effect_entries(device):
            if isinstance(entry, str):
                entry = {"effect": entry, "zones": None, "enabled": True}
            if not entry.get("enabled", True):
                continue
            effect_name = entry["effect"].strip().casefold().replace("-", "_")
            effect_name = {
                "gradient": "gradient_blend",
                "set_gradient": "gradient_blend",
                "set_volume": "volume",
            }.get(effect_name, effect_name)
            zones = self._resolve_zones(device, entry.get("zones"))
            if effect_name in {
                "apply",
                "apply_final",
                "apply_final_layer",
            }:
                continue
            if effect_name not in self.effects:
                raise ValueError(
                    "unknown device effect: {0}".format(entry["effect"])
                )
            device = self._run_effect_module(
                effect_name, device, zones, context
            )
        device.colors = self.get_layer(device, "output")
        return device
