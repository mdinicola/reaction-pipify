# Show all available commands by default
default:
    @just --list

# Auto-fix lint issues and format code
lint:
    uv run ruff check --fix .
    uv run ruff format .

# Run strict CI checks without modifying files
check:
    uv run ruff check .
    uv run ruff format --check .

run *args:
    uv run reaction-pipify {{args}}