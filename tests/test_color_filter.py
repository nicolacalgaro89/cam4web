import io

import pytest
from PIL import Image

from agent.color_filter import filter_jpeg, reduce_magenta, validate_strength


def test_selective_suppression_preserves_other_colours():
    image = Image.new("RGB", (4, 1))
    image.putdata([(140, 70, 130), (20, 150, 30), (200, 30, 20), (100, 100, 100)])
    filtered = reduce_magenta(image, 1)
    pixels = [filtered.getpixel((x, 0)) for x in range(4)]
    assert max(pixels[0]) - min(pixels[0]) == 0
    assert pixels[1:] == [image.getpixel((x, 0)) for x in range(1, 4)]
    partial = reduce_magenta(image, 0.5).getpixel((0, 0))
    assert 0 < max(partial) - min(partial) < 70
    assert reduce_magenta(image, 0).tobytes() == image.tobytes()


def test_jpeg_and_disabled_passthrough():
    assert filter_jpeg(b"unmodified", 0) == b"unmodified"
    buffer = io.BytesIO()
    Image.new("RGB", (32, 24), (140, 70, 130)).save(buffer, "JPEG")
    with Image.open(io.BytesIO(filter_jpeg(buffer.getvalue(), 0.85))) as result:
        assert result.format == "JPEG"
        assert result.size == (32, 24)
        pixel = result.getpixel((16, 12))
        assert max(pixel) - min(pixel) < 20


@pytest.mark.parametrize("strength", [-1, 1.1, float("nan"), float("inf")])
def test_invalid_strength(strength):
    with pytest.raises(ValueError):
        validate_strength(strength)
