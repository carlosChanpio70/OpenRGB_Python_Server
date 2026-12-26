import json
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Optional, Tuple


DEFAULT_SETTINGS_PATH = Path(__file__).resolve().parents[1] / "settings.json"


def _validated_correction(value, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a finite number")
    correction = float(value)
    if not math.isfinite(correction):
        raise ValueError(f"{name} must be a finite number")
    return correction


@dataclass
class Settings:
    fps: int = 24
    updates_per_second: int = 4
    global_hue_correction: Optional[float] = None
    device_hue_corrections: Dict[str, float] = field(default_factory=dict)
    zone_hue_corrections: Dict[str, Dict[str, float]] = field(default_factory=dict)
    jrainbow_hue_correction: float = -30.0

    def __post_init__(self) -> None:
        if type(self.fps) is not int or self.fps <= 0:
            raise ValueError("fps must be a positive integer")
        if (
            type(self.updates_per_second) is not int
            or not 1 <= self.updates_per_second <= self.fps
        ):
            raise ValueError("updates_per_second must be between 1 and fps")
        if self.global_hue_correction is not None:
            self.global_hue_correction = _validated_correction(
                self.global_hue_correction, "global_hue_correction"
            )
        self.jrainbow_hue_correction = _validated_correction(
            self.jrainbow_hue_correction, "jrainbow_hue_correction"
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

    @staticmethod
    def _validate_name(name, label: str) -> str:
        if not isinstance(name, str) or not name:
            raise ValueError(f"{label} must be a non-empty string")
        return name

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
        if self.global_hue_correction is not None:
            return self.global_hue_correction
        if "jrainbow" in zone_name.casefold():
            return self.jrainbow_hue_correction
        return 0.0

    def to_dict(self) -> dict:
        return {
            "fps": self.fps,
            "updates_per_second": self.updates_per_second,
            "global_hue_correction": self.global_hue_correction,
            "device_hue_corrections": self.device_hue_corrections,
            "zone_hue_corrections": self.zone_hue_corrections,
            "jrainbow_hue_correction": self.jrainbow_hue_correction,
        }

    @classmethod
    def from_dict(cls, values: dict) -> "Settings":
        if not isinstance(values, dict):
            raise ValueError("settings file must contain a JSON object")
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
