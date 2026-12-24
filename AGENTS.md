# Repository Guidelines

## Project Structure

The package lives in `src/reaction_pipify/`. Edit `cli.py` for Cyclopts argument handling and `compositor.py` for FFmpeg command generation, overlay timing, and encoding options. Keep timestamps and enums in `models.py`, profile loading in `config.py`, and shared defaults in `defaults.py`.

`config.example.toml` demonstrates profile inheritance. The files in `examples/` show Docker and FFmpeg commands for full renders and previews. Keep local media in the ignored `downloads/` and `output/` directories.

## Build and Development

Use Python 3.14, uv, and just. Run commands from the repository root.

- `uv sync` installs project and development dependencies into `.venv/`.
- `just run --help` lists CLI options and aliases.
- `just check` runs Ruff lint and formatting checks without editing files.
- `just lint` applies automatic fixes and formats code. Review the diff afterward.
- `uv build` creates a wheel and source distribution in `dist/`.

## Coding Style and Naming

Use four spaces, double quotes, and Ruff’s 100-character formatting target. Use `snake_case` for functions and fields, `PascalCase` for classes, and `UPPER_CASE` for constants. Follow the existing frozen dataclass pattern for options. Define CLI metadata with `Annotated` and Cyclopts `Parameter`. Use hyphens in CLI flags and TOML keys, as in `--pip-volume` and `pip-volume`.

## FFmpeg Command Generation

Keep `Compositor.build_command()` independent of local files and executables. Return a `list[str]` with each flag beside its value. Apply POSIX shell quoting only in `cli.py` with `shlex.join()`. The default `plan` mode requires `--source-dir` or a configured `source-dir`. Render mode remains a placeholder.

Calculate preview timing in integer milliseconds. Seek only the base input and shift both overlay video and audio to the preview timeline. Include up to 10 seconds of lead-in before the requested duration.

## Testing

Run `uv run python -m unittest discover -s tests` and `just check`. Name test files `tests/test_<module>.py`. Extend `tests/test_compositor.py` for command changes, covering Docker and host runtimes with both `h264_vaapi` and `libx264`.

Smoke-test a preview without media files.

```bash
just run -c config.example.toml -p test --base reaction.mp4 --pip episode.mp4 \
  --start 00:00:15 --end 00:01:00 --preview-duration 20
```

Expect one Docker command with the inherited source directory, `volume=0.5`, `overlay=40:40`, `-ss 00:00:05.000`, and `-t 30.000`.

## Commits and Pull Requests

Do not commit changes.  Do not create pull requests
