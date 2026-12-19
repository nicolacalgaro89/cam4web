"""Optional, lightweight NoIR magenta suppression using Pillow (no NumPy)."""

import io
import math


def validate_strength(strength):
    if not math.isfinite(strength) or not 0 <= strength <= 1:
        raise ValueError("Magenta reduction must be a finite number between 0 and 1")
    return strength


def reduce_magenta(image, strength):
    """Desaturate purple/pink smoothly; this does not restore visible-light colours."""
    from PIL import Image

    validate_strength(strength)
    rgb = image.convert("RGB")
    if strength == 0:
        return rgb.copy()
    hue = rgb.convert("HSV").getchannel("H")
    # Pillow hue spans 0..255. Fade into/out of the purple/pink range to avoid edges.
    weights = [max(0, min(1, (h - 175) / 20, (250 - h) / 15)) for h in range(256)]
    mask = hue.point([round(255 * strength * weight) for weight in weights])
    neutral = rgb.convert("L").convert("RGB")
    return Image.composite(neutral, rgb, mask)


def filter_jpeg(jpeg, strength):
    validate_strength(strength)
    if strength == 0:
        return jpeg
    from PIL import Image

    with Image.open(io.BytesIO(jpeg)) as image:
        corrected = reduce_magenta(image, strength)
        output = io.BytesIO()
        corrected.save(output, format="JPEG", quality=85)
    return output.getvalue()
