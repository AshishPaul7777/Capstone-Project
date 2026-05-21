"""A/B router."""
from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, Depends, Request

from api.v1.controllers.ab_controller import ABController
from models.ab import ABRequest, ABResponse, ABWinner

router = APIRouter(prefix="/ab", tags=["ab"])


@router.post("/", response_model=ABResponse)
async def ab(
    request: Request,
    body: ABRequest,
    background: BackgroundTasks,
    controller: ABController = Depends(ABController),
):
    return await controller.handle(body, background)


@router.get("/winner", response_model=ABWinner)
async def winner(controller: ABController = Depends(ABController)):
    return await controller.winner()
