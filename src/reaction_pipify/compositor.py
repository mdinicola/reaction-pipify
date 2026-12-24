from dataclasses import dataclass
from datetime import timedelta
from pathlib import PurePath, PurePosixPath, PureWindowsPath
from typing import Annotated

from cyclopts import Parameter

from .defaults import DEFAULT_DOCKER_VIDEO_ENCODER, DEFAULT_HOST_VIDEO_ENCODER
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
            help="Time to stop the overlay video.  Format is 'HH:MM:SS.mmm'",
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
        Parameter(help="Preview N seconds from --pip-start, plus up to 10 seconds of lead-in."),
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
        Parameter(help="Run FFmpeg in Docker or directly on the host."),
    ] = FFmpegRuntime.DOCKER

    video_encoder: Annotated[
        str | None,
        Parameter(
            help=f"Video encoder. Defaults to {DEFAULT_HOST_VIDEO_ENCODER} on the host "
            f"and {DEFAULT_DOCKER_VIDEO_ENCODER} in Docker."
        ),
    ] = None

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

    @property
    def resolved_video_encoder(self) -> str:
        if self.video_encoder is not None:
            return self.video_encoder
        if self.ffmpeg_runtime == FFmpegRuntime.HOST:
            return DEFAULT_HOST_VIDEO_ENCODER
        return DEFAULT_DOCKER_VIDEO_ENCODER


@dataclass(frozen=True)
class _Timeline:
    seek_ms: int
    start_ms: int
    end_ms: int
    duration_ms: int | None

    @classmethod
    def from_inputs(cls, inputs: CompositionInputs) -> _Timeline:
        start, end = inputs.pip_start.ms, inputs.pip_end.ms
        if start < 0 or end <= start:
            raise ValueError("Require 0 <= --pip-start < --pip-end.")
        if inputs.preview_duration is None:
            return cls(0, start, end, None)
        if inputs.preview_duration <= 0:
            raise ValueError("--preview-duration must be positive.")

        # Only the base input is seeked. All filters use the resulting preview timeline.
        lead_in = min(start, 10_000)
        seek = start - lead_in
        return cls(seek, lead_in, end - seek, lead_in + inputs.preview_duration * 1000)


def _seconds(ms: int) -> str:
    return f"{ms // 1000}.{ms % 1000:03d}"


def _output_name(inputs: CompositionInputs) -> str:
    if inputs.output_file is not None:
        return inputs.output_file
    suffix = "_full_preview" if inputs.preview_duration is not None else "_full"
    return f"{PurePosixPath(inputs.base_file).stem}{suffix}.mp4"


class Compositor:
    def __init__(self, pip_options: PipOptions, encoding_options: EncodingOptions):
        self.pip_options = pip_options
        self.encoding_options = encoding_options

    def build_command(self, inputs: CompositionInputs, source_dir: str) -> list[str]:
        """Build an argument vector without accessing the render machine."""
        if not source_dir:
            raise ValueError("Set --source-dir on the command line or source-dir in the config.")
        timeline = _Timeline.from_inputs(inputs)
        encoding = self.encoding_options
        runtime, directory = self._runtime(source_dir)

        input_args = ["-hide_banner", "-nostdin"]
        if encoding.resolved_video_encoder == "h264_vaapi":
            input_args.extend(["-vaapi_device", encoding.vaapi_device])
        if timeline.seek_ms:
            seek = Timestamp.from_timedelta(timedelta(milliseconds=timeline.seek_ms))
            input_args.extend(["-ss", seek.text])

        duration = (
            ["-t", _seconds(timeline.duration_ms)] if timeline.duration_ms is not None else []
        )

        # Keep each FFmpeg option next to its value.
        # fmt: off
        return [
            *runtime, *input_args,
            "-i", str(directory / inputs.base_file),
            "-i", str(directory / inputs.pip_file),
            "-filter_complex", self._filters(timeline),
            "-map", "[vout]",
            "-map", "[aout]",
            *self._codec_args(),
            "-c:a", "aac",
            "-b:a", encoding.audio_bitrate,
            "-movflags", "+faststart",
            *duration,
            str(directory / _output_name(inputs)),
        ]
        # fmt: on

    def _runtime(self, source_dir: str) -> tuple[list[str], PurePath]:
        if self.encoding_options.ffmpeg_runtime == FFmpegRuntime.HOST:
            windows = PureWindowsPath(source_dir)
            return ["ffmpeg"], windows if windows.drive else PurePosixPath(source_dir)

        command = ["docker", "run", "--rm"]
        if self.encoding_options.resolved_video_encoder == "h264_vaapi":
            command.extend(["--device", "/dev/dri:/dev/dri"])
        command.extend(["-v", f"{source_dir}:/data", "linuxserver/ffmpeg"])
        return command, PurePosixPath("/data")

    def _codec_args(self) -> list[str]:
        encoding = self.encoding_options
        match encoding.resolved_video_encoder:
            case "h264_vaapi":
                return ["-c:v", "h264_vaapi", "-rc_mode", "CQP", "-qp", str(encoding.video_qp)]
            case "libx264":
                return ["-c:v", "libx264", "-crf", str(encoding.video_crf)]
            case _:
                raise ValueError(
                    f"Unsupported encoder '{encoding.resolved_video_encoder}'. Use h264_vaapi or libx264."
                )

    def _filters(self, timeline: _Timeline) -> str:
        pip = self.pip_options
        right = pip.position in (PipPosition.TOP_RIGHT, PipPosition.BOTTOM_RIGHT)
        bottom = pip.position in (PipPosition.BOTTOM_LEFT, PipPosition.BOTTOM_RIGHT)
        x = f"W-w-{pip.offset_x}" if right else str(pip.offset_x)
        y = f"H-h-{pip.offset_y}" if bottom else str(pip.offset_y)
        start, end = _seconds(timeline.start_ms), _seconds(timeline.end_ms)
        upload = (
            ",format=nv12,hwupload"
            if self.encoding_options.resolved_video_encoder == "h264_vaapi"
            else ""
        )
        return (
            "[0:v]setpts=PTS-STARTPTS[main];"
            f"[1:v]setpts=PTS-STARTPTS+{start}/TB,scale={pip.width}:-2[pip];"
            f"[main][pip]overlay={x}:{y}:eof_action=pass:repeatlast=0:"
            f"enable='between(t,{start},{end})'{upload}[vout];"
            f"[1:a]aformat=channel_layouts=stereo,volume={pip.volume},"
            f"adelay={timeline.start_ms}:all=1,atrim=0:{end}[ep_a];"
            "[0:a][ep_a]amix=inputs=2:duration=first:normalize=0,"
            "alimiter=limit=0.95:level=0:latency=1[aout]"
        )
