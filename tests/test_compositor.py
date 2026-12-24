import shlex
import unittest
from contextlib import redirect_stdout
from dataclasses import replace
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from reaction_pipify.cli import app
from reaction_pipify.compositor import CompositionInputs, Compositor, EncodingOptions, PipOptions
from reaction_pipify.models import FFmpegRuntime, PipPosition, Timestamp

INPUTS = CompositionInputs(
    base_file="reaction.mp4",
    pip_file="episode.mp4",
    pip_start=Timestamp.from_string("00:04:13.467"),
    pip_end=Timestamp.from_string("01:04:55.900"),
)
SOURCE = "/volume1/data/videos"


def option(command: list[str], flag: str) -> str:
    return command[command.index(flag) + 1]


class CompositorTests(unittest.TestCase):
    def setUp(self):
        self.compositor = Compositor(PipOptions(), EncodingOptions())

    def test_full_docker_command(self):
        command = self.compositor.build_command(INPUTS, SOURCE)
        self.assertEqual(
            command[:8],
            [
                "docker",
                "run",
                "--rm",
                "--device",
                "/dev/dri:/dev/dri",
                "-v",
                f"{SOURCE}:/data",
                "linuxserver/ffmpeg",
            ],
        )
        self.assertEqual(
            [command[i + 1] for i, arg in enumerate(command) if arg == "-i"],
            ["/data/reaction.mp4", "/data/episode.mp4"],
        )
        self.assertNotIn("-ss", command)
        self.assertNotIn("-t", command)
        graph = option(command, "-filter_complex")
        self.assertIn("PTS-STARTPTS+253.467/TB,scale=976:-2", graph)
        self.assertIn("between(t,253.467,3895.900)", graph)
        self.assertIn("volume=0.7,adelay=253467:all=1,atrim=0:3895.900", graph)
        self.assertIn("amix=inputs=2:duration=first:normalize=0", graph)
        self.assertEqual(command[-1], "/data/reaction_full.mp4")

    def test_preview_rebases_both_streams(self):
        inputs = replace(INPUTS, preview_duration=60)
        command = self.compositor.build_command(inputs, SOURCE)
        self.assertEqual(option(command, "-ss"), "00:04:03.467")
        self.assertLess(command.index("-ss"), command.index("-i"))
        self.assertEqual(option(command, "-t"), "70.000")
        graph = option(command, "-filter_complex")
        self.assertIn("PTS-STARTPTS+10.000/TB", graph)
        self.assertIn("between(t,10.000,3652.433)", graph)
        self.assertIn("adelay=10000:all=1,atrim=0:3652.433", graph)
        self.assertEqual(command[-1], "/data/reaction_full_preview.mp4")

    def test_short_lead_in_and_early_overlay_end(self):
        inputs = replace(
            INPUTS,
            pip_start=Timestamp.from_string("00:00:04.125"),
            pip_end=Timestamp.from_string("00:00:06"),
            preview_duration=20,
            output_file="my clip.mov",
        )
        command = self.compositor.build_command(inputs, SOURCE)
        self.assertNotIn("-ss", command)
        self.assertEqual(option(command, "-t"), "24.125")
        graph = option(command, "-filter_complex")
        self.assertIn("between(t,4.125,6.000)", graph)
        self.assertIn("adelay=4125:all=1,atrim=0:6.000", graph)
        self.assertEqual(command[-1], "/data/my clip.mov")

    def test_default_encoders(self):
        docker = self.compositor.build_command(INPUTS, SOURCE)
        self.assertEqual(option(docker, "-c:v"), "h264_vaapi")
        host = EncodingOptions(ffmpeg_runtime=FFmpegRuntime.HOST)
        command = Compositor(PipOptions(), host).build_command(INPUTS, SOURCE)
        self.assertEqual(option(command, "-c:v"), "libx264")
        self.assertEqual(option(command, "-crf"), str(host.video_crf))
        self.assertNotIn("-vaapi_device", command)
        self.assertNotIn("-qp", command)
        self.assertNotIn("hwupload", option(command, "-filter_complex"))

    def test_runtime_and_encoder_combinations(self):
        for runtime in FFmpegRuntime:
            for encoder in ("libx264", "h264_vaapi"):
                with self.subTest(runtime=runtime, encoder=encoder):
                    encoding = EncodingOptions(
                        runtime,
                        encoder,
                        video_qp=19,
                        video_crf=17,
                        vaapi_device="/dev/dri/renderD129",
                        audio_bitrate="128k",
                    )
                    command = Compositor(PipOptions(), encoding).build_command(INPUTS, SOURCE)
                    docker = runtime == FFmpegRuntime.DOCKER
                    self.assertEqual(command[0], "docker" if docker else "ffmpeg")
                    directory = "/data" if docker else SOURCE
                    self.assertEqual(option(command, "-i"), f"{directory}/reaction.mp4")
                    self.assertEqual(command[-1], f"{directory}/reaction_full.mp4")
                    self.assertEqual(option(command, "-b:a"), "128k")
                    self.assertEqual(option(command, "-c:v"), encoder)
                    self.assertEqual("--device" in command, docker and encoder == "h264_vaapi")
                    graph = option(command, "-filter_complex")
                    if encoder == "libx264":
                        self.assertEqual(option(command, "-crf"), "17")
                        self.assertNotIn("-qp", command)
                        self.assertNotIn("-vaapi_device", command)
                        self.assertNotIn("hwupload", graph)
                    else:
                        self.assertEqual(option(command, "-vaapi_device"), encoding.vaapi_device)
                        self.assertEqual(option(command, "-qp"), "19")
                        self.assertEqual(option(command, "-rc_mode"), "CQP")
                        self.assertNotIn("-crf", command)
                        self.assertIn("format=nv12,hwupload", graph)

    def test_overlay_settings(self):
        for position, coords in {
            PipPosition.TOP_LEFT: "5:8",
            PipPosition.TOP_RIGHT: "W-w-5:8",
            PipPosition.BOTTOM_LEFT: "5:H-h-8",
            PipPosition.BOTTOM_RIGHT: "W-w-5:H-h-8",
        }.items():
            with self.subTest(position=position):
                pip = PipOptions(volume=0.2, width=320, offset_x=5, offset_y=8, position=position)
                command = Compositor(pip, EncodingOptions()).build_command(INPUTS, SOURCE)
                graph = option(command, "-filter_complex")
                self.assertIn(f"overlay={coords}:", graph)
                self.assertIn("scale=320:-2", graph)
                self.assertIn("volume=0.2,", graph)

    def test_invalid_inputs(self):
        for inputs in (
            replace(INPUTS, pip_start=Timestamp.from_string("00:00:-1")),
            replace(INPUTS, pip_end=INPUTS.pip_start),
            replace(INPUTS, pip_end=Timestamp.from_string("00:00:01")),
            replace(INPUTS, preview_duration=0),
            replace(INPUTS, preview_duration=-1),
        ):
            with self.subTest(inputs=inputs), self.assertRaises(ValueError):
                self.compositor.build_command(inputs, SOURCE)
        with self.assertRaisesRegex(ValueError, "h264_vaapi or libx264"):
            Compositor(PipOptions(), EncodingOptions(video_encoder="unknown")).build_command(
                INPUTS, SOURCE
            )


class PlanCliTests(unittest.TestCase):
    def setUp(self):
        self.args = [
            "--base",
            "Mike's reaction.mp4",
            "--pip",
            "episode.mp4",
            "--start",
            INPUTS.pip_start.text,
            "--end",
            INPUTS.pip_end.text,
        ]
        self.addCleanup(setattr, app, "config", app.config)

    def test_profile_inheritance_and_shell_quoting(self):
        config = Path(__file__).resolve().parents[1] / "config.example.toml"
        output = "clip $(echo test).mp4"
        with redirect_stdout(StringIO()) as stdout, self.assertRaises(SystemExit) as result:
            app.meta([*self.args, "-c", str(config), "-p", "test", "-o", output])
        self.assertEqual(result.exception.code, 0)
        self.assertEqual(len(stdout.getvalue().splitlines()), 1)
        command = shlex.split(stdout.getvalue())
        self.assertEqual(command[0], "docker")
        self.assertEqual(option(command, "-v"), r"C:\Users\Mike\Videos:/data")
        self.assertEqual(option(command, "-i"), "/data/Mike's reaction.mp4")
        self.assertEqual(command[-1], f"/data/{output}")
        self.assertIn("overlay=40:40:", option(command, "-filter_complex"))
        self.assertIn("volume=0.5,", option(command, "-filter_complex"))

    def test_host_encoder_precedence(self):
        with TemporaryDirectory() as directory:
            config = Path(directory) / "config.toml"
            config.write_text(
                '[profile.default]\nsource-dir = "/videos"\nvideo-encoder = "h264_vaapi"\n'
                '[profile.inherited]\nffmpeg-runtime = "host"\n'
                '[profile.cpu]\nffmpeg-runtime = "host"\nvideo-encoder = "libx264"\n'
            )
            for args, expected in [
                (["--ffmpeg-runtime", "host"], "h264_vaapi"),
                (["-p", "inherited"], "h264_vaapi"),
                (["-p", "cpu"], "libx264"),
                (["-p", "cpu", "--video-encoder", "h264_vaapi"], "h264_vaapi"),
                (["-p", "inherited", "--video-encoder", "libx264"], "libx264"),
            ]:
                with self.subTest(args=args):
                    with (
                        redirect_stdout(StringIO()) as stdout,
                        self.assertRaises(SystemExit) as result,
                    ):
                        app.meta([*self.args, "-c", str(config), *args])
                    self.assertEqual(result.exception.code, 0)
                    command = shlex.split(stdout.getvalue())
                    self.assertEqual(command[0], "ffmpeg")
                    self.assertEqual(option(command, "-c:v"), expected)

    @patch("reaction_pipify.config.find_config_file", return_value=None)
    def test_missing_source_dir(self, _find_config):
        for runtime in FFmpegRuntime:
            with self.subTest(runtime=runtime), patch.object(app.error_console, "print") as error:
                with self.assertRaises(SystemExit) as exit_context:
                    app.meta([*self.args, "--mode", "plan", "--ffmpeg-runtime", runtime.value])
                self.assertEqual(exit_context.exception.code, 1)
                error.assert_called_once()
