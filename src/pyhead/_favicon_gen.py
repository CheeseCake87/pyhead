"""
Favicon image generation, used by the ``pyhead favicons`` CLI command.

Replaces the unmaintained ``favicons`` package with Pillow. SVG sources
are rasterised with ``resvg-py``.
"""

import io
import re
from pathlib import Path
from typing import TYPE_CHECKING, Iterable

if TYPE_CHECKING:
    from PIL.Image import Image

SUPPORTED_EXTENSIONS = (
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".svg",
    ".tiff",
    ".tif",
    ".webp",
)

ICO_SIZES = ((16, 16), (32, 32))  # matches Favicon's sizes="16x16 32x32"

# The largest size any generated icon needs; SVGs are rasterised at this size.
_SVG_RENDER_SIZE = 512

_SIZE_IN_NAME = re.compile(r"(\d+)x(\d+)")


class FaviconGenerationError(Exception):
    pass


def _require_pillow() -> None:
    try:
        import PIL  # noqa: F401
    except ImportError as e:
        raise FaviconGenerationError(
            "Pillow is required to generate favicons. "
            "Install it with 'pip install pyhead[favicons]' or 'pip install pillow'."
        ) from e


def load_source(source: Path) -> "Image":
    """Open ``source`` as an RGBA Pillow image."""
    _require_pillow()
    from PIL import Image, UnidentifiedImageError

    if source.suffix.lower() == ".svg":
        try:
            import resvg_py
        except ImportError as e:
            raise FaviconGenerationError(
                "SVG sources need 'resvg-py'. "
                "Install it with 'pip install pyhead[favicons]' or 'pip install resvg-py'."
            ) from e
        try:
            png_bytes = resvg_py.svg_to_bytes(
                svg_path=str(source), width=_SVG_RENDER_SIZE
            )
        except Exception as e:
            raise FaviconGenerationError(f"Could not render SVG: {source}") from e
        return Image.open(io.BytesIO(png_bytes)).convert("RGBA")

    try:
        img: Image.Image = Image.open(source)
    except UnidentifiedImageError as e:
        raise FaviconGenerationError(f"Could not read image: {source}") from e
    with img:
        img.seek(0)  # first frame of animated GIF/WebP
        return img.convert("RGBA")


def fit(image: "Image", size: tuple[int, int]) -> "Image":
    """
    Scale ``image`` to fit inside ``size`` keeping its aspect ratio, and
    centre it on a transparent canvas of exactly ``size``.
    """
    from PIL import Image, ImageOps

    scaled = ImageOps.contain(image, size, method=Image.Resampling.LANCZOS)
    canvas = Image.new("RGBA", size, (0, 0, 0, 0))
    canvas.paste(
        scaled,
        ((size[0] - scaled.width) // 2, (size[1] - scaled.height) // 2),
        scaled,
    )
    return canvas


def size_from_filename(filename: str) -> tuple[int, int]:
    match = _SIZE_IN_NAME.search(filename)
    if match is None:
        raise ValueError(f"No WIDTHxHEIGHT size in filename: {filename}")
    return int(match.group(1)), int(match.group(2))


def generate(source: Path, output_dir: Path, filenames: Iterable[str]) -> list[Path]:
    """
    Write each of ``filenames`` into ``output_dir``, generated from ``source``.

    ``.png`` names must contain their size (e.g. ``favicon-32x32.png``);
    ``.ico`` files are written as a multi-resolution icon of ``ICO_SIZES``.
    Returns the written paths.
    """
    image = load_source(source)
    output_dir.mkdir(parents=True, exist_ok=True)

    written: list[Path] = []
    for filename in dict.fromkeys(filenames):  # de-dupe, keep order
        target = output_dir / filename
        if target.suffix.lower() == ".ico":
            largest = max(ICO_SIZES)
            fit(image, largest).save(target, format="ICO", sizes=list(ICO_SIZES))
        else:
            fit(image, size_from_filename(filename)).save(
                target, format="PNG", optimize=True
            )
        written.append(target)
    return written
