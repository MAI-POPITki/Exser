from base64 import b64decode
from binascii import Error
from io import BytesIO
from typing import Annotated

from fastapi import Response
from PIL import Image, UnidentifiedImageError
from pydantic import Field

from app.core.exceptions import BadRequestError

MAX_PHOTO_BYTES = 750 * 1024
PhotoInput = Annotated[str, Field(min_length=1, max_length=4 * ((MAX_PHOTO_BYTES + 2) // 3))]


def prepare_photo(encoded: str) -> bytes:
    try:
        data = b64decode(encoded, validate=True)
        if len(data) > MAX_PHOTO_BYTES:
            raise ValueError
        with Image.open(BytesIO(data), formats=["JPEG"]) as image:
            if max(image.size) > 1600:
                raise ValueError
            # Re-encode pixels without the original metadata.
            output = BytesIO()
            image.convert("RGB").save(output, "JPEG", quality=78, optimize=True)
        if output.tell() > MAX_PHOTO_BYTES:
            raise ValueError
        return output.getvalue()
    except (Error, ValueError, UnidentifiedImageError, OSError, Image.DecompressionBombError):
        raise BadRequestError("Не удалось обработать фото", code="INVALID_PHOTO") from None


def photo_response(data: bytes, *, private: bool = False) -> Response:
    return Response(
        data,
        media_type="image/jpeg",
        headers={
            "Cache-Control": "private, no-store" if private else "no-cache",
            "X-Content-Type-Options": "nosniff",
        },
    )
