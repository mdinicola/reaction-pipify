from datetime import timedelta
from enum import StrEnum
from dataclasses import dataclass
from typing import Annotated
from cyclopts import Parameter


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
            raise ValueError(
                f"Invalid timestamp: {value!r}. Expected HH:MM:SS[.mmm]"
            ) from exc
    

@dataclass(frozen=True)
class AppConfig:
    mode: Annotated[
       RunMode, Parameter(alias="-m", help="Mode to run in.  " \
            "'plan' mode outputs the commands for manual rendering on another machine.  " \
            "'render' mode runs the commands directly on the host machine to render the video")
    ] = RunMode.PLAN

    source_dir: Annotated[
        str | None, Parameter(alias=["--src-dir", "-s"], help="Folder containing source files.  " \
            "Must contain both the base and pip overlay video in the same folder")
    ] = None

    pip_volume: Annotated[
       float, Parameter(alias="--pip-vol", help="Volume percentage of the overlay video")
    ] = 0.7

    pip_width: Annotated[
       int, Parameter(alias="--width", help="Width of the overlay video in pixels")
    ] = 976

    pip_offset_x: Annotated[
       int, Parameter(alias="--pip-x", help="Horizontal offset of the overlay video in pixels")
    ] = 40

    pip_offset_y: Annotated[
       int, Parameter(alias="--pip-y", help="Vertical offset of the overlay video in pixels")
    ] = 40

    pip_position: Annotated[
       PipPosition, Parameter(alias="--pip-pos", help="Quadrant position of the overlay video")
    ] = PipPosition.BOTTOM_RIGHT

    preview: Annotated[
       int, Parameter(alias="-p", help="Generate a preview for the specified number of seconds")
    ] = 60

    ffmpeg_runtime: Annotated[
       FFmpegRuntime, Parameter(help="FFMpeg execution environment .e.g Docker " \
            "or natively run on host machine")
    ] = FFmpegRuntime.DOCKER

    video_encoder: Annotated[
       str, Parameter(help="Video encoder to use e.g. h264_vaapi (GPU encoding) " \
            "or libx264 (CPU encoding)")
    ] = "h264_vaapi"

    video_qp: Annotated[
       int, Parameter(help="Video quantization parameter (0-51, lower is better)." \
            "Used with video_encoder=h264_vaapi for GPU encoding")
    ] = 28

    video_crf: Annotated[
       int, Parameter(help="Video constant rate factor (0-51, lower is better)." \
            "Used with video_encoder=libx264 for CPU encoding")
    ] = 23 

    audio_bitrate: Annotated[
       str, Parameter(help="Audio bitrate in kbps")
    ] = "192k"

    vaapi_device: Annotated[
       str, Parameter(help="Path to the VAAPI device.  Used with video_encoder=h264_vaapi")
    ] = "/dev/dri/renderD128"