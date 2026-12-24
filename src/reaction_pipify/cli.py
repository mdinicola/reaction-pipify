import shlex
from pathlib import Path
from typing import Annotated

from cyclopts import App, CycloptsPanel, Parameter, validators

from .compositor import CompositionInputs, Compositor
from .config import DEFAULT_APP_CONFIG, AppConfig, load_config
from .defaults import DEFAULT_PROFILE
from .models import RunMode

app = App(help_format="rich")


@app.meta.default
def launcher(
    *tokens: Annotated[str, Parameter(show=False, allow_leading_hyphen=True)],
    config_file: Annotated[
        Path | None,
        Parameter(
            alias="-c",
            help="Config file to use. Default paths:\n"
            "\tLinux: ~/.config/reaction-pipify/config.toml\n"
            "\tWindows: C:\\Users\\<user>\\AppData\\Roaming\\reaction-pipify\\config.toml\n",
            validator=validators.Path(exists=True, dir_okay=False, ext="toml"),
        ),
    ] = None,
    profile: Annotated[str, Parameter(alias="-p", help="Config profile to use")] = DEFAULT_PROFILE,
) -> None:

    try:
        app.config = load_config(config_file=config_file, profile=profile)
    except (OSError, ValueError) as e:
        app.error_console.print(CycloptsPanel(str(e), title="Error", style="red"))
        raise SystemExit(1) from None
    app(tokens)


@app.default
def main(
    *,  # subsequent parameters are keyword-only, not positional
    composition_inputs: Annotated[CompositionInputs, Parameter(name="*")],
    app_config: Annotated[AppConfig, Parameter(name="*")] = DEFAULT_APP_CONFIG,
    mode: Annotated[
        RunMode,
        Parameter(
            alias="-m",
            help="Mode to run in:\n"
            "\t'plan' mode outputs the commands for manual rendering on another machine\n"
            "\t'render' mode runs the commands directly on the host machine to render the video\n",
        ),
    ] = RunMode.PLAN,
) -> None:
    if mode == RunMode.PLAN:
        compositor = Compositor(app_config.pip_options, app_config.encoding_options)
        try:
            command = compositor.build_command(composition_inputs, app_config.source_dir or "")
        except ValueError as e:
            app.error_console.print(CycloptsPanel(str(e), title="Error", style="red"))
            raise SystemExit(1) from None
        print(shlex.join(command))
        return


def run() -> None:
    app.meta()
