"""A/B controller."""
from __future__ import annotations

from fastapi import BackgroundTasks, Depends

from models.ab import ABRequest, ABResponse, ABWinner
from services.ab_service import ABService


class ABController:
    def __init__(self, service: ABService = Depends(ABService)) -> None:
        self.service = service

    async def handle(self, request: ABRequest, background: BackgroundTasks) -> ABResponse:
        return await self.service.serve(request, background)

    async def winner(self) -> ABWinner:
        return await self.service.declare_winner()
