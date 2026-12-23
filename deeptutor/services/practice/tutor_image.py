"""Prepare an ephemeral, metadata-free upload for the vision model."""

from base64 import b64encode
from io import BytesIO

MAX_IMAGE_BYTES = 8 * 1024**2


def as_jpeg(content: bytes) -> str:
    from PIL import Image, ImageOps

    try:
        with Image.open(BytesIO(content), formats=["JPEG", "PNG", "WEBP"]) as original:
            if original.width * original.height > 25_000_000 or getattr(
                original, "is_animated", False
            ):
                raise ValueError
            original.thumbnail((1600, 1600), Image.Resampling.LANCZOS)
            view = ImageOps.exif_transpose(original).convert("RGBA")
            clean = Image.new("RGB", view.size, "white")
            clean.paste(view, mask=view.getchannel("A"))
            stream = BytesIO()
            clean.save(stream, "JPEG", quality=88, optimize=True)
            return "data:image/jpeg;base64," + b64encode(stream.getvalue()).decode("ascii")
    except (Image.DecompressionBombError, OSError, ValueError, SyntaxError) as exc:
        raise ValueError("请提供清晰的静态 JPG、PNG 或 WebP 图片，最多 2500 万像素。") from exc
