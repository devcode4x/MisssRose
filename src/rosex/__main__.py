from __future__ import annotations

import asyncio
import inspect
from collections.abc import Awaitable
from typing import Any

from rosex.app import main as application_main


def run() -> None:
    """Start ROSE X from `python -m rosex` or the `rose-x` command."""

    result: Any = application_main()

    if inspect.isawaitable(result):
        asyncio.run(result)


if __name__ == "__main__":
    run()
