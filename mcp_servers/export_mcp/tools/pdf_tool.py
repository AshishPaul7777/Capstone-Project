"""WeasyPrint PDF export → MinIO."""
from __future__ import annotations

import io
import os
import uuid
from datetime import timedelta

from jinja2 import Environment, FileSystemLoader, select_autoescape
from minio import Minio
from weasyprint import HTML

TEMPLATE_DIR = os.environ.get("TEMPLATE_DIR", "/app/templates")
MINIO_ENDPOINT = os.environ.get("MINIO_ENDPOINT", "minio:9000")
# Public host the browser will hit. Defaults to localhost:9000 (host-mapped port).
MINIO_PUBLIC_ENDPOINT = os.environ.get("MINIO_PUBLIC_ENDPOINT", "localhost:9000")
MINIO_USER = os.environ.get("MINIO_ROOT_USER", "minioadmin")
MINIO_PASS = os.environ.get("MINIO_ROOT_PASSWORD", "minioadmin123")
BUCKET = "reports"


def _env() -> Environment:
    return Environment(
        loader=FileSystemLoader(TEMPLATE_DIR),
        autoescape=select_autoescape(["html"]),
    )


def export_pdf(title: str, content: str) -> dict:
    template = _env().get_template("report.html")
    html = template.render(title=title, content=content)
    pdf_bytes = HTML(string=html).write_pdf()

    # Internal client (used for upload/bucket ops, talks to minio:9000)
    client = Minio(MINIO_ENDPOINT, access_key=MINIO_USER,
                   secret_key=MINIO_PASS, secure=False)
    if not client.bucket_exists(BUCKET):
        client.make_bucket(BUCKET)

    object_name = f"{uuid.uuid4()}.pdf"
    client.put_object(
        BUCKET, object_name,
        data=io.BytesIO(pdf_bytes), length=len(pdf_bytes),
        content_type="application/pdf",
    )

    # Public client (used ONLY to sign URLs). Same credentials, public host so
    # the signature matches what the browser will send as the Host header.
    # `region` is required so the SDK doesn't call the public endpoint to
    # discover it (that call would fail from inside the container).
    public_client = Minio(MINIO_PUBLIC_ENDPOINT, access_key=MINIO_USER,
                          secret_key=MINIO_PASS, secure=False,
                          region="us-east-1")
    url = public_client.presigned_get_object(
        BUCKET, object_name, expires=timedelta(hours=24),
    )
    return {"object": object_name, "url": url, "minio_path": f"{BUCKET}/{object_name}"}
