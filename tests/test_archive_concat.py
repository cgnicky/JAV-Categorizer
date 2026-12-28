import zipfile
from pathlib import Path

import pytest

from core.archive_concat import (
    ArchiveConcatError,
    collect_all_entries,
    concat_archives,
    get_sorted_image_entries,
    is_image_filename,
    pad_index,
)
from workers.concat_worker import ConcatWorker


def _write_zip(path: Path, members: dict[str, bytes]) -> Path:
    with zipfile.ZipFile(path, "w") as zf:
        for name, data in members.items():
            zf.writestr(name, data)
    return path


def test_is_image_filename() -> None:
    assert is_image_filename("a.jpg") is True
    assert is_image_filename("a.JPEG") is True
    assert is_image_filename("a.png") is True
    assert is_image_filename("a.WEBP") is True
    assert is_image_filename("a.txt") is False
    assert is_image_filename("folder/") is False


def test_pad_index_is_one_based_width() -> None:
    assert pad_index(1, 10) == "001"
    assert pad_index(10, 10) == "010"
    assert pad_index(1, 300) == "001"
    assert pad_index(300, 300) == "300"
    assert pad_index(1, 1000) == "0001"
    assert pad_index(1000, 1000) == "1000"


def test_get_sorted_image_entries(tmp_path: Path) -> None:
    zip_path = _write_zip(
        tmp_path / "a.zip",
        {"a03.jpg": b"c", "a01.jpg": b"a", "a02.jpg": b"b"},
    )
    names = [entry[1] for entry in get_sorted_image_entries(zip_path)]
    assert names == ["a01.jpg", "a02.jpg", "a03.jpg"]


def test_get_sorted_image_entries_skips_non_images(tmp_path: Path) -> None:
    zip_path = _write_zip(
        tmp_path / "a.zip",
        {"a01.jpg": b"a", "readme.txt": b"x", "nested/a02.png": b"b", "folder/": b""},
    )
    names = [entry[1] for entry in get_sorted_image_entries(zip_path)]
    assert names == ["a01.jpg", "nested/a02.png"]


def test_collect_all_entries_preserves_archive_order(tmp_path: Path) -> None:
    a_zip = _write_zip(tmp_path / "a.zip", {"002.jpg": b"2", "001.jpg": b"1"})
    b_zip = _write_zip(tmp_path / "b.zip", {"002.jpg": b"4", "001.jpg": b"3"})
    names = [entry[1] for entry in collect_all_entries([a_zip, b_zip])]
    assert names == ["001.jpg", "002.jpg", "001.jpg", "002.jpg"]


def test_concat_archives_renames_continuously(tmp_path: Path) -> None:
    a_zip = _write_zip(tmp_path / "image_a.zip", {"001.jpg": b"a1", "002.jpg": b"a2"})
    b_zip = _write_zip(tmp_path / "image_b.zip", {"001.jpg": b"b1", "002.jpg": b"b2"})
    c_zip = _write_zip(tmp_path / "image_c.zip", {"001.jpg": b"c1", "002.jpg": b"c2"})
    output = tmp_path / "joined.zip"

    count = concat_archives([a_zip, b_zip, c_zip], output)

    assert count == 6
    with zipfile.ZipFile(output, "r") as zf:
        names = zf.namelist()
        assert names == ["001.jpg", "002.jpg", "003.jpg", "004.jpg", "005.jpg", "006.jpg"]
        assert zf.read("001.jpg") == b"a1"
        assert zf.read("002.jpg") == b"a2"
        assert zf.read("003.jpg") == b"b1"
        assert zf.read("004.jpg") == b"b2"
        assert zf.read("005.jpg") == b"c1"
        assert zf.read("006.jpg") == b"c2"


def test_concat_archives_mixed_extensions(tmp_path: Path) -> None:
    zip_path = _write_zip(
        tmp_path / "mixed.zip",
        {"1.png": b"p", "2.webp": b"w", "3.JPEG": b"j"},
    )
    output = tmp_path / "out.zip"
    count = concat_archives([zip_path], output)
    assert count == 3
    with zipfile.ZipFile(output, "r") as zf:
        assert zf.namelist() == ["001.png", "002.webp", "003.jpeg"]


def test_concat_archives_empty_images_raises(tmp_path: Path) -> None:
    zip_path = _write_zip(tmp_path / "empty.zip", {"readme.txt": b"no images"})
    output = tmp_path / "out.zip"
    with pytest.raises(ArchiveConcatError, match="No image files"):
        concat_archives([zip_path], output)
    assert not output.exists()


def test_concat_archives_missing_zip_raises(tmp_path: Path) -> None:
    with pytest.raises(ArchiveConcatError, match="Missing file"):
        concat_archives([tmp_path / "missing.zip"], tmp_path / "out.zip")


def test_concat_archives_invalid_zip_raises(tmp_path: Path) -> None:
    bad = tmp_path / "bad.zip"
    bad.write_text("not a zip", encoding="utf-8")
    with pytest.raises(ArchiveConcatError, match="Invalid ZIP"):
        concat_archives([bad], tmp_path / "out.zip")


def test_concat_archives_output_equals_input_raises(tmp_path: Path) -> None:
    zip_path = _write_zip(tmp_path / "same.zip", {"001.jpg": b"a"})
    with pytest.raises(ArchiveConcatError, match="same as an input"):
        concat_archives([zip_path], zip_path)


def test_concat_archives_requires_inputs_and_zip_output(tmp_path: Path) -> None:
    zip_path = _write_zip(tmp_path / "a.zip", {"001.jpg": b"a"})
    with pytest.raises(ArchiveConcatError, match="at least one"):
        concat_archives([], tmp_path / "out.zip")
    with pytest.raises(ArchiveConcatError, match="output ZIP"):
        concat_archives([zip_path], "")
    with pytest.raises(ArchiveConcatError, match=r"\.zip"):
        concat_archives([zip_path], tmp_path / "out.cbz")


def test_concat_worker_writes_output(tmp_path: Path) -> None:
    zip_path = _write_zip(tmp_path / "a.zip", {"002.jpg": b"b", "001.jpg": b"a"})
    output = tmp_path / "out.zip"
    worker = ConcatWorker([zip_path], output)
    lines: list[str] = []
    worker.start(on_result=lines.append)
    worker.join(timeout=5)
    assert worker.error is None
    assert worker.count == 2
    with zipfile.ZipFile(output, "r") as zf:
        assert zf.namelist() == ["001.jpg", "002.jpg"]
