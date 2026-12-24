from dataclasses import dataclass
from typing import Annotated

from cyclopts import Parameter

from .models import FFmpegRuntime, PipPosition, Timestamp


@dataclass(frozen=True)
class CompositionInputs:
    base_file: Annotated[
        str,
        Parameter(
            alias="--base", help="File to use for the base video.  Usually the reaction video"
        ),
    ]

    pip_file: Annotated[
        str,
        Parameter(
            alias="--pip",
            help="File to use for the overlay video.  Usually the original/source video",
        ),
    ]

    pip_start: Annotated[
        Timestamp,
        Parameter(
            alias="--start",
            help="Time to start the overlay video.  Format is 'HH:MM:SS.mmm'",
            converter=Timestamp.from_tokens,
            n_tokens=1,
            accepts_keys=False,
        ),
    ]

    pip_end: Annotated[
        Timestamp,
        Parameter(
            alias="--end",
            help="Time to stop the overlay video.  Format is 'HH:MM:SS.mmm",
            converter=Timestamp.from_tokens,
            n_tokens=1,
            accepts_keys=False,
        ),
    ]

    output_file: Annotated[
        str | None,
        Parameter(
            alias="-o",
            help="Name for the combined video file.  It will be written to the folder "
            "defined in --source-dir",
        ),
    ] = None

    preview_duration: Annotated[
        int | None,
        Parameter(
            help="Limit the length of the combined video file to N seconds past the time specified in --pip-start"
        ),
    ] = None


@dataclass(frozen=True)
class PipOptions:
    volume: Annotated[
        float,
        Parameter(
            name="--pip-volume", alias="--pip-vol", help="Volume percentage of the overlay video"
        ),
    ] = 0.7

    width: Annotated[
        int,
        Parameter(name="--pip-width", alias="--width", help="Width of the overlay video in pixels"),
    ] = 976

    offset_x: Annotated[
        int,
        Parameter(
            name="--pip-offset-x",
            alias="--pip-x",
            help="Horizontal offset of the overlay video in pixels",
        ),
    ] = 40

    offset_y: Annotated[
        int,
        Parameter(
            name="--pip-offset-y",
            alias="--pip-y",
            help="Vertical offset of the overlay video in pixels",
        ),
    ] = 40

    position: Annotated[
        PipPosition,
        Parameter(
            name="--pip-position", alias="--pip-pos", help="Quadrant position of the overlay video"
        ),
    ] = PipPosition.BOTTOM_RIGHT


@dataclass(frozen=True)
class EncodingOptions:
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
            help="Video quantization parameter (0-51, lower is better)"
            "Used with video_encoder=h264_vaapi for GPU encoding"
        ),
    ] = 28

    video_crf: Annotated[
        int,
        Parameter(
            help="Video constant rate factor (0-51, lower is better)"
            "Used with video_encoder=libx264 for CPU encoding"
        ),
    ] = 23

    audio_bitrate: Annotated[str, Parameter(help="Audio bitrate in kbps")] = "192k"

    vaapi_device: Annotated[
        str, Parameter(help="Path to the VAAPI device.  Used with video_encoder=h264_vaapi")
    ] = "/dev/dri/renderD128"


class Compositor:
    def __init__(
        self, pip_options: PipOptions, encoding_options: EncodingOptions
    ):
        self.pip_options = pip_options
        self.encoding_options = encoding_options
