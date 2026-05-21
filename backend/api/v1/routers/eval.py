"""Eval router."""
from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, Depends, Request

from api.v1.controllers.eval_controller import EvalController
from models.eval import EvalRequest, EvalResponse

router = APIRouter(prefix="/eval", tags=["eval"])


@router.post("/", response_model=EvalResponse)
async def eval_endpoint(
    request: Request,
    body: EvalRequest,
    background: BackgroundTasks,
    controller: EvalController = Depends(EvalController),
):
    return await controller.handle(body, background)
