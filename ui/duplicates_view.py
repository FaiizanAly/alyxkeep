"""Duplicates Finder view with content hashing, thumbnails, and safety guardrails."""

from __future__ import annotations

import queue
import threading
from pathlib import Path
from typing import Callable

import customtkinter as ctk
from PIL import Image, ImageOps

from core.deduplicator import (
    DuplicateGroup,
    FileEntry,
    delete_entries,
    find_duplicates,
)
from core.organizer import categorize_file
from core.settings import SettingsManager, format_date, format_size
from ui.duplicate_review_window import DuplicateReviewWindow
from ui.folder_tree import FolderTreeSelector
from ui.modals import ForceDeleteModal, GuideModal
from ui.theme import (
    ACCENT,
    ACCENT_HOVER,
    ACCENT_SOFT,
    BG_CARD,
    BG_HOVER,
    BG_MAIN,
    BORDER,
    DANGER,
    DANGER_HOVER,
    DANGER_SOFT,
    SUCCESS,
    SUCCESS_SOFT,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    font,
)

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".tiff", ".tif", ".ico"}

BADGE_MAP = {
    "Photos": ("IMG", "#0071E3"),
    "Videos": ("VID", "#AF52DE"),
    "Documents": ("DOC", "#FF9500"),
    "Audio": ("AUD", "#34C759"),
    "Archives": ("ARC", "#5856D6"),
    "Others": ("FILE", "#6E6E73"),
}


class DuplicatesView(ctk.CTkFrame):
    """Tool 1: Content-based exact duplicate finder and safe cleaner."""

    def __init__(
        self,
        master: ctk.CTkBaseClass,
        settings_manager: SettingsManager,
    ) -> None:
        super().__init__(master, fg_color=BG_MAIN)
        self.settings_manager = settings_manager
        self._groups: list[DuplicateGroup] = []
        self._review_window: DuplicateReviewWindow | None = None
        self._cancel_event: threading.Event | None = None
        self._scan_thread: threading.Thread | None = None
        self._scan_queue: queue.Queue[tuple] = queue.Queue()
        self._thumb_refs: list[ctk.CTkImage] = []

        # Track per-group and per-entry UI widgets for instant updates
        self._group_warnings: dict[int, ctk.CTkLabel] = {}
        self._entry_buttons: dict[tuple[int, int], ctk.CTkButton] = {}

        self._build_ui()

    def _build_ui(self) -> None:
        # Header
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=24, pady=(20, 10))

        title_col = ctk.CTkFrame(header, fg_color="transparent")
        title_col.pack(side="left", fill="x", expand=True)

        ctk.CTkLabel(
            title_col,
            text="Duplicates",
            font=font(24, "bold"),
            text_color=TEXT_PRIMARY,
            anchor="w",
        ).pack(fill="x")

        ctk.CTkLabel(
            title_col,
            text="Find and remove exact duplicate files by content, regardless of filename.",
            font=font(12),
            text_color=TEXT_SECONDARY,
            anchor="w",
        ).pack(fill="x")

        ctk.CTkButton(
            header,
            text="?",
            width=32,
            height=32,
            corner_radius=16,
            fg_color=BG_CARD,
            hover_color=BG_HOVER,
            border_width=1,
            border_color=BORDER,
            text_color=TEXT_PRIMARY,
            font=font(14, "bold"),
            command=lambda: GuideModal(self.winfo_toplevel(), topic="duplicates"),
        ).pack(side="right", anchor="n")

        # Dismissible Welcome Card on first launch
        self._welcome_card: ctk.CTkFrame | None = None
        if self.settings_manager.settings.show_welcome_card:
            self._build_welcome_card()

        # Folder Tree Selector (isolated state for Duplicates)
        self.folder_tree = FolderTreeSelector(
            self,
            on_change=self._on_folders_changed,
            height=150,
        )
        self.folder_tree.pack(fill="x", padx=24, pady=(0, 12))
        self.folder_tree.load_state(
            self.settings_manager.settings.duplicates_roots,
            self.settings_manager.settings.duplicates_checked,
        )

        # Controls & Progress Bar
        controls = ctk.CTkFrame(
            self,
            fg_color=BG_CARD,
            corner_radius=12,
            border_width=1,
            border_color=BORDER,
        )
        controls.pack(fill="x", padx=24, pady=(0, 12))

        top_ctrl = ctk.CTkFrame(controls, fg_color="transparent")
        top_ctrl.pack(fill="x", padx=14, pady=(12, 8))

        self._scan_btn = ctk.CTkButton(
            top_ctrl,
            text="Scan for Duplicates",
            width=160,
            height=34,
            corner_radius=8,
            fg_color=ACCENT,
            hover_color=ACCENT_HOVER,
            text_color="#FFFFFF",
            font=font(13, "bold"),
            command=self._start_scan,
        )
        self._scan_btn.pack(side="left")

        self._cancel_btn = ctk.CTkButton(
            top_ctrl,
            text="Cancel",
            width=80,
            height=34,
            corner_radius=8,
            fg_color=BG_MAIN,
            hover_color=BG_HOVER,
            border_width=1,
            border_color=BORDER,
            text_color=TEXT_PRIMARY,
            font=font(12),
            state="disabled",
            command=self._cancel_scan,
        )
        self._cancel_btn.pack(side="left", padx=(8, 0))

        self._review_btn = ctk.CTkButton(
            top_ctrl,
            text="Open Review Window (0 groups)",
            width=210,
            height=34,
            corner_radius=8,
            fg_color=BG_MAIN,
            hover_color=BG_HOVER,
            border_width=1,
            border_color=ACCENT,
            text_color=ACCENT,
            font=font(12, "bold"),
            state="disabled",
            command=self.open_review_window,
        )
        self._review_btn.pack(side="left", padx=(8, 0))

        self._force_delete_btn = ctk.CTkButton(
            top_ctrl,
            text="Force Delete",
            width=116,
            height=34,
            corner_radius=8,
            fg_color=DANGER_SOFT,
            hover_color="#FAD2D0",
            border_width=1,
            border_color=DANGER,
            text_color=DANGER,
            font=font(12, "bold"),
            state="disabled",
            command=self._open_force_delete,
        )
        self._force_delete_btn.pack(side="right", padx=(8, 0))

        self._delete_btn = ctk.CTkButton(
            top_ctrl,
            text="Delete Selected",
            width=132,
            height=34,
            corner_radius=8,
            fg_color=DANGER,
            hover_color=DANGER_HOVER,
            text_color="#FFFFFF",
            font=font(13, "bold"),
            state="disabled",
            command=self._delete_selected,
        )
        self._delete_btn.pack(side="right")

        self._space_label = ctk.CTkLabel(
            top_ctrl,
            text="0 B will be freed",
            font=font(12, "bold"),
            text_color=ACCENT,
        )
        self._space_label.pack(side="right", padx=(0, 14))

        prog_row = ctk.CTkFrame(controls, fg_color="transparent")
        prog_row.pack(fill="x", padx=14, pady=(0, 12))

        self._progress = ctk.CTkProgressBar(
            prog_row,
            height=8,
            corner_radius=4,
            fg_color=BORDER,
            progress_color=ACCENT,
        )
        self._progress.set(0)
        self._progress.pack(side="left", fill="x", expand=True, padx=(0, 12))

        self._status_label = ctk.CTkLabel(
            prog_row,
            text="Ready to scan.",
            font=font(11),
            text_color=TEXT_SECONDARY,
            width=260,
            anchor="e",
        )
        self._status_label.pack(side="right")

        # Results Scroll Area
        self._results_scroll = ctk.CTkScrollableFrame(
            self,
            fg_color=BG_MAIN,
            corner_radius=12,
            border_width=1,
            border_color=BORDER,
        )
        self._results_scroll.pack(fill="both", expand=True, padx=24, pady=(0, 20))
        self._show_empty_results("Add folders above and click 'Scan for Duplicates' to begin.")

    def _build_welcome_card(self) -> None:
        card = ctk.CTkFrame(
            self,
            fg_color=ACCENT_SOFT,
            corner_radius=12,
            border_width=1,
            border_color=ACCENT,
        )
        card.pack(fill="x", padx=24, pady=(0, 12))
        self._welcome_card = card

        inner = ctk.CTkFrame(card, fg_color="transparent")
        inner.pack(fill="x", padx=14, pady=10)

        text_col = ctk.CTkFrame(inner, fg_color="transparent")
        text_col.pack(side="left", fill="x", expand=True)

        ctk.CTkLabel(
            text_col,
            text="Welcome to alyxkeep",
            font=font(13, "bold"),
            text_color=TEXT_PRIMARY,
            anchor="w",
        ).pack(fill="x")

        ctk.CTkLabel(
            text_col,
            text="Add folders, inspect exact duplicates safely, or switch to Organizer to sort scattered files.",
            font=font(12),
            text_color=TEXT_SECONDARY,
            anchor="w",
        ).pack(fill="x")

        ctk.CTkButton(
            inner,
            text="Dismiss",
            width=76,
            height=28,
            corner_radius=8,
            fg_color=BG_MAIN,
            hover_color=BG_HOVER,
            border_width=1,
            border_color=BORDER,
            text_color=TEXT_PRIMARY,
            font=font(11, "bold"),
            command=self._dismiss_welcome,
        ).pack(side="right")

    def _dismiss_welcome(self) -> None:
        if self._welcome_card is not None:
            self._welcome_card.destroy()
            self._welcome_card = None
        self.settings_manager.settings.show_welcome_card = False
        self.settings_manager.save()

    def _on_folders_changed(self, roots: list[str], checked: list[str]) -> None:
        self.settings_manager.settings.duplicates_roots = roots
        self.settings_manager.settings.duplicates_checked = checked
        self.settings_manager.save()

    def _show_empty_results(self, message: str) -> None:
        for w in self._results_scroll.winfo_children():
            w.destroy()
        self._thumb_refs.clear()
        self._group_warnings.clear()
        self._entry_buttons.clear()
        ctk.CTkLabel(
            self._results_scroll,
            text=message,
            font=font(13),
            text_color=TEXT_SECONDARY,
        ).pack(pady=48)

    def _start_scan(self) -> None:
        checked = self.folder_tree.get_checked_folders()
        if not checked:
            self._status_label.configure(text="Please check at least one folder.")
            return

        self._scan_btn.configure(state="disabled")
        self._cancel_btn.configure(state="normal")
        self._delete_btn.configure(state="disabled")
        self._force_delete_btn.configure(state="disabled")
        self._progress.set(0)
        self._status_label.configure(text="Starting scan...")

        self._cancel_event = threading.Event()
        self._scan_queue = queue.Queue()
        s = self.settings_manager.settings

        def worker() -> None:
            try:
                groups = find_duplicates(
                    checked_folders=checked,
                    auto_select_rule=s.auto_select_rule,
                    preferred_folder=s.preferred_folder,
                    progress_callback=lambda frac, msg: self._scan_queue.put(("progress", frac, msg)),
                    cancel_event=self._cancel_event,
                )
                cancelled = self._cancel_event.is_set() if self._cancel_event else False
                self._scan_queue.put(("done", groups, cancelled))
            except Exception as exc:  # noqa: BLE001
                self._scan_queue.put(("error", str(exc)))

        self._scan_thread = threading.Thread(target=worker, daemon=True)
        self._scan_thread.start()
        self.after(40, self._poll_scan_queue)

    def _poll_scan_queue(self) -> None:
        if not self.winfo_exists():
            return
        finished = False
        while True:
            try:
                item = self._scan_queue.get_nowait()
            except queue.Empty:
                break
            kind = item[0]
            if kind == "progress":
                self._update_progress(item[1], item[2])
            elif kind == "done":
                self._on_scan_finished(item[1], item[2])
                finished = True
            elif kind == "error":
                self._on_scan_error(item[1])
                finished = True
        if not finished:
            self.after(40, self._poll_scan_queue)

    def _on_scan_error(self, message: str) -> None:
        self._scan_btn.configure(state="normal")
        self._cancel_btn.configure(state="disabled")
        self._progress.set(0)
        self._status_label.configure(text=f"Scan error: {message}")

    def _cancel_scan(self) -> None:
        if self._cancel_event:
            self._cancel_event.set()
            self._status_label.configure(text="Cancelling scan...")

    def _update_progress(self, fraction: float, message: str) -> None:
        self._progress.set(max(0.0, min(1.0, fraction)))
        self._status_label.configure(text=message)

    def _on_scan_finished(self, groups: list[DuplicateGroup], cancelled: bool) -> None:
        self._scan_btn.configure(state="normal")
        self._cancel_btn.configure(state="disabled")
        if cancelled:
            self._progress.set(0)
            self._status_label.configure(text="Scan cancelled.")
            return

        self._groups = groups
        self._render_results()
        if self._groups:
            self.open_review_window()

    def open_review_window(self) -> None:
        """Open (or focus) the dedicated two-column Duplicate Review Window."""
        if not self._groups:
            return
        if self._review_window is not None and self._review_window.winfo_exists():
            self._review_window.focus_force()
            return
        self._review_window = DuplicateReviewWindow(
            self.winfo_toplevel(),
            groups=self._groups,
            settings_manager=self.settings_manager,
            on_groups_updated=self._on_review_updated,
        )

    def _on_review_updated(self, groups: list[DuplicateGroup], status_message: str) -> None:
        self._groups = groups
        self._render_results()
        if status_message:
            self._status_label.configure(text=status_message)

    def _render_results(self) -> None:
        for w in self._results_scroll.winfo_children():
            w.destroy()
        self._thumb_refs.clear()
        self._group_warnings.clear()
        self._entry_buttons.clear()

        if not self._groups:
            self._show_empty_results("No exact duplicate files were found in the checked folders.")
            self._update_summary_state()
            return

        for g_idx, group in enumerate(self._groups):
            card = ctk.CTkFrame(
                self._results_scroll,
                fg_color=BG_CARD,
                corner_radius=12,
                border_width=1,
                border_color=BORDER,
            )
            card.pack(fill="x", padx=10, pady=8)

            # Group header
            g_head = ctk.CTkFrame(card, fg_color="transparent")
            g_head.pack(fill="x", padx=14, pady=(12, 6))

            ctk.CTkLabel(
                g_head,
                text=(
                    f"Group {g_idx + 1}  •  {len(group.entries)} copies  •  "
                    f"{format_size(group.size)} each  •  SHA-256: {group.file_hash[:10]}…"
                ),
                font=font(12, "bold"),
                text_color=TEXT_PRIMARY,
                anchor="w",
            ).pack(side="left")

            warn_lbl = ctk.CTkLabel(
                g_head,
                text="No copy of this file will remain" if group.all_marked_delete else "",
                font=font(12, "bold"),
                text_color=DANGER,
            )
            warn_lbl.pack(side="right")
            self._group_warnings[g_idx] = warn_lbl

            # Entries
            for e_idx, entry in enumerate(group.entries):
                self._render_entry_row(card, g_idx, e_idx, entry)

            ctk.CTkFrame(card, fg_color="transparent", height=6).pack()

        self._update_summary_state()

    def _render_entry_row(
        self,
        parent: ctk.CTkBaseClass,
        g_idx: int,
        e_idx: int,
        entry: FileEntry,
    ) -> None:
        row = ctk.CTkFrame(
            parent,
            fg_color=BG_MAIN,
            corner_radius=8,
            border_width=1,
            border_color=BORDER,
        )
        row.pack(fill="x", padx=12, pady=4)

        # Thumbnail or file-type badge
        thumb = self._make_preview_widget(row, entry.path)
        thumb.pack(side="left", padx=(10, 12), pady=8)

        info_col = ctk.CTkFrame(row, fg_color="transparent")
        info_col.pack(side="left", fill="x", expand=True, pady=8)

        ctk.CTkLabel(
            info_col,
            text=str(entry.path),
            font=font(12, "bold"),
            text_color=TEXT_PRIMARY,
            anchor="w",
            wraplength=560,
            justify="left",
        ).pack(fill="x")

        ctk.CTkLabel(
            info_col,
            text=f"Modified: {format_date(entry.modified_ts)}   •   Size: {format_size(entry.size)}",
            font=font(11),
            text_color=TEXT_SECONDARY,
            anchor="w",
        ).pack(fill="x", pady=(2, 0))

        btn = ctk.CTkButton(
            row,
            text="Keep" if entry.keep else "Delete",
            width=86,
            height=30,
            corner_radius=8,
            font=font(12, "bold"),
            command=lambda gi=g_idx, ei=e_idx: self._toggle_entry(gi, ei),
        )
        self._style_toggle_button(btn, entry.keep)
        btn.pack(side="right", padx=12)
        self._entry_buttons[(g_idx, e_idx)] = btn

    def _make_preview_widget(self, parent: ctk.CTkBaseClass, path: Path) -> ctk.CTkBaseClass:
        if path.suffix.lower() in IMAGE_EXTS:
            try:
                with Image.open(path) as img:
                    img = ImageOps.exif_transpose(img)
                    img.thumbnail((44, 44))
                    ctk_img = ctk.CTkImage(light_image=img.copy(), size=(44, 44))
                    self._thumb_refs.append(ctk_img)
                    return ctk.CTkLabel(parent, text="", image=ctk_img, width=44, height=44)
            except Exception:  # noqa: BLE001
                pass

        category = categorize_file(path)
        badge_text, badge_color = BADGE_MAP.get(category, ("FILE", TEXT_SECONDARY))
        return ctk.CTkLabel(
            parent,
            text=badge_text,
            width=44,
            height=44,
            corner_radius=8,
            fg_color=BG_CARD,
            text_color=badge_color,
            font=font(11, "bold"),
        )

    def _style_toggle_button(self, btn: ctk.CTkButton, keep: bool) -> None:
        if keep:
            btn.configure(
                text="Keep",
                fg_color=SUCCESS_SOFT,
                hover_color="#D4F4DD",
                border_width=1,
                border_color=SUCCESS,
                text_color="#1B7A34",
            )
        else:
            btn.configure(
                text="Delete",
                fg_color=DANGER_SOFT,
                hover_color="#FAD2D0",
                border_width=1,
                border_color=DANGER,
                text_color=DANGER,
            )

    def _toggle_entry(self, g_idx: int, e_idx: int) -> None:
        group = self._groups[g_idx]
        entry = group.entries[e_idx]
        entry.keep = not entry.keep

        btn = self._entry_buttons.get((g_idx, e_idx))
        if btn is not None:
            self._style_toggle_button(btn, entry.keep)

        warn_lbl = self._group_warnings.get(g_idx)
        if warn_lbl is not None:
            warn_lbl.configure(
                text="No copy of this file will remain" if group.all_marked_delete else ""
            )

        self._update_summary_state()

    def _update_summary_state(self) -> None:
        total_recoverable = sum(g.recoverable_bytes for g in self._groups)
        self._space_label.configure(text=f"{format_size(total_recoverable)} will be freed")

        group_count = len(self._groups)
        self._review_btn.configure(
            text=f"Open Review Window ({group_count} groups)",
            state="normal" if group_count > 0 else "disabled",
        )

        has_deletes = any(not e.keep for g in self._groups for e in g.entries)
        any_all_delete = any(g.all_marked_delete for g in self._groups)

        self._delete_btn.configure(state="normal" if (has_deletes and not any_all_delete) else "disabled")
        self._force_delete_btn.configure(state="normal" if any_all_delete else "disabled")

    def _delete_selected(self) -> None:
        targets = [e for g in self._groups for e in g.entries if not e.keep]
        if not targets:
            return
        self._execute_deletion(targets)

    def _open_force_delete(self) -> None:
        at_risk = [g for g in self._groups if g.all_marked_delete]
        targets = [e for g in self._groups for e in g.entries if not e.keep]
        if not targets:
            return
        ForceDeleteModal(
            self.winfo_toplevel(),
            file_count=len(targets),
            at_risk_groups=len(at_risk),
            permanent=self.settings_manager.settings.permanent_delete,
            on_confirm=lambda: self._execute_deletion(targets),
        )

    def _execute_deletion(self, targets: list[FileEntry]) -> None:
        permanent = self.settings_manager.settings.permanent_delete
        deleted, errors = delete_entries(targets, permanent=permanent)
        deleted_set = set(deleted)

        # Remove deleted entries and prune groups with < 2 remaining copies
        updated_groups: list[DuplicateGroup] = []
        for group in self._groups:
            group.entries = [e for e in group.entries if e.path not in deleted_set]
            if len(group.entries) >= 2:
                updated_groups.append(group)
        self._groups = updated_groups
        self._render_results()

        if errors:
            self._status_label.configure(
                text=f"Deleted {len(deleted)} file(s) with {len(errors)} error(s)."
            )
        else:
            mode_txt = "permanently deleted" if permanent else "moved to Recycle Bin / Trash"
            self._status_label.configure(text=f"{len(deleted)} file(s) {mode_txt}.")
