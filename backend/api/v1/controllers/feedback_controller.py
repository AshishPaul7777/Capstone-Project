"""Feedback controller."""
from __future__ import annotations

from fastapi import Depends

from models.feedback import FeedbackRequest, FeedbackResponse
from services.feedback_service import FeedbackService


class FeedbackController:
    def __init__(self, service: FeedbackService = Depends(FeedbackService)) -> None:
        self.service = service

    async def handle(self, request: FeedbackRequest) -> FeedbackResponse:
        return await self.service.record(request)
