"""Feedback router."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from api.v1.controllers.feedback_controller import FeedbackController
from models.feedback import FeedbackRequest, FeedbackResponse

router = APIRouter(prefix="/feedback", tags=["feedback"])


@router.post("/", response_model=FeedbackResponse)
async def feedback(
    request: Request,
    body: FeedbackRequest,
    controller: FeedbackController = Depends(FeedbackController),
):
    return await controller.handle(body)
