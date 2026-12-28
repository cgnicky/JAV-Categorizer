from pathlib import Path
from unittest.mock import MagicMock, patch

import bs4

from core.actor_lookup import extract_actor_name, validate_search_result
from core.actor_searcher import (
    SORT_BY_COUNT,
    SORT_BY_NAME,
    ActorGroup,
    group_files_by_actor,
    move_actor_groups,
    scan_first_level_mp4,
    sort_actor_groups,
)
from core.filesystem import move_classified_file


def test_scan_first_level_mp4_only(tmp_path: Path):
    (tmp_path / "A.mp4").write_bytes(b"a")
    (tmp_path / "B.avi").write_bytes(b"b")
    nested = tmp_path / "sub"
    nested.mkdir()
    (nested / "C.mp4").write_bytes(b"c")

    assert scan_first_level_mp4(tmp_path) == ["A.mp4"]


def test_group_files_by_actor_uses_lookup(tmp_path: Path):
    lookup = MagicMock()
    lookup.lookup.side_effect = lambda code, media_path=None: {
        "ABS-105": "Actor A",
        "CUS-1": "Actor B",
    }.get(code, "Others")

    groups = group_files_by_actor(
        tmp_path,
        ["ABS-105 foo.mp4", "CUS-1 bar.mp4", "ABS-105.mp4"],
        lookup,
        db_path=tmp_path / "empty.db",
    )
    by_actor = {g.actor: g.files for g in groups}
    assert by_actor["Actor A"] == ["ABS-105 foo.mp4", "ABS-105.mp4"]
    assert by_actor["Actor B"] == ["CUS-1 bar.mp4"]


def test_sort_actor_groups_by_name_and_file_count():
    groups = [
        ActorGroup("Zed", ["a.mp4"], checked=True),
        ActorGroup("Ann", ["b.mp4", "c.mp4", "d.mp4"], checked=False),
        ActorGroup("Mia", ["e.mp4", "f.mp4"], checked=True),
        ActorGroup("Bob", ["g.mp4", "h.mp4"], checked=True),
    ]

    by_name = sort_actor_groups(groups, SORT_BY_NAME)
    assert [g.actor for g in by_name] == ["Ann", "Bob", "Mia", "Zed"]

    by_count = sort_actor_groups(groups, SORT_BY_COUNT)
    assert [g.actor for g in by_count] == ["Ann", "Bob", "Mia", "Zed"]
    assert [len(g.files) for g in by_count] == [3, 2, 2, 1]
    assert by_count[0].checked is False


def test_move_actor_groups(tmp_path: Path):
    (tmp_path / "ABS-105.mp4").write_bytes(b"a")
    (tmp_path / "CUS-1.mp4").write_bytes(b"b")
    groups = [
        ActorGroup("Actor A", ["ABS-105.mp4"], checked=True),
        ActorGroup("Actor B", ["CUS-1.mp4"], checked=False),
    ]

    messages = move_actor_groups(tmp_path, groups)

    assert (tmp_path / "Actor A" / "ABS-105.mp4").exists()
    assert (tmp_path / "CUS-1.mp4").exists()
    assert any("Moved:" in msg for msg in messages)


def test_move_actor_groups_skips_failed_file_and_continues(tmp_path: Path):
    (tmp_path / "LOCK-1.mp4").write_bytes(b"a")
    (tmp_path / "OK-2.mp4").write_bytes(b"b")
    groups = [ActorGroup("Actor A", ["LOCK-1.mp4", "OK-2.mp4"], checked=True)]
    def flaky_move(base_path, filename, actor_name, on_message=None):
        if filename == "LOCK-1.mp4":
            if on_message:
                on_message("Failed to move LOCK-1.mp4: file in use")
            return "Failed: LOCK-1.mp4"
        return move_classified_file(base_path, filename, actor_name, on_message)

    log: list[str] = []
    with patch("core.actor_searcher.move_classified_file", side_effect=flaky_move):
        messages = move_actor_groups(tmp_path, groups, on_message=log.append)

    assert (tmp_path / "LOCK-1.mp4").exists()
    assert (tmp_path / "Actor A" / "OK-2.mp4").exists()
    assert any(msg.startswith("Failed:") for msg in messages)
    assert any(msg.startswith("Moved:") for msg in messages)
    assert any("Skipped LOCK-1.mp4" in line for line in log)
    assert any("1 moved, 1 skipped" in line for line in log)


def test_validate_and_extract_single_result():
    soup = bs4.BeautifulSoup(
        "<html><head><title>Ok</title></head>"
        "<body><div class='video'><span class='star'>Yua</span></div></body></html>",
        "html.parser",
    )
    assert validate_search_result(soup) is True
    assert extract_actor_name(soup, "SSIS-001") == "Yua"


def test_extract_actor_follows_multiple_results():
    list_soup = bs4.BeautifulSoup(
        """
        <html><body>
          <div class="videos">
            <a title="ABC-123 Sample" href="./?v=javli1">ABC-123</a>
          </div>
        </body></html>
        """,
        "html.parser",
    )
    driver = MagicMock()
    driver.title = "Ok"
    driver.html = "<html><body><span class='star'>Actor A</span></body></html>"
    assert extract_actor_name(list_soup, "ABC-123", driver) == "Actor A"
