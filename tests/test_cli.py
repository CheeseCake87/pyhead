from pathlib import Path

import pytest
from click.testing import CliRunner

pytest.importorskip("PIL")
from PIL import Image  # noqa: E402

from pyhead._cli import cli  # noqa: E402
from pyhead._favicon_gen import fit, size_from_filename  # noqa: E402
from pyhead.elements import Favicon  # noqa: E402


@pytest.fixture
def source(tmp_path: Path) -> Path:
    path = tmp_path / "logo.png"
    Image.new("RGB", (300, 200), (200, 30, 30)).save(path)
    return path


def _run(tmp_path: Path, *args: str):
    runner = CliRunner()
    with runner.isolated_filesystem(temp_dir=tmp_path):
        result = runner.invoke(cli, ["favicons", *args])
        return result, Path.cwd()


def test_generates_every_referenced_file(tmp_path: Path, source: Path):
    runner = CliRunner()
    out = tmp_path / "out"
    result = runner.invoke(
        cli, ["favicons", "-s", str(source), "-o", str(out), "-hp", "/static"]
    )
    assert result.exit_code == 0, result.output

    for meta in Favicon._icon_reference.values():
        name = meta["generated_filename"]
        path = out / name
        assert path.is_file(), name
        with Image.open(path) as img:
            if name.endswith(".ico"):
                assert img.ico.sizes() == {(16, 16), (32, 32)}
            else:
                assert img.size == size_from_filename(name)
                assert img.mode == "RGBA"

    html = (out / "favicon-delete_me_after_use.html").read_text()
    assert 'href="/static/favicon-32x32.png"' in html
    py = (out / "favicon-delete_me_after_use.py").read_text()
    assert 'png_icon_32_href="/static/favicon-32x32.png"' in py


def test_skip_code_generation(tmp_path: Path, source: Path):
    out = tmp_path / "out"
    result = CliRunner().invoke(
        cli, ["favicons", "-s", str(source), "-o", str(out), "-scg"]
    )
    assert result.exit_code == 0, result.output
    assert (out / "favicon.ico").is_file()
    assert not (out / "favicon-delete_me_after_use.html").exists()
    assert not (out / "favicon-delete_me_after_use.py").exists()


def test_unsupported_source_fails(tmp_path: Path):
    bad = tmp_path / "logo.bmp"
    bad.write_bytes(b"x")
    result = CliRunner().invoke(cli, ["favicons", "-s", str(bad)])
    assert result.exit_code != 0
    assert "incorrect format" in result.output


def test_unreadable_image_fails(tmp_path: Path):
    bad = tmp_path / "logo.png"
    bad.write_bytes(b"not an image")
    result = CliRunner().invoke(
        cli, ["favicons", "-s", str(bad), "-o", str(tmp_path / "out")]
    )
    assert result.exit_code != 0
    assert "Could not read image" in result.output


def test_source_is_required():
    result = CliRunner().invoke(cli, ["favicons"])
    assert result.exit_code != 0
    assert "--source" in result.output


def test_fit_preserves_aspect_and_centres():
    wide = Image.new("RGBA", (400, 100), (0, 0, 255, 255))
    out = fit(wide, (100, 100))
    assert out.size == (100, 100)
    # scaled to 100x25, centred vertically: top row transparent, middle opaque
    assert out.getpixel((50, 0))[3] == 0
    assert out.getpixel((50, 50))[3] == 255


def test_size_from_filename():
    assert size_from_filename("mstile-310x150.png") == (310, 150)
    with pytest.raises(ValueError):
        size_from_filename("favicon.png")


def test_svg_source(tmp_path: Path):
    pytest.importorskip("resvg_py")
    svg = tmp_path / "logo.svg"
    svg.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 10">'
        '<rect width="20" height="10" fill="red"/></svg>'
    )
    out = tmp_path / "out"
    result = CliRunner().invoke(
        cli, ["favicons", "-s", str(svg), "-o", str(out), "-scg"]
    )
    assert result.exit_code == 0, result.output
    with Image.open(out / "favicon-32x32.png") as img:
        assert img.size == (32, 32)
        # 2:1 source centred: top transparent, middle red
        assert img.getpixel((16, 0))[3] == 0
        assert img.getpixel((16, 16))[:3] == (255, 0, 0)
