"""Chat router."""
from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, Depends, Request

from api.v1.controllers.chat_controller import ChatController
from middleware.rate_limit import limiter
from models.chat import ChatRequest, ChatResponse

router = APIRouter(prefix="/chat", tags=["chat"])


@router.post("/", response_model=ChatResponse)
@limiter.limit("10/minute")
async def chat(
    request: Request,
    body: ChatRequest,
    background: BackgroundTasks,
    controller: ChatController = Depends(ChatController),
):
    return await controller.handle(body, background)
