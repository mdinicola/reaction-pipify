from dataclasses import dataclass
from pathlib import Path
from typing import Annotated

from cyclopts import Parameter
from cyclopts.config import Toml
from platformdirs import user_config_path

from .defaults import DEFAULT_CONFIG_FILE, DEFAULT_PROFILE
from .models import FFmpegRuntime, PipPosition, RunMode


@dataclass(frozen=True)
class AppConfig:
    mode: Annotated[
        RunMode,
        Parameter(
            alias="-m",
            help="Mode to run in.  "
            "'plan' mode outputs the commands for manual rendering on another machine.  "
            "'render' mode runs the commands directly on the host machine to render the video",
        ),
    ] = RunMode.PLAN

    source_dir: Annotated[
        str | None,
        Parameter(
            alias=["--src-dir", "-s"],
            help="Folder containing source files.  "
            "Must contain both the base and pip overlay video in the same folder",
        ),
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
        int, Parameter(help="Generate a preview for the specified number of seconds")
    ] = 60

    ffmpeg_runtime: Annotated[
        FFmpegRuntime,
        Parameter(help="FFMpeg execution environment .e.g Docker or natively run on host machine"),
    ] = FFmpegRuntime.DOCKER

    video_encoder: Annotated[
        str,
        Parameter(
            help="Video encoder to use e.g. h264_vaapi (GPU encoding) or libx264 (CPU encoding)"
        ),
    ] = "h264_vaapi"

    video_qp: Annotated[
        int,
        Parameter(
            help="Video quantization parameter (0-51, lower is better)."
            "Used with video_encoder=h264_vaapi for GPU encoding"
        ),
    ] = 28

    video_crf: Annotated[
        int,
        Parameter(
            help="Video constant rate factor (0-51, lower is better)."
            "Used with video_encoder=libx264 for CPU encoding"
        ),
    ] = 23

    audio_bitrate: Annotated[str, Parameter(help="Audio bitrate in kbps")] = "192k"

    vaapi_device: Annotated[
        str, Parameter(help="Path to the VAAPI device.  Used with video_encoder=h264_vaapi")
    ] = "/dev/dri/renderD128"


DEFAULT_APP_CONFIG = AppConfig()


def find_config_file() -> Path | None:
    path = (
        user_config_path(appname="reaction-pipify", appauthor=False, roaming=True)
        / DEFAULT_CONFIG_FILE
    )

    return path if path.is_file() else None


def validate_config(
    config_file: Path | None = None, profile: str = DEFAULT_PROFILE, **kwargs
) -> None:
    if config_file is not None:
        data = Toml(config_file, must_exist=True)
        profiles = data.config.get("profile", {})

        if profile != DEFAULT_PROFILE and profile not in profiles:
            available = ", ".join(sorted(profiles)) or "none"
            raise ValueError(
                f"Profile '{profile}' not found in {config_file}. Available: {available}"
            )
    elif profile != DEFAULT_PROFILE:
        raise ValueError(f"No configuration file detected.  Cannot load profile '{profile}'.")


def load_config(config_file: Path | None, profile: str) -> list[Toml]:
    if config_file is None:
        config_file = find_config_file()

    validate_config(config_file=config_file, profile=profile)

    if config_file is not None:
        configs = [
            Toml(
                config_file,
                root_keys=["profile", profile],
                must_exist=True,
            )
        ]

        if profile != DEFAULT_PROFILE:
            configs.append(
                Toml(
                    config_file,
                    root_keys=["profile", DEFAULT_PROFILE],
                    must_exist=True,
                )
            )
    else:
        configs = []

    return configs
