import os
import shutil
import time
from pathlib import Path
from typing import Callable

MessageFn = Callable[[str], None]

# Windows sharing / lock violations (Explorer thumbnails, antivirus, indexers).
_FILE_IN_USE_WINERRORS = {32, 33}
_MOVE_RETRY_DELAYS = (0.25, 0.5, 0.75, 1.0, 1.5, 2.0)


def ensure_directory(
    path: str | Path,
    on_message: MessageFn | None = None,
    *,
    quiet: bool = True,
) -> None:
    if os.path.exists(path):
        return
    try:
        os.makedirs(path, exist_ok=True)
        if not quiet and on_message:
            on_message(f"Successfully created the directory {path}")
    except OSError as error:
        if on_message:
            on_message(f"Directory {path} failed to be created: {error}")


def _is_file_in_use(error: OSError) -> bool:
    winerror = getattr(error, "winerror", None)
    if winerror in _FILE_IN_USE_WINERRORS:
        return True
    text = str(error).lower()
    return "being used by another process" in text or "sharing violation" in text


def move_file(
    src: str | Path,
    dest: str | Path,
    on_message: MessageFn | None = None,
    *,
    quiet: bool = True,
) -> bool:
    src_path = Path(src)
    last_error: OSError | None = None
    attempts = 1 + len(_MOVE_RETRY_DELAYS)

    for attempt in range(attempts):
        try:
            shutil.move(str(src_path), str(dest))
            if not quiet and on_message:
                on_message(f"Moved {src_path} to {dest}")
            return True
        except OSError as error:
            last_error = error
            if not _is_file_in_use(error) or attempt >= attempts - 1:
                break
            delay = _MOVE_RETRY_DELAYS[attempt]
            if on_message:
                on_message(
                    f"File in use, retrying move ({attempt + 1}/{attempts - 1}): {src_path.name}"
                )
            time.sleep(delay)

    if on_message and last_error is not None:
        on_message(f"Failed to move {src_path} to {dest}: {last_error}")
    return False


def classification_destination(base_path: Path, filename: str, actor_name: str) -> Path:
    """Target folder for classifier / actor searcher (LUXU/GANA series or actor name)."""
    upper = filename.upper()
    if "LUXU" in upper:
        return base_path / "LUXU-Series"
    if "GANA" in upper:
        return base_path / "GANA-Series"
    return base_path / actor_name


def move_classified_file(
    base_path: Path,
    filename: str,
    actor_name: str,
    on_message: MessageFn | None = None,
) -> str:
    """Move one media file using the same rules as the JAV classifier."""
    src = base_path / filename
    if not src.is_file():
        return f"Missing: {filename}"

    dest_dir = classification_destination(base_path, filename, actor_name)
    ensure_directory(dest_dir, on_message)
    target_file = dest_dir / filename
    if target_file.is_file():
        dest_dir = base_path / "Existed"
        ensure_directory(dest_dir, on_message)
        if move_file(src, dest_dir, on_message):
            return f"Moved duplicate: {filename} -> Existed/"
        return f"Failed: {filename}"

    if move_file(src, dest_dir, on_message):
        return f"Moved: {filename} -> {dest_dir.name}/"
    return f"Failed: {filename}"
