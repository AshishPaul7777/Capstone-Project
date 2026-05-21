"""Report controller."""
from __future__ import annotations

from fastapi import Depends

from models.report import ReportRequest, ReportResponse
from services.export_service import ExportService


class ReportController:
    def __init__(self, service: ExportService = Depends(ExportService)) -> None:
        self.service = service

    async def handle(self, request: ReportRequest) -> ReportResponse:
        return await self.service.create_report(request)
