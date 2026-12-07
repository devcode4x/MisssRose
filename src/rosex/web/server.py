from __future__ import annotations

import asyncio
from typing import Any

import uvicorn
from fastapi import FastAPI

from rosex.web.captcha_app import build_captcha_router


class WebServer:
    def __init__(
        self,
        *,
        client: Any,
        redis: Any,
        session_factory: Any,
        settings: Any,
        host: str = "0.0.0.0",
        port: int = 8080,
    ) -> None:
        self.app = FastAPI(title="ROSE X Web")
        self.app.include_router(
            build_captcha_router(
                client=client,
                redis=redis,
                session_factory=session_factory,
                settings=settings,
            )
        )
        self.config = uvicorn.Config(
            self.app, host=host, port=port, log_level="info", lifespan="off"
        )
        self.server = uvicorn.Server(self.config)
        self._task: asyncio.Task[None] | None = None

    def start(self) -> None:
        if self._task is None:
            self._task = asyncio.create_task(self.server.serve())

    async def stop(self) -> None:
        if self._task is not None:
            self.server.should_exit = True
            await self._task
            self._task = None
