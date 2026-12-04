from pathlib import Path
from textwrap import dedent
from typing import Optional

import click

from ._favicon_gen import SUPPORTED_EXTENSIONS, FaviconGenerationError, generate
from .elements import Link, Favicon


def check_source(source: Path) -> Optional[Path]:
    if source.is_file() and source.suffix.lower() in SUPPORTED_EXTENSIONS:
        return source
    else:
        return None


def _join_href(prefix: str, filename: str) -> str:
    if not prefix:
        return filename
    return f"{prefix if prefix.endswith('/') else prefix + '/'}{filename}"


py_file = """\
from pyhead.elements import Favicon

Favicon(
    ico_icon_href="{_ico_icon_href}",
    png_icon_16_href="{_png_icon_16_href}",
    png_icon_32_href="{_png_icon_32_href}",
    png_icon_64_href="{_png_icon_64_href}",
    png_icon_96_href="{_png_icon_96_href}",
    png_icon_180_href="{_png_icon_180_href}",
    png_icon_196_href="{_png_icon_196_href}",
    png_apple_touch_icon_57_href="{_png_apple_touch_icon_57_href}",
    png_apple_touch_icon_60_href="{_png_apple_touch_icon_60_href}",
    png_apple_touch_icon_72_href="{_png_apple_touch_icon_72_href}",
    png_apple_touch_icon_76_href="{_png_apple_touch_icon_76_href}",
    png_apple_touch_icon_114_href="{_png_apple_touch_icon_114_href}",
    png_apple_touch_icon_120_href="{_png_apple_touch_icon_120_href}",
    png_apple_touch_icon_144_href="{_png_apple_touch_icon_144_href}",
    png_apple_touch_icon_152_href="{_png_apple_touch_icon_152_href}",
    png_apple_touch_icon_167_href="{_png_apple_touch_icon_167_href}",
    png_apple_touch_icon_180_href="{_png_apple_touch_icon_180_href}",
    png_mstile_70_href="{_png_mstile_70_href}",
    png_mstile_270_href="{_png_mstile_270_href}",
    png_mstile_310x150_href="{_png_mstile_310x150_href}",
    png_mstile_310_href="{_png_mstile_310_href}",
)"""


@click.group()
def cli() -> None:
    pass


@cli.command("favicons")
@click.option(
    "--source",
    "-s",
    type=click.Path(),
    required=True,
    help="Path to the raw favicon file.",
)
@click.option(
    "--output",
    "-o",
    type=click.Path(),
    help="Folder to save the generated favicons.",
    default="favicons",
)
@click.option(
    "--href-prefix",
    "-hp",
    type=click.STRING,
    help="value to prefix the href attribute of the link tag",
    default="",
)
@click.option(
    "--skip-code-generation",
    "-scg",
    is_flag=True,
    help="Skip generating the html and python code",
)
def generate_favicons(
    source: Path, output: Path, href_prefix: str, skip_code_generation: bool
) -> None:
    """
    Generate favicons from a source image, supported file formats are
    [png, jpg, jpeg, gif, svg, tiff, webp].

    Paths are relative to the current working directory.
    """
    cwd = Path.cwd()
    output_dir = cwd / output

    raw_favicon = check_source(cwd / source)
    html_code = output_dir / "favicon-delete_me_after_use.html"
    object_code = output_dir / "favicon-delete_me_after_use.py"

    if raw_favicon is None:
        raise click.ClickException(
            "Source file either does not exist, or is the incorrect format of "
            "[png, jpg, jpeg, gif, svg, tiff, webp]"
        )

    favicon_tags = Favicon()

    try:
        generate(
            raw_favicon,
            output_dir,
            (
                meta["generated_filename"]
                for meta in favicon_tags._icon_reference.values()
            ),
        )
    except FaviconGenerationError as e:
        raise click.ClickException(str(e)) from e

    if skip_code_generation:
        return

    for icon, meta in favicon_tags._icon_reference.items():
        setattr(
            favicon_tags,
            icon,
            Link(
                **{k: v for k, v in meta.items() if k != "generated_filename"},
                href=_join_href(href_prefix, meta["generated_filename"]),
            ),
        )

    html_code.write_text(favicon_tags(), encoding="utf-8")
    object_code.write_text(
        dedent(
            py_file.format(
                **{
                    k: _join_href(href_prefix, v["generated_filename"])
                    for k, v in favicon_tags._icon_reference.items()
                }
            )
        ),
        encoding="utf-8",
    )


if __name__ == "__main__":
    cli()
