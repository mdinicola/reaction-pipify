from pathlib import Path
from typing import Annotated

from cyclopts import App, CycloptsPanel, Parameter, validators

from .compositor import CompositionRequest
from .config import DEFAULT_APP_CONFIG, AppConfig, load_config
from .defaults import DEFAULT_PROFILE

app = App()


@app.meta.default
def launcher(
    *tokens: Annotated[str, Parameter(show=False, allow_leading_hyphen=True)],
    config_file: Annotated[
        Path | None,
        Parameter(
            alias="-c",
            help="Config file to use",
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
    composition_request: Annotated[CompositionRequest, Parameter(name="*")],
    app_config: Annotated[AppConfig, Parameter(name="*")] = DEFAULT_APP_CONFIG,
) -> None:

    print(f"base file: {composition_request.base_file}")
    print(f"pip file: {composition_request.pip_file}")
    print(f"output file: {composition_request.output_file}")

    print(
        composition_request.pip_start.text,
        composition_request.pip_start.seconds,
        composition_request.pip_start.ms,
    )
    print(
        composition_request.pip_end.text,
        composition_request.pip_end.seconds,
        composition_request.pip_end.ms,
    )

    print(app_config)


def run() -> None:
    app.meta()
