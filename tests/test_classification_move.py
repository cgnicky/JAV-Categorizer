from pathlib import Path
from unittest.mock import patch

from core.actor_searcher import ActorGroup, move_actor_groups
from core.filesystem import move_classified_file, move_file


def test_move_luxu_to_series_folder(tmp_path: Path):
    (tmp_path / "LUXU-001.mp4").write_bytes(b"x")
    msg = move_classified_file(tmp_path, "LUXU-001.mp4", "Ignored Actor")
    assert (tmp_path / "LUXU-Series" / "LUXU-001.mp4").exists()
    assert "LUXU-Series" in msg


def test_move_duplicate_to_existed(tmp_path: Path):
    actor_dir = tmp_path / "Actor A"
    actor_dir.mkdir()
    (actor_dir / "SSIS-100.mp4").write_bytes(b"old")
    (tmp_path / "SSIS-100.mp4").write_bytes(b"new")
    msg = move_classified_file(tmp_path, "SSIS-100.mp4", "Actor A")
    assert (tmp_path / "Existed" / "SSIS-100.mp4").exists()
    assert "Existed" in msg


def test_move_actor_groups_uses_classifier_rules(tmp_path: Path):
    (tmp_path / "CUS-1.mp4").write_bytes(b"a")
    groups = [ActorGroup("Actor B", ["CUS-1.mp4"], checked=True)]
    move_actor_groups(tmp_path, groups)
    assert (tmp_path / "Actor B" / "CUS-1.mp4").exists()


def test_move_file_retries_when_windows_reports_file_in_use(tmp_path: Path):
    src = tmp_path / "ABP-088.mp4"
    dest_dir = tmp_path / "Suzumura Airi"
    dest_dir.mkdir()
    src.write_bytes(b"video")
    calls = {"n": 0}
    real_move = __import__("shutil").move

    def flaky_move(source, dest):
        calls["n"] += 1
        if calls["n"] < 3:
            err = PermissionError(13, "The process cannot access the file", str(source))
            err.winerror = 32
            raise err
        return real_move(source, dest)

    messages: list[str] = []
    with patch("core.filesystem.shutil.move", side_effect=flaky_move), patch(
        "core.filesystem.time.sleep"
    ):
        ok = move_file(src, dest_dir, messages.append)

    assert ok is True
    assert calls["n"] == 3
    assert (dest_dir / "ABP-088.mp4").exists()
    assert any("retrying move" in msg.lower() for msg in messages)


def test_move_classified_file_reports_failure_when_locked(tmp_path: Path):
    src = tmp_path / "ABP-088.mp4"
    src.write_bytes(b"video")

    def always_locked(source, dest):
        err = PermissionError(13, "The process cannot access the file", str(source))
        err.winerror = 32
        raise err

    with patch("core.filesystem.shutil.move", side_effect=always_locked), patch(
        "core.filesystem.time.sleep"
    ):
        msg = move_classified_file(tmp_path, "ABP-088.mp4", "Suzumura Airi")

    assert msg.startswith("Failed:")
    assert src.exists()
    assert not (tmp_path / "Suzumura Airi" / "ABP-088.mp4").exists()
