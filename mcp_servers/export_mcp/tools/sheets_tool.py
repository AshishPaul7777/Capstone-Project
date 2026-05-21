"""Google Sheets export."""
from __future__ import annotations

import json
import os

import gspread
from google.oauth2.service_account import Credentials

SCOPES = ["https://www.googleapis.com/auth/spreadsheets",
          "https://www.googleapis.com/auth/drive"]


def push_sheets(title: str, rows: list[list]) -> dict:
    svc_json = os.environ.get("GOOGLE_SHEETS_SERVICE_ACCOUNT_JSON", "")
    if not svc_json:
        return {"error": "GOOGLE_SHEETS_SERVICE_ACCOUNT_JSON not configured"}
    info = json.loads(svc_json)
    creds = Credentials.from_service_account_info(info, scopes=SCOPES)
    client = gspread.authorize(creds)
    sh = client.create(title)
    ws = sh.sheet1
    if rows:
        ws.update("A1", rows)
    return {"spreadsheet_id": sh.id, "url": sh.url}
