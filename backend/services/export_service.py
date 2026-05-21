"""Export service."""
from __future__ import annotations

from agents.export_agent import export_csv, export_pdf, export_sheets
from models.domain import ReportRecord
from models.report import ReportRequest, ReportResponse
from repositories.report_repository import ReportRepository


class ExportService:
    def __init__(self) -> None:
        self._repo = ReportRepository()

    async def create_report(self, req: ReportRequest) -> ReportResponse:
        if req.format == "csv":
            rows = [{"line": line} for line in req.content.splitlines() if line.strip()]
            csv_text = await export_csv(rows)
            rec = ReportRecord(title=req.title, content=csv_text, format="csv")
            rid = await self._repo.insert(rec)
            return ReportResponse(id=rid, title=req.title, format="csv", url=None)

        if req.format == "pdf":
            result = await export_pdf(req.title, req.content)
            rec = ReportRecord(
                title=req.title, content=req.content, format="pdf",
                minio_path=result.get("minio_path"),
            )
            rid = await self._repo.insert(rec)
            return ReportResponse(
                id=rid, title=req.title, format="pdf", url=result.get("url"),
            )

        if req.format == "sheets":
            rows = [["line"], *[[line] for line in req.content.splitlines() if line.strip()]]
            result = await export_sheets(req.title, rows)
            rec = ReportRecord(
                title=req.title, content=req.content, format="sheets",
                minio_path=result.get("url"),
            )
            rid = await self._repo.insert(rec)
            return ReportResponse(
                id=rid, title=req.title, format="sheets", url=result.get("url"),
            )

        return ReportResponse(id="", title=req.title, format=req.format, url=None)
