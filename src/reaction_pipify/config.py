from dataclasses import dataclass, field
from pathlib import Path
from typing import Annotated

from cyclopts import Parameter
from cyclopts.config import Toml
from platformdirs import user_config_path

from .compositor import EncodingOptions, PipOptions
from .defaults import DEFAULT_CONFIG_FILE, DEFAULT_PROFILE
from .models import RunMode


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

    preview: Annotated[
        int, Parameter(help="Generate a preview for the specified number of seconds")
    ] = 60

    pip_options: Annotated[PipOptions, Parameter(name="*")] = field(default_factory=PipOptions)

    encoding_options: Annotated[EncodingOptions, Parameter(name="*")] = field(
        default_factory=EncodingOptions
    )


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
