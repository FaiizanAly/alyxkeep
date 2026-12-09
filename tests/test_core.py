"""Unit tests for core settings, deduplicator, and organizer modules."""

from __future__ import annotations

import os
import tempfile
import unittest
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


class TestAlyxkeepCore(unittest.TestCase):
    """Core logic tests for settings, duplicate detection, and organizer."""

    def test_date_and_size_formatters(self) -> None:
        dt = datetime(2026, 12, 9, 15, 45)
        self.assertEqual(format_date(dt), "DEC 09, 2026")
        self.assertEqual(format_timestamp(dt), "DEC 09, 2026, 3:45 PM")
        self.assertEqual(format_size(0), "0 B")
        self.assertEqual(format_size(1024), "1.0 KB")
        self.assertEqual(format_size(2 * 1024 * 1024), "2.00 MB")

    def test_settings_persistence(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            cfg = tmp_path / "settings.json"
            mgr = SettingsManager(cfg)
            mgr.settings.duplicates_roots = [str(tmp_path / "dup")]
            mgr.settings.organizer_roots = [str(tmp_path / "org")]
            mgr.settings.auto_select_rule = "newest"
            mgr.save()

            reloaded = SettingsManager(cfg)
            self.assertEqual(reloaded.settings.duplicates_roots, [str(tmp_path / "dup")])
            self.assertEqual(reloaded.settings.organizer_roots, [str(tmp_path / "org")])
            self.assertEqual(reloaded.settings.auto_select_rule, "newest")

    def test_cross_folder_duplicates_with_different_filenames(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            folder_one = tmp_path / "folder_one"
            folder_two = tmp_path / "folder_two"
            folder_one.mkdir()
            folder_two.mkdir()

            file_a = folder_one / "original_name.jpg"
            file_b = folder_two / "completely_different_name.jpg"
            payload = b"\xff\xd8\xff\xe0identical-image-payload-bytes-987654321"
            file_a.write_bytes(payload)
            file_b.write_bytes(payload)

            groups = find_duplicates([folder_one, folder_two])
            self.assertEqual(len(groups), 1)
            found_paths = {e.path for e in groups[0].entries}
            self.assertEqual(found_paths, {file_a, file_b})

    def test_find_duplicates_and_unchecked_isolation(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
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

            os.utime(f1, (1000, 1000))
            os.utime(f2, (2000, 2000))

            groups = find_duplicates([checked_dir], auto_select_rule="oldest")
            self.assertEqual(len(groups), 1)
            grp = groups[0]
            found_paths = {e.path for e in grp.entries}
            self.assertEqual(found_paths, {f1, f2})
            self.assertNotIn(f_unchecked, found_paths)

            keep_map = {e.path: e.keep for e in grp.entries}
            self.assertTrue(keep_map[f1])
            self.assertFalse(keep_map[f2])
            self.assertFalse(grp.all_marked_delete)

            apply_auto_select(groups, rule="newest")
            keep_map = {e.path: e.keep for e in grp.entries}
            self.assertTrue(keep_map[f2])
            self.assertFalse(keep_map[f1])

            deleted, errors = delete_files([f1], permanent=True)
            self.assertEqual(errors, [])
            self.assertEqual(deleted, [f1])
            self.assertFalse(f1.exists())
            self.assertTrue(f2.exists())

    def test_organizer_preview_collision_move_and_undo(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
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

            self.assertEqual(categorize_file(p1), "Photos")
            self.assertEqual(categorize_file(doc), "Documents")

            plan = build_organize_preview([src_a, src_b], dest)
            self.assertEqual(len(plan), 3)
            target_names = {item.target.name for item in plan}
            self.assertIn("photo.jpg", target_names)
            self.assertIn("photo_1.jpg", target_names)
            self.assertIn("notes.pdf", target_names)

            undo_log = tmp_path / "undo_log.json"
            completed, errors = execute_organize(plan, mode="move", undo_log_path=undo_log)
            self.assertEqual(completed, 3)
            self.assertEqual(errors, [])
            self.assertFalse(p1.exists())
            self.assertFalse(p2.exists())
            self.assertFalse(doc.exists())
            self.assertTrue(has_undo_log(undo_log))

            restored, undo_errors = undo_last_organize(undo_log)
            self.assertEqual(restored, 3)
            self.assertEqual(undo_errors, [])
            self.assertTrue(p1.exists() and p1.read_bytes() == b"img-1")
            self.assertTrue(p2.exists() and p2.read_bytes() == b"img-2")
            self.assertTrue(doc.exists() and doc.read_bytes() == b"pdf-1")
            self.assertFalse(has_undo_log(undo_log))

    def test_organizer_blocks_dest_inside_source_and_excludes_unchecked(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            checked_src = tmp_path / "checked"
            unchecked_sub = checked_src / "unchecked_sub"
            dest = tmp_path / "dest"
            checked_src.mkdir()
            unchecked_sub.mkdir()
            dest.mkdir()

            keep_file = checked_src / "UPPER.JPG"
            skip_file = unchecked_sub / "skip.mp4"
            keep_file.write_bytes(b"jpg-bytes")
            skip_file.write_bytes(b"mp4-bytes")

            # Destination inside checked source must be blocked
            with self.assertRaises(ValueError):
                build_organize_preview([checked_src], checked_src / "inside")

            # Unchecked subfolder must not be touched
            plan = build_organize_preview([checked_src], dest)
            self.assertEqual(len(plan), 1)
            self.assertEqual(plan[0].source, keep_file)
            self.assertEqual(plan[0].category, "Photos")

            # Copy mode preserves original
            completed, errors = execute_organize(plan, mode="copy")
            self.assertEqual(completed, 1)
            self.assertEqual(errors, [])
            self.assertTrue(keep_file.exists())
            self.assertTrue((dest / "Photos" / "UPPER.JPG").exists())
            self.assertTrue(skip_file.exists())


if __name__ == "__main__":
    unittest.main()
