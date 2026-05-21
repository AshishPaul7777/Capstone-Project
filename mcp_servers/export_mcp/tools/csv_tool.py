"""CSV export."""
from __future__ import annotations

import io
import pandas as pd


def export_csv(rows: list[dict]) -> str:
    if not rows:
        return ""
    df = pd.DataFrame(rows)
    buf = io.StringIO()
    df.to_csv(buf, index=False)
    return buf.getvalue()
