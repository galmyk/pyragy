"""Allow running the CLI with ``python -m pyragy``."""

from .cli import main

if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
