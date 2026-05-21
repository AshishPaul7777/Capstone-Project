"""Report router."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from api.v1.controllers.report_controller import ReportController
from models.report import ReportRequest, ReportResponse

router = APIRouter(prefix="/report", tags=["report"])


@router.post("/", response_model=ReportResponse)
async def report(
    request: Request,
    body: ReportRequest,
    controller: ReportController = Depends(ReportController),
):
    return await controller.handle(body)
