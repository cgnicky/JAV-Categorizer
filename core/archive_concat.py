"""Concatenate image files from multiple ZIP archives into one ZIP."""

from __future__ import annotations

import os
import zipfile
from collections.abc import Callable
from pathlib import Path

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


class ArchiveConcatError(ValueError):
    """Raised when concat inputs or output are invalid."""


def is_image_filename(name: str) -> bool:
    """Return True if the filename has a supported image extension."""
    return Path(name).suffix.lower() in IMAGE_EXTENSIONS


def get_sorted_image_entries(zip_path: Path) -> list[tuple[str, str]]:
    """Return (archive_path, member_name) for images in the zip, sorted by member path."""
    zip_path = Path(zip_path)
    entries: list[tuple[str, str]] = []
    with zipfile.ZipFile(zip_path, "r") as zf:
        for name in zf.namelist():
            if not name.endswith("/") and is_image_filename(name):
                entries.append((str(zip_path), name))
    entries.sort(key=lambda item: item[1])
    return entries


def collect_all_entries(zip_paths: list[Path]) -> list[tuple[str, str]]:
    """Collect image entries from all zip files in the given order."""
    all_entries: list[tuple[str, str]] = []
    for zip_path in zip_paths:
        all_entries.extend(get_sorted_image_entries(Path(zip_path)))
    return all_entries


def pad_index(index: int, total: int) -> str:
    """Return a zero-padded 1-based index (001, 0001) wide enough for total."""
    width = max(3, len(str(total)))
    return str(index).zfill(width)


def _normalized_path(path: Path) -> str:
    return os.path.normcase(os.path.abspath(path))


def _validate_inputs(zip_paths: list[Path], output_path: Path, output_raw: str) -> None:
    if not zip_paths:
        raise ArchiveConcatError("Select at least one ZIP archive.")
    if not output_raw:
        raise ArchiveConcatError("Set an output ZIP path.")
    if output_path.suffix.lower() != ".zip":
        raise ArchiveConcatError("Output file must be a .zip archive.")

    output_key = _normalized_path(output_path)
    for zip_path in zip_paths:
        if not zip_path.exists():
            raise ArchiveConcatError(f"Missing file: {zip_path}")
        if not zip_path.is_file() or not zipfile.is_zipfile(zip_path):
            raise ArchiveConcatError(f"Invalid ZIP: {zip_path}")
        if _normalized_path(zip_path) == output_key:
            raise ArchiveConcatError("Output path cannot be the same as an input archive.")


def concat_archives(
    zip_paths: list[Path],
    output_path: Path | str,
    on_progress: Callable[[str], None] | None = None,
    on_count: Callable[[int, int], None] | None = None,
) -> int:
    """
    Join image files from zip_paths into a single output zip.

    Archives are processed in list order. Images inside each archive are sorted
    by original member path and renamed 001.<ext>, 002.<ext>, ... across all zips.
    Returns the number of images written.
    """
    emit = on_progress or (lambda _message: None)
    count_cb = on_count or (lambda _done, _total: None)
    paths = [Path(path) for path in zip_paths]
    output_raw = str(output_path).strip() if output_path is not None else ""
    output = Path(output_raw) if output_raw else Path()

    _validate_inputs(paths, output, output_raw)

    try:
        entries = collect_all_entries(paths)
    except zipfile.BadZipFile as exc:
        raise ArchiveConcatError(f"Invalid ZIP: {exc}") from exc

    if not entries:
        raise ArchiveConcatError("No image files found in the selected ZIP archives.")

    total = len(entries)
    emit(f"Writing {total} image(s) to {output}")
    output.parent.mkdir(parents=True, exist_ok=True)

    wrote_output = False
    current_zip: zipfile.ZipFile | None = None
    current_archive = ""
    try:
        with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as out_zip:
            wrote_output = True
            for index, (archive_path, member_name) in enumerate(entries, start=1):
                if archive_path != current_archive:
                    if current_zip is not None:
                        current_zip.close()
                    current_zip = zipfile.ZipFile(archive_path, "r")
                    current_archive = archive_path
                    emit(f"Reading {Path(archive_path).name}")
                ext = Path(member_name).suffix.lower()
                new_name = f"{pad_index(index, total)}{ext}"
                data = current_zip.read(member_name)
                out_zip.writestr(new_name, data)
                count_cb(index, total)
                if index % 10 == 0 or index == total:
                    emit(f"Processed {index}/{total} image(s)")
    except Exception:
        if current_zip is not None:
            current_zip.close()
            current_zip = None
        if wrote_output and output.exists():
            try:
                output.unlink()
            except OSError:
                pass
        raise
    finally:
        if current_zip is not None:
            current_zip.close()

    emit(f"Finished writing {total} image(s) to {output}")
    return total
