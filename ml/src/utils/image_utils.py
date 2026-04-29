"""Image utility functions for chart preprocessing."""

from PIL import Image
from pathlib import Path


def resize_for_model(image_path: str, max_size: int = 1280) -> Image.Image:
    """Resize image so the longest side is at most max_size pixels."""
    img = Image.open(image_path).convert("RGB")
    w, h = img.size

    if max(w, h) <= max_size:
        return img

    if w > h:
        new_w = max_size
        new_h = int(h * max_size / w)
    else:
        new_h = max_size
        new_w = int(w * max_size / h)

    return img.resize((new_w, new_h), Image.LANCZOS)


def validate_chart_image(image_path: str) -> tuple[bool, str]:
    """Validate that an image is a usable chart screenshot."""
    path = Path(image_path)
    if not path.exists():
        return False, "File does not exist"

    if path.suffix.lower() not in {".png", ".jpg", ".jpeg", ".webp"}:
        return False, f"Unsupported format: {path.suffix}"

    try:
        img = Image.open(image_path)
        w, h = img.size
    except Exception as e:
        return False, f"Cannot open image: {e}"

    if w < 200 or h < 200:
        return False, f"Image too small: {w}x{h} (minimum 200x200)"

    if w > 8000 or h > 8000:
        return False, f"Image too large: {w}x{h} (maximum 8000x8000)"

    return True, "OK"
