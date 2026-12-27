from datetime import date, datetime
from typing import Optional, Sequence, Tuple

from openrgb.utils import RGBColor

from .color import Color
from .settings import PREBUILT_YEARLY_SCHEDULE_NAMES, Settings


class ColorScheme:
    _HOLIDAYS = (
        ("Halloween", "10-25", "10-31", ("#ff7518", "#6a0dad")),
        ("Christmas", "12-01", "12-26", ("#ff0000", "#008000")),
    )
    _SOUTHERN_TIMEZONE_MARKERS = (
        "south america",
        "sa eastern",
        "pacific sa",
        "argentina",
        "buenos aires",
        "montevideo",
        "asuncion",
        "santiago",
        "la paz",
        "lima",
        "bogota",
        "caracas",
        "sao paulo",
        "brasilia",
        "manaus",
        "bahia",
        "cuiaba",
        "brazilian",
        "central brazil",
        "south africa",
        "johannesburg",
        "windhoek",
        "namibia",
        "harare",
        "gaborone",
        "lusaka",
        "maputo",
        "blantyre",
        "lilongwe",
        "maseru",
        "mbabane",
        "australia",
        "australian",
        "aus central",
        "aus eastern",
        "lord howe",
        "tasmania",
        "e. australia",
        "w. australia",
        "new zealand",
        "auckland",
        "chatham",
        "fiji",
        "samoa",
        "tonga",
        "vanuatu",
        "noumea",
        "solomon",
        "port moresby",
        "antarctica",
    )

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    @property
    def available_schedules(self) -> Tuple[str, ...]:
        return PREBUILT_YEARLY_SCHEDULE_NAMES + tuple(
            self.settings.custom_yearly_schedules
        )

    def select_schedules(self, schedule_names: Sequence[str]) -> None:
        if not isinstance(schedule_names, (list, tuple)) or any(
            not isinstance(name, str) for name in schedule_names
        ):
            raise ValueError("yearly schedule priority must be a list of names")
        if len(set(schedule_names)) != len(schedule_names):
            raise ValueError("yearly schedule priority cannot contain duplicates")
        unknown_schedules = [
            name for name in schedule_names
            if name not in self.available_schedules
        ]
        if unknown_schedules:
            raise ValueError(
                "unknown yearly schedules: " + ", ".join(unknown_schedules)
            )
        self.settings.active_yearly_schedules = list(schedule_names)

    def get_palette(
        self,
        today: Optional[date] = None,
        timezone_name: Optional[str] = None,
    ) -> Tuple[RGBColor, RGBColor]:
        today = today or date.today()
        timezone_name = timezone_name or self._local_timezone_name()
        current = (today.month, today.day)
        palette = self.settings.default_palette
        for schedule_name in self.settings.active_yearly_schedules:
            matching_palette = None
            for _, start_date, end_date, colors in self._get_schedule_entries(
                schedule_name, timezone_name
            ):
                start_month, start_day = map(int, start_date.split("-"))
                end_month, end_day = map(int, end_date.split("-"))
                start = (start_month, start_day)
                end = (end_month, end_day)
                in_range = (
                    start <= current <= end
                    if start <= end
                    else current >= start or current <= end
                )
                if in_range:
                    matching_palette = colors
            if matching_palette is not None:
                palette = matching_palette
                break

        return self._to_rgb_palette(palette)

    @staticmethod
    def _local_timezone_name() -> str:
        timezone = datetime.now().astimezone().tzinfo
        if timezone is None:
            return ""
        now = datetime.now()
        parts = dict.fromkeys(
            filter(
                None,
                (getattr(timezone, "key", None), str(timezone), timezone.tzname(now)),
            )
        )
        return " ".join(parts).casefold()

    def _get_schedule_entries(self, schedule_name: str, timezone_name: str):
        if schedule_name == "Holidays":
            return self._HOLIDAYS
        if schedule_name == "Seasons":
            return self._season_entries(
                self._is_southern_hemisphere(timezone_name)
            )
        return tuple(
            (
                entry["name"],
                entry["start_date"],
                entry["end_date"],
                entry["palette"],
            )
            for entry in self.settings.custom_yearly_schedules[schedule_name]
        )

    @classmethod
    def _is_southern_hemisphere(cls, timezone_name: str) -> bool:
        normalized_name = timezone_name.casefold().replace("_", " ")
        return any(
            marker in normalized_name
            for marker in cls._SOUTHERN_TIMEZONE_MARKERS
        )

    @staticmethod
    def _season_entries(southern_hemisphere: bool):
        if southern_hemisphere:
            seasons = (
                ("Autumn", "03-01", "05-31", ("#e76f51", "#f4a261")),
                ("Winter", "06-01", "08-31", ("#e8f1f2", "#8ecae6")),
                ("Spring", "09-01", "11-30", ("#ffafcc", "#caffbf")),
                ("Summer", "12-01", "02-29", ("#ffd166", "#06d6a0")),
            )
        else:
            seasons = (
                ("Winter", "12-01", "02-29", ("#e8f1f2", "#8ecae6")),
                ("Spring", "03-01", "05-31", ("#ffafcc", "#caffbf")),
                ("Summer", "06-01", "08-31", ("#ffd166", "#06d6a0")),
                ("Autumn", "09-01", "11-30", ("#e76f51", "#f4a261")),
            )
        return seasons

    @staticmethod
    def _to_rgb_palette(palette: Sequence[str]) -> Tuple[RGBColor, RGBColor]:
        colors = []
        for hex_color in palette:
            color = Color()
            color.set_hex(hex_color)
            colors.append(color.get_color())
        return colors[0], colors[1]
