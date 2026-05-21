"""Chat controller."""
from __future__ import annotations

from fastapi import BackgroundTasks, Depends, HTTPException

from models.chat import ChatRequest, ChatResponse
from services.chat_service import ChatService


class ChatController:
    def __init__(self, service: ChatService = Depends(ChatService)) -> None:
        self.service = service

    async def handle(self, request: ChatRequest, background: BackgroundTasks) -> ChatResponse:
        if not request.message.strip():
            raise HTTPException(400, "Message cannot be empty")
        result = await self.service.process_message(
            request.message, request.session_id, background=background,
        )
        return ChatResponse(
            response=result.text, sources=result.sources,
            query_id=result.query_id or "", variant=result.variant,
        )
