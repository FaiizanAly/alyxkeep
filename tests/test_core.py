"""Unit tests for core settings, deduplicator, and organizer modules."""

from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path

from core.deduplicator import apply_auto_select, delete_files, find_duplicates
from core.organizer import (
    build_organize_preview,
    categorize_file,
    execute_organize,
    has_undo_log,
    undo_last_organize,
)
from core.settings import SettingsManager, format_date, format_size, format_timestamp


def test_date_and_size_formatters() -> None:
    dt = datetime(2026, 12, 9, 15, 45)
    assert format_date(dt) == "DEC 09, 2026"
    assert format_timestamp(dt) == "DEC 09, 2026, 3:45 PM"
    assert format_size(0) == "0 B"
    assert format_size(1024) == "1.0 KB"
    assert format_size(2 * 1024 * 1024) == "2.00 MB"


def test_settings_persistence(tmp_path: Path) -> None:
    cfg = tmp_path / "settings.json"
    mgr = SettingsManager(cfg)
    mgr.settings.duplicates_roots = [str(tmp_path / "dup")]
    mgr.settings.organizer_roots = [str(tmp_path / "org")]
    mgr.settings.auto_select_rule = "newest"
    mgr.save()

    reloaded = SettingsManager(cfg)
    assert reloaded.settings.duplicates_roots == [str(tmp_path / "dup")]
    assert reloaded.settings.organizer_roots == [str(tmp_path / "org")]
    assert reloaded.settings.auto_select_rule == "newest"


def test_find_duplicates_and_unchecked_isolation(tmp_path: Path) -> None:
    checked_dir = tmp_path / "checked"
    unchecked_dir = tmp_path / "unchecked"
    checked_dir.mkdir()
    unchecked_dir.mkdir()

    f1 = checked_dir / "1.jpg"
    f2 = checked_dir / "random.jpg"
    f3 = checked_dir / "unique.txt"
    f_unchecked = unchecked_dir / "ignored_copy.jpg"

    payload = b"exact-binary-content-12345"
    f1.write_bytes(payload)
    f2.write_bytes(payload)
    f3.write_bytes(b"different-content")
    f_unchecked.write_bytes(payload)

    # Set distinct mtimes so f1 is oldest
    os.utime(f1, (1000, 1000))
    os.utime(f2, (2000, 2000))

    groups = find_duplicates([checked_dir], auto_select_rule="oldest")
    assert len(groups) == 1
    grp = groups[0]
    found_paths = {e.path for e in grp.entries}
    assert found_paths == {f1, f2}
    assert f_unchecked not in found_paths

    # Oldest (f1) is kept, f2 is marked Delete
    keep_map = {e.path: e.keep for e in grp.entries}
    assert keep_map[f1] is True
    assert keep_map[f2] is False
    assert grp.all_marked_delete is False

    # Newest rule flips keep to f2
    apply_auto_select(groups, rule="newest")
    keep_map = {e.path: e.keep for e in grp.entries}
    assert keep_map[f2] is True
    assert keep_map[f1] is False

    # Permanent delete test on f1
    deleted, errors = delete_files([f1], permanent=True)
    assert errors == []
    assert deleted == [f1]
    assert not f1.exists()
    assert f2.exists()


def test_organizer_preview_collision_move_and_undo(tmp_path: Path) -> None:
    src_a = tmp_path / "src_a"
    src_b = tmp_path / "src_b"
    dest = tmp_path / "organized"
    src_a.mkdir()
    src_b.mkdir()

    p1 = src_a / "photo.jpg"
    p2 = src_b / "photo.jpg"
    doc = src_a / "notes.pdf"
    p1.write_bytes(b"img-1")
    p2.write_bytes(b"img-2")
    doc.write_bytes(b"pdf-1")

    assert categorize_file(p1) == "Photos"
    assert categorize_file(doc) == "Documents"

    plan = build_organize_preview([src_a, src_b], dest)
    assert len(plan) == 3
    target_names = {item.target.name for item in plan}
    assert "photo.jpg" in target_names
    assert "photo_1.jpg" in target_names
    assert "notes.pdf" in target_names

    undo_log = tmp_path / "undo_log.json"
    completed, errors = execute_organize(plan, mode="move", undo_log_path=undo_log)
    assert completed == 3
    assert errors == []
    assert not p1.exists()
    assert not p2.exists()
    assert not doc.exists()
    assert has_undo_log(undo_log) is True

    restored, undo_errors = undo_last_organize(undo_log)
    assert restored == 3
    assert undo_errors == []
    assert p1.exists() and p1.read_bytes() == b"img-1"
    assert p2.exists() and p2.read_bytes() == b"img-2"
    assert doc.exists() and doc.read_bytes() == b"pdf-1"
    assert has_undo_log(undo_log) is False
