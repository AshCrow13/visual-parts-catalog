from fastapi import HTTPException, UploadFile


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
