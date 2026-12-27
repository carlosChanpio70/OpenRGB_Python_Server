import json
import math
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from string import hexdigits
from typing import Any, Dict, List, Tuple


DEFAULT_SETTINGS_PATH = Path(__file__).resolve().parents[1] / "settings.json"
PREBUILT_YEARLY_SCHEDULE_NAMES = ("Seasons", "Holidays")
DEFAULT_DEVICE_EFFECTS = {
    "DRAM": [
        {"effect": "base_color", "zones": "all"},
        {"effect": "random_colors", "zones": "all"},
        {"effect": "gradient_blend", "zones": "all"},
        {"effect": "volume", "zones": "all"},
    ],
    "MOTHERBOARD": [
        {"effect": "base_color", "zones": "all"},
        {"effect": "random_colors", "zones": "all"},
        {"effect": "gradient_blend", "zones": "all"},
    ],
    "*": [
        {"effect": "base_color", "zones": "all"},
        {"effect": "random_colors", "zones": "all"},
        {"effect": "gradient_blend", "zones": "all"},
    ],
}


def _default_device_effects():
    return {
        device_name: [dict(effect) for effect in effects]
        for device_name, effects in DEFAULT_DEVICE_EFFECTS.items()
    }


def _validated_correction(value, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite number")
    correction = float(value)
    if not math.isfinite(correction):
        raise ValueError(f"{name} must be a finite number")
    return correction


def _validated_palette(value, name: str) -> Tuple[str, str]:
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        raise ValueError(f"{name} must contain exactly two hex colors")
    for color in value:
        if (
            not isinstance(color, str)
            or len(color) not in (7, 9)
            or color[0] != "#"
            or not all(character in hexdigits for character in color[1:])
        ):
            raise ValueError(f"{name} must contain valid #RRGGBB or #RRGGBBAA colors")
    return value[0], value[1]


def _validated_month_day(value, name: str) -> str:
    if (
        not isinstance(value, str)
        or len(value) != 5
        or value[2] != "-"
        or not value[:2].isdigit()
        or not value[3:].isdigit()
    ):
        raise ValueError(f"{name} must use MM-DD format")
    try:
        date(2000, int(value[:2]), int(value[3:]))
    except ValueError as error:
        raise ValueError(f"{name} must be a valid month and day") from error
    return value


@dataclass
class Settings:
    fps: int = 24
    updates_per_second: int = 4
    global_hue_correction: float = 0.0
    device_hue_corrections: Dict[str, float] = field(default_factory=dict)
    zone_hue_corrections: Dict[str, Dict[str, float]] = field(default_factory=dict)
    device_effects: Dict[str, List[Any]] = field(
        default_factory=_default_device_effects
    )
    default_palette: Tuple[str, str] = ("#5200b0", "#ffffff")
    active_yearly_schedules: List[str] = field(
        default_factory=lambda: ["Holidays", "Seasons"]
    )
    custom_yearly_schedules: Dict[str, List[Dict[str, Any]]] = field(
        default_factory=dict
    )

    def __post_init__(self) -> None:
        if type(self.fps) is not int or self.fps <= 0:
            raise ValueError("fps must be a positive integer")
        if (
            type(self.updates_per_second) is not int
            or not 1 <= self.updates_per_second <= self.fps
        ):
            raise ValueError("updates_per_second must be between 1 and fps")
        self.global_hue_correction = _validated_correction(
            self.global_hue_correction, "global_hue_correction"
        )

        if not isinstance(self.device_hue_corrections, dict):
            raise ValueError("device_hue_corrections must be an object")
        self.device_hue_corrections = {
            self._validate_name(device_name, "device name"): _validated_correction(
                correction, f"device_hue_corrections[{device_name!r}]"
            )
            for device_name, correction in self.device_hue_corrections.items()
        }
        if not isinstance(self.zone_hue_corrections, dict):
            raise ValueError("zone_hue_corrections must be an object")
        zone_hue_corrections = {}
        for device_name, zones in self.zone_hue_corrections.items():
            device_name = self._validate_name(device_name, "device name")
            if not isinstance(zones, dict):
                raise ValueError("each zone_hue_corrections entry must be an object")
            zone_hue_corrections[device_name] = {
                self._validate_name(zone_name, "zone name"): _validated_correction(
                    correction,
                    f"zone_hue_corrections[{device_name!r}][{zone_name!r}]",
                )
                for zone_name, correction in zones.items()
            }
        self.zone_hue_corrections = zone_hue_corrections
        if self.device_effects == {}:
            self.device_effects = _default_device_effects()
        self._validate_device_effects()
        self.default_palette = _validated_palette(
            self.default_palette, "default_palette"
        )
        self._validate_custom_yearly_schedules()

    def _validate_custom_yearly_schedules(self) -> None:
        if not isinstance(self.custom_yearly_schedules, dict):
            raise ValueError("custom_yearly_schedules must be an object")
        validated_schedules = {}
        required_fields = {"name", "start_date", "end_date", "palette"}
        for schedule_name, entries in self.custom_yearly_schedules.items():
            schedule_name = self._validate_name(schedule_name, "schedule name")
            if schedule_name.casefold() in {
                name.casefold() for name in PREBUILT_YEARLY_SCHEDULE_NAMES
            }:
                raise ValueError(f"{schedule_name} is a prebuilt, read-only schedule")
            if not isinstance(entries, list):
                raise ValueError(
                    f"custom_yearly_schedules[{schedule_name!r}] must be a list"
                )
            validated_entries = []
            for index, entry in enumerate(entries):
                entry_name = f"custom_yearly_schedules[{schedule_name!r}][{index}]"
                if not isinstance(entry, dict) or set(entry) != required_fields:
                    raise ValueError(
                        f"{entry_name} must contain name, start_date, end_date, and palette"
                    )
                validated_entries.append(
                    {
                        "name": self._validate_name(entry["name"], "schedule entry name"),
                        "start_date": _validated_month_day(
                            entry["start_date"], f"{entry_name}.start_date"
                        ),
                        "end_date": _validated_month_day(
                            entry["end_date"], f"{entry_name}.end_date"
                        ),
                        "palette": _validated_palette(
                            entry["palette"], f"{entry_name}.palette"
                        ),
                    }
                )
            validated_schedules[schedule_name] = validated_entries
        self.custom_yearly_schedules = validated_schedules
        if not isinstance(self.active_yearly_schedules, list):
            raise ValueError("active_yearly_schedules must be a priority-ordered list")
        if any(
            not isinstance(schedule_name, str)
            for schedule_name in self.active_yearly_schedules
        ):
            raise ValueError("active_yearly_schedules must contain schedule names")
        if len(set(self.active_yearly_schedules)) != len(self.active_yearly_schedules):
            raise ValueError("active_yearly_schedules cannot contain duplicates")
        if any(
            schedule_name not in PREBUILT_YEARLY_SCHEDULE_NAMES
            and schedule_name not in self.custom_yearly_schedules
            for schedule_name in self.active_yearly_schedules
        ):
            raise ValueError(
                "active_yearly_schedules must name configured schedules"
            )

    @staticmethod
    def _validate_name(name, label: str) -> str:
        if not isinstance(name, str) or not name:
            raise ValueError(f"{label} must be a non-empty string")
        return name

    def _validate_device_effects(self) -> None:
        if not isinstance(self.device_effects, dict):
            raise ValueError("device_effects must be an object")
        validated = {}
        for device_name, entries in self.device_effects.items():
            device_name = self._validate_name(device_name, "device name")
            if not isinstance(entries, list):
                raise ValueError(
                    f"device_effects[{device_name!r}] must be a list"
                )
            validated_entries = []
            for index, entry in enumerate(entries):
                label = f"device_effects[{device_name!r}][{index}]"
                if isinstance(entry, str):
                    entry = {"effect": entry}
                if not isinstance(entry, dict):
                    raise ValueError(f"{label} must be an effect name or object")
                unknown = set(entry) - {"effect", "name", "zones", "enabled"}
                if unknown:
                    raise ValueError(
                        f"{label} has unknown fields: " + ", ".join(sorted(unknown))
                    )
                effect_name = entry.get("effect", entry.get("name"))
                if not isinstance(effect_name, str) or not effect_name:
                    raise ValueError(f"{label}.effect must be a non-empty string")
                zones = entry.get("zones")
                if zones is not None and not isinstance(zones, (str, int, list, tuple)):
                    raise ValueError(f"{label}.zones must be a zone name, index, or list")
                if isinstance(zones, list):
                    if any(not isinstance(zone, (str, int)) for zone in zones):
                        raise ValueError(f"{label}.zones must contain names or indices")
                if "enabled" in entry and not isinstance(entry["enabled"], bool):
                    raise ValueError(f"{label}.enabled must be a boolean")
                validated_entries.append({
                    "effect": effect_name,
                    "zones": zones,
                    "enabled": entry.get("enabled", True),
                })
            validated[device_name] = validated_entries
        self.device_effects = validated

    @property
    def gradient_steps(self) -> Tuple[int, int]:
        """Return step bounds derived from frame rate with a one-step variation."""
        average_steps = max(1, self.fps // self.updates_per_second)
        return max(1, average_steps - 1), average_steps + 1

    def get_hue_correction(self, device_name: str, zone_name: str) -> float:
        zone_corrections = self.zone_hue_corrections.get(device_name, {})
        if zone_name in zone_corrections:
            return zone_corrections[zone_name]
        if device_name in self.device_hue_corrections:
            return self.device_hue_corrections[device_name]
        return self.global_hue_correction

    def to_dict(self) -> dict:
        return {
            "fps": self.fps,
            "updates_per_second": self.updates_per_second,
            "global_hue_correction": self.global_hue_correction,
            "device_hue_corrections": self.device_hue_corrections,
            "zone_hue_corrections": self.zone_hue_corrections,
            "device_effects": self.device_effects,
            "default_palette": self.default_palette,
            "active_yearly_schedules": self.active_yearly_schedules,
            "custom_yearly_schedules": self.custom_yearly_schedules,
        }

    @classmethod
    def from_dict(cls, values: dict) -> "Settings":
        if not isinstance(values, dict):
            raise ValueError("settings file must contain a JSON object")
        values = dict(values)
        values.pop("jrainbow_hue_correction", None)
        values.pop("monthly_palettes", None)
        values.pop("active_yearly_schedule", None)
        old_schedules = values.pop("yearly_schedules", None)
        if old_schedules is not None:
            if not isinstance(old_schedules, dict):
                raise ValueError("yearly_schedules must be an object")
            if "custom_yearly_schedules" not in values:
                values["custom_yearly_schedules"] = {
                    name: schedule
                    for name, schedule in old_schedules.items()
                    if name not in PREBUILT_YEARLY_SCHEDULE_NAMES
                }
        if values.get("global_hue_correction") is None:
            values["global_hue_correction"] = 0.0
        expected_keys = set(cls().to_dict())
        unknown_keys = set(values) - expected_keys
        if unknown_keys:
            raise ValueError(
                "unknown settings: " + ", ".join(sorted(map(str, unknown_keys)))
            )
        return cls(**values)

    @classmethod
    def load(cls, path: Path = DEFAULT_SETTINGS_PATH) -> "Settings":
        if not path.exists():
            settings = cls()
            settings.save(path)
            return settings
        return cls.from_dict(json.loads(path.read_text(encoding="utf-8")))

    def save(self, path: Path = DEFAULT_SETTINGS_PATH) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(self.to_dict(), indent=2) + "\n",
            encoding="utf-8",
        )
