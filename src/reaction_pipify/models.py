from dataclasses import dataclass
from datetime import timedelta
from enum import StrEnum

from cyclopts import Token


class RunMode(StrEnum):
    PLAN = "plan"
    RENDER = "render"


class PipPosition(StrEnum):
    TOP_LEFT = "top-left"
    TOP_RIGHT = "top-right"
    BOTTOM_LEFT = "bottom-left"
    BOTTOM_RIGHT = "bottom-right"


class FFmpegRuntime(StrEnum):
    DOCKER = "docker"
    HOST = "host"


@dataclass(frozen=True)
class Timestamp:
    text: str
    seconds: float
    ms: float

    @classmethod
    def from_timedelta(cls, td: timedelta) -> Timestamp:
        seconds: float = td.total_seconds()
        ms: int = round(td / timedelta(milliseconds=1))
        hours, rem = divmod(seconds, 3600)
        minutes, secs = divmod(rem, 60)
        return cls(f"{int(hours):02d}:{int(minutes):02d}:{secs:06.3f}", seconds, ms)

    @classmethod
    def from_string(cls, value: str) -> Timestamp:
        try:
            hours, minutes, seconds = value.split(":")

            return cls.from_timedelta(
                timedelta(
                    hours=int(hours),
                    minutes=int(minutes),
                    seconds=float(seconds),
                )
            )
        except ValueError as exc:
            raise ValueError(f"Invalid timestamp: {value!r}. Expected HH:MM:SS[.mmm]") from exc

    @classmethod
    def from_tokens(cls, tokens: list[Token]) -> Timestamp:
        return cls.from_string(tokens[0].value)
