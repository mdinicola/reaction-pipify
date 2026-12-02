from typing import Annotated

from cyclopts import App, Parameter, Token
from cyclopts.config import Toml

from .config import DEFAULT_CONFIG, AppConfig
from .models import Timestamp

app = App()


def _parse_timestamp(_type, tokens: list[Token]) -> Timestamp:
    return Timestamp.from_string(tokens[0].value)


@app.meta.default
def launcher(
    *tokens: Annotated[str, Parameter(show=False, allow_leading_hyphen=True)],
    profile: Annotated[str, Parameter(alias="-p", help="Config profile to use")] = "default",
) -> None:
    app.config = Toml("config.toml", root_keys=("profiles", profile), must_exist=True)
    app(tokens)


@app.default
def main(
    *,
    base_file: Annotated[
        str,
        Parameter(
            alias="--base", help="File to use for the base video.  Usually the reaction video"
        ),
    ],
    pip_file: Annotated[
        str,
        Parameter(
            alias="--pip", help="File to use for the overlay video.  Usually the original video"
        ),
    ],
    output_file: Annotated[
        str | None,
        Parameter(
            alias="-o",
            help="Name for the combined video file.  It will be written to the folder"
            "defined in --source-dir",
        ),
    ] = None,
    pip_start: Annotated[
        Timestamp,
        Parameter(
            alias="--start",
            help="Time to start the overlay video.  Format is 'HH:MM:SS.mmm'",
            converter=_parse_timestamp,
            n_tokens=1,
            accepts_keys=False,
        ),
    ],
    pip_end: Annotated[
        Timestamp,
        Parameter(
            alias="--end",
            help="Time to stop the overlay video.  Format is 'HH:MM:SS.mmm",
            converter=_parse_timestamp,
            n_tokens=1,
            accepts_keys=False,
        ),
    ],
    app_config: Annotated[AppConfig, Parameter(name="*")] = DEFAULT_CONFIG,
) -> None:

    print(f"base file: {base_file}")
    print(f"pip file: {pip_file}")
    print(f"output file: {output_file}")

    print(pip_start.text, pip_start.seconds, pip_start.ms)
    print(pip_end.text, pip_end.seconds, pip_end.ms)

    print(app_config)


def run() -> None:
    app.meta()
