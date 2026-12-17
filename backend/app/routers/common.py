import hmac
from typing import Annotated

from fastapi import Header, HTTPException, Request, UploadFile


def require_write_auth(
    request: Request,
    x_api_key: Annotated[str | None, Header(alias="X-API-Key")] = None,
) -> None:
    """Enforce X-API-Key header on write operations when CATALOG_API_KEY is configured."""
    expected_key: str | None = request.app.state.settings.api_key
    if not expected_key:
        return
    if not x_api_key or not hmac.compare_digest(x_api_key, expected_key):
        raise HTTPException(
            status_code=401,
            detail="API key inválida o ausente.",
        )


async def read_upload_limited(
    upload: UploadFile,
    max_bytes: int,
    chunk_size: int = 64 * 1024,
) -> bytes:
    """Read an uploaded file in chunks and abort with HTTP 413 if it exceeds max_bytes."""
    buffer = bytearray()
    while True:
        chunk = await upload.read(chunk_size)
        if not chunk:
            break
        buffer.extend(chunk)
        if len(buffer) > max_bytes:
            max_mb = max_bytes / (1024 * 1024)
            limit_label = (
                f"{max_mb:.1f} MB" if max_bytes >= 1024 * 1024 else f"{max_bytes} bytes"
            )
            raise HTTPException(
                status_code=413,
                detail=f"La imagen supera el tamaño máximo permitido ({limit_label}).",
            )
    return bytes(buffer)


def require_non_blank(value: str, field_label: str) -> str:
    """Strip whitespace and raise HTTP 422 if the resulting string is empty."""
    cleaned = value.strip()
    if not cleaned:
        raise HTTPException(
            status_code=422,
            detail=f"El campo '{field_label}' no puede estar vacío.",
        )
    return cleaned
