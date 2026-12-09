"""Dedicated large Grid View + Right Action Panel window for reviewing duplicates."""

from __future__ import annotations

import math
import os
import platform
import subprocess
from pathlib import Path
from typing import Callable

import customtkinter as ctk
from PIL import Image, ImageOps

from core.deduplicator import (
    DuplicateGroup,
    FileEntry,
    apply_auto_select,
    delete_entries,
)
from core.organizer import categorize_file
from core.settings import SettingsManager, format_date, format_size
from ui.modals import ForceDeleteModal
from ui.theme import (
    ACCENT,
    ACCENT_HOVER,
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

GROUPS_PER_PAGE = 12


def _open_file_in_os(path: Path) -> None:
    """Open a file with the OS default viewer."""
    try:
        system = platform.system()
        if system == "Windows":
            os.startfile(str(path))  # type: ignore[attr-defined]
        elif system == "Darwin":
            subprocess.Popen(["open", str(path)])
        else:
            subprocess.Popen(["xdg-open", str(path)])
    except OSError:
        pass


class DuplicateReviewWindow(ctk.CTkToplevel):
    """Large two-column modal window for visual duplicate inspection and cleanup."""

    def __init__(
        self,
        parent: ctk.CTkBaseClass,
        groups: list[DuplicateGroup],
        settings_manager: SettingsManager,
        on_groups_updated: Callable[[list[DuplicateGroup], str], None] | None = None,
    ) -> None:
        super().__init__(parent, fg_color=BG_MAIN)
        self.title("alyxkeep — Duplicate Review")
        self.resizable(True, True)
        self.minsize(960, 620)
        self.transient(parent)
        self.grab_set()

        width, height = 1200, 760
        parent.update_idletasks()
        px = parent.winfo_rootx()
        py = parent.winfo_rooty()
        pw = parent.winfo_width()
        ph = parent.winfo_height()
        x = px + max(0, (pw - width) // 2)
        y = py + max(0, (ph - height) // 2)
        self.geometry(f"{width}x{height}+{x}+{y}")

        self.groups = groups
        self.settings_manager = settings_manager
        self.on_groups_updated = on_groups_updated

        self._page = 0
        self._thumb_refs: list[ctk.CTkImage] = []
        self._group_warnings: dict[int, ctk.CTkLabel] = {}
        self._entry_buttons: dict[tuple[int, int], ctk.CTkButton] = {}
        self._status_message = ""

        self.protocol("WM_DELETE_WINDOW", self._close)
        self._build_layout()
        self._render_grid()
        self.focus_force()

    def _build_layout(self) -> None:
        # Two-column split: Left 75% Grid Area | 1px divider | Right 25% Action Panel
        self._left_area = ctk.CTkFrame(self, fg_color=BG_MAIN, corner_radius=0)
        self._left_area.pack(side="left", fill="both", expand=True)

        divider = ctk.CTkFrame(self, width=1, corner_radius=0, fg_color=BORDER)
        divider.pack(side="left", fill="y")

        self._right_panel = ctk.CTkFrame(
            self,
            width=300,
            corner_radius=0,
            fg_color=BG_CARD,
        )
        self._right_panel.pack(side="right", fill="y")
        self._right_panel.pack_propagate(False)

        # Left Top Header + Pagination Bar
        top_bar = ctk.CTkFrame(self._left_area, fg_color="transparent")
        top_bar.pack(fill="x", padx=20, pady=(16, 8))

        ctk.CTkLabel(
            top_bar,
            text="Duplicate Review",
            font=font(20, "bold"),
            text_color=TEXT_PRIMARY,
            anchor="w",
        ).pack(side="left")

        self._page_controls = ctk.CTkFrame(top_bar, fg_color="transparent")
        self._page_controls.pack(side="right")

        self._prev_btn = ctk.CTkButton(
            self._page_controls,
            text="← Previous",
            width=90,
            height=28,
            corner_radius=8,
            fg_color=BG_CARD,
            hover_color=BG_HOVER,
            border_width=1,
            border_color=BORDER,
            text_color=TEXT_PRIMARY,
            font=font(12),
            command=self._prev_page,
        )
        self._prev_btn.pack(side="left")

        self._page_lbl = ctk.CTkLabel(
            self._page_controls,
            text="Page 1 of 1",
            font=font(12, "bold"),
            text_color=TEXT_SECONDARY,
            width=100,
        )
        self._page_lbl.pack(side="left", padx=6)

        self._next_btn = ctk.CTkButton(
            self._page_controls,
            text="Next →",
            width=80,
            height=28,
            corner_radius=8,
            fg_color=BG_CARD,
            hover_color=BG_HOVER,
            border_width=1,
            border_color=BORDER,
            text_color=TEXT_PRIMARY,
            font=font(12),
            command=self._next_page,
        )
        self._next_btn.pack(side="left")

        # Left Scrollable Grid Area
        self._grid_scroll = ctk.CTkScrollableFrame(
            self._left_area,
            fg_color=BG_MAIN,
            corner_radius=0,
        )
        self._grid_scroll.pack(fill="both", expand=True, padx=14, pady=(0, 14))

        # Right Side Panel: Summary, Auto-Select, Safety Warning, Actions
        self._build_right_panel()

    def _build_right_panel(self) -> None:
        pad = {"padx": 16, "fill": "x"}

        ctk.CTkLabel(
            self._right_panel,
            text="Review & Actions",
            font=font(16, "bold"),
            text_color=TEXT_PRIMARY,
            anchor="w",
        ).pack(padx=16, pady=(20, 10), fill="x")

        # Summary Card
        summary_card = ctk.CTkFrame(
            self._right_panel,
            fg_color=BG_MAIN,
            corner_radius=12,
            border_width=1,
            border_color=BORDER,
        )
        summary_card.pack(**pad, pady=(0, 12))

        self._groups_lbl = ctk.CTkLabel(
            summary_card,
            text="0 duplicate groups",
            font=font(12, "bold"),
            text_color=TEXT_PRIMARY,
            anchor="w",
        )
        self._groups_lbl.pack(fill="x", padx=14, pady=(12, 2))

        self._delete_count_lbl = ctk.CTkLabel(
            summary_card,
            text="0 files marked for deletion",
            font=font(12),
            text_color=TEXT_SECONDARY,
            anchor="w",
        )
        self._delete_count_lbl.pack(fill="x", padx=14, pady=2)

        self._space_lbl = ctk.CTkLabel(
            summary_card,
            text="0 B will be freed",
            font=font(14, "bold"),
            text_color=ACCENT,
            anchor="w",
        )
        self._space_lbl.pack(fill="x", padx=14, pady=(4, 12))

        # Quick Auto-Select Controls
        auto_card = ctk.CTkFrame(
            self._right_panel,
            fg_color=BG_MAIN,
            corner_radius=12,
            border_width=1,
            border_color=BORDER,
        )
        auto_card.pack(**pad, pady=(0, 12))

        ctk.CTkLabel(
            auto_card,
            text="Quick Auto-Select",
            font=font(12, "bold"),
            text_color=TEXT_PRIMARY,
            anchor="w",
        ).pack(fill="x", padx=14, pady=(12, 8))

        for label, rule in (
            ("Keep Oldest", "oldest"),
            ("Keep Newest", "newest"),
            ("Keep Shortest Path", "shortest_path"),
        ):
            ctk.CTkButton(
                auto_card,
                text=label,
                height=30,
                corner_radius=8,
                fg_color=BG_CARD,
                hover_color=BG_HOVER,
                border_width=1,
                border_color=BORDER,
                text_color=TEXT_PRIMARY,
                font=font(12),
                command=lambda r=rule: self._reapply_rule(r),
            ).pack(fill="x", padx=14, pady=(0, 6))

        ctk.CTkFrame(auto_card, fg_color="transparent", height=4).pack()

        # Safety Warning Box (shown when any group has all copies marked Delete)
        self._warning_box = ctk.CTkFrame(
            self._right_panel,
            fg_color=DANGER_SOFT,
            corner_radius=10,
            border_width=1,
            border_color=DANGER,
        )
        self._warning_lbl = ctk.CTkLabel(
            self._warning_box,
            text="",
            font=font(12, "bold"),
            text_color=DANGER,
            anchor="w",
            justify="left",
            wraplength=240,
        )
        self._warning_lbl.pack(fill="x", padx=12, pady=10)

        # Spacer
        ctk.CTkFrame(self._right_panel, fg_color="transparent").pack(fill="both", expand=True)

        self._action_status_lbl = ctk.CTkLabel(
            self._right_panel,
            text="",
            font=font(11),
            text_color=TEXT_SECONDARY,
            anchor="w",
            justify="left",
            wraplength=268,
        )
        self._action_status_lbl.pack(fill="x", padx=16, pady=(0, 8))

        # Primary Action Buttons at Bottom
        self._delete_btn = ctk.CTkButton(
            self._right_panel,
            text="Delete Selected",
            height=38,
            corner_radius=10,
            fg_color=DANGER,
            hover_color=DANGER_HOVER,
            text_color="#FFFFFF",
            font=font(13, "bold"),
            command=self._delete_selected,
        )
        self._delete_btn.pack(**pad, pady=(0, 8))

        self._force_delete_btn = ctk.CTkButton(
            self._right_panel,
            text="Force Delete",
            height=34,
            corner_radius=10,
            fg_color=DANGER_SOFT,
            hover_color="#FAD2D0",
            border_width=1,
            border_color=DANGER,
            text_color=DANGER,
            font=font(12, "bold"),
            command=self._open_force_delete,
        )
        self._force_delete_btn.pack(**pad, pady=(0, 8))

        ctk.CTkButton(
            self._right_panel,
            text="Close",
            height=34,
            corner_radius=10,
            fg_color=BG_MAIN,
            hover_color=BG_HOVER,
            border_width=1,
            border_color=BORDER,
            text_color=TEXT_PRIMARY,
            font=font(12, "bold"),
            command=self._close,
        ).pack(**pad, pady=(0, 18))

    def _render_grid(self) -> None:
        for w in self._grid_scroll.winfo_children():
            w.destroy()
        self._thumb_refs.clear()
        self._group_warnings.clear()
        self._entry_buttons.clear()

        total_groups = len(self.groups)
        total_pages = max(1, math.ceil(total_groups / GROUPS_PER_PAGE))
        self._page = max(0, min(self._page, total_pages - 1))

        self._page_lbl.configure(text=f"Page {self._page + 1} of {total_pages}")
        self._prev_btn.configure(state="normal" if self._page > 0 else "disabled")
        self._next_btn.configure(state="normal" if self._page < total_pages - 1 else "disabled")

        if total_groups == 0:
            ctk.CTkLabel(
                self._grid_scroll,
                text="All duplicate groups have been resolved.",
                font=font(14),
                text_color=TEXT_SECONDARY,
            ).pack(pady=60)
            self._update_summary()
            return

        start = self._page * GROUPS_PER_PAGE
        end = min(total_groups, start + GROUPS_PER_PAGE)

        for g_idx in range(start, end):
            group = self.groups[g_idx]
            card = ctk.CTkFrame(
                self._grid_scroll,
                fg_color=BG_CARD,
                corner_radius=12,
                border_width=1,
                border_color=BORDER,
            )
            card.pack(fill="x", padx=6, pady=8)

            # Group Header
            g_head = ctk.CTkFrame(card, fg_color="transparent")
            g_head.pack(fill="x", padx=14, pady=(12, 8))

            ctk.CTkLabel(
                g_head,
                text=(
                    f"Group {g_idx + 1}  •  {len(group.entries)} copies  •  "
                    f"{format_size(group.size)} each"
                ),
                font=font(13, "bold"),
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

            # Responsive 2-column (for 2 items) or 3-column (for 3+ items) Grid
            cols = 2 if len(group.entries) == 2 else 3
            grid_frame = ctk.CTkFrame(card, fg_color="transparent")
            grid_frame.pack(fill="x", padx=10, pady=(0, 10))
            for col_i in range(cols):
                grid_frame.grid_columnconfigure(col_i, weight=1, uniform=f"g{g_idx}")

            for e_idx, entry in enumerate(group.entries):
                row_i = e_idx // cols
                col_i = e_idx % cols
                self._render_grid_card(grid_frame, row_i, col_i, g_idx, e_idx, entry)

        self._update_summary()

    def _render_grid_card(
        self,
        parent: ctk.CTkBaseClass,
        row_i: int,
        col_i: int,
        g_idx: int,
        e_idx: int,
        entry: FileEntry,
    ) -> None:
        item_card = ctk.CTkFrame(
            parent,
            fg_color=BG_MAIN,
            corner_radius=10,
            border_width=1,
            border_color=BORDER,
        )
        item_card.grid(row=row_i, column=col_i, padx=6, pady=6, sticky="nsew")

        preview = self._make_large_preview(item_card, entry.path)
        preview.pack(pady=(12, 8))

        ctk.CTkLabel(
            item_card,
            text=entry.path.name,
            font=font(12, "bold"),
            text_color=TEXT_PRIMARY,
            wraplength=220,
            justify="center",
        ).pack(padx=10)

        ctk.CTkLabel(
            item_card,
            text=str(entry.path.parent),
            font=font(10),
            text_color=TEXT_SECONDARY,
            wraplength=220,
            justify="center",
        ).pack(padx=10, pady=(2, 4))

        ctk.CTkLabel(
            item_card,
            text=f"{format_size(entry.size)}  •  {format_date(entry.modified_ts)}",
            font=font(11),
            text_color=TEXT_SECONDARY,
        ).pack(padx=10, pady=(0, 10))

        btn = ctk.CTkButton(
            item_card,
            text="Keep" if entry.keep else "Delete",
            height=32,
            corner_radius=8,
            font=font(12, "bold"),
            command=lambda gi=g_idx, ei=e_idx: self._toggle_entry(gi, ei),
        )
        self._style_toggle_btn(btn, entry.keep)
        btn.pack(fill="x", padx=12, pady=(0, 12))
        self._entry_buttons[(g_idx, e_idx)] = btn

    def _make_large_preview(self, parent: ctk.CTkBaseClass, path: Path) -> ctk.CTkBaseClass:
        if path.suffix.lower() in IMAGE_EXTS:
            try:
                with Image.open(path) as img:
                    img = ImageOps.exif_transpose(img)
                    img.thumbnail((140, 140))
                    ctk_img = ctk.CTkImage(light_image=img.copy(), size=(140, 140))
                    self._thumb_refs.append(ctk_img)
                    lbl = ctk.CTkLabel(
                        parent,
                        text="",
                        image=ctk_img,
                        width=140,
                        height=140,
                        cursor="hand2",
                    )
                    lbl.bind("<Button-1>", lambda _e, p=path: _open_file_in_os(p))
                    return lbl
            except Exception:  # noqa: BLE001
                pass

        category = categorize_file(path)
        badge_text, badge_color = BADGE_MAP.get(category, ("FILE", TEXT_SECONDARY))
        lbl = ctk.CTkLabel(
            parent,
            text=badge_text,
            width=140,
            height=140,
            corner_radius=10,
            fg_color=BG_CARD,
            text_color=badge_color,
            font=font(20, "bold"),
            cursor="hand2",
        )
        lbl.bind("<Button-1>", lambda _e, p=path: _open_file_in_os(p))
        return lbl

    def _style_toggle_btn(self, btn: ctk.CTkButton, keep: bool) -> None:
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
        group = self.groups[g_idx]
        entry = group.entries[e_idx]
        entry.keep = not entry.keep

        btn = self._entry_buttons.get((g_idx, e_idx))
        if btn is not None:
            self._style_toggle_btn(btn, entry.keep)

        warn_lbl = self._group_warnings.get(g_idx)
        if warn_lbl is not None:
            warn_lbl.configure(
                text="No copy of this file will remain" if group.all_marked_delete else ""
            )

        self._update_summary()

    def _reapply_rule(self, rule: str) -> None:
        apply_auto_select(
            self.groups,
            rule=rule,
            preferred_folder=self.settings_manager.settings.preferred_folder,
        )
        self._render_grid()

    def _update_summary(self) -> None:
        total_groups = len(self.groups)
        delete_count = sum(1 for g in self.groups for e in g.entries if not e.keep)
        recoverable = sum(g.recoverable_bytes for g in self.groups)
        at_risk = sum(1 for g in self.groups if g.all_marked_delete)

        self._groups_lbl.configure(text=f"{total_groups} duplicate group(s)")
        self._delete_count_lbl.configure(text=f"{delete_count} file(s) marked for deletion")
        self._space_lbl.configure(text=f"{format_size(recoverable)} will be freed")

        if at_risk > 0:
            self._warning_lbl.configure(text=f"No copy will remain for {at_risk} group(s)")
            self._warning_box.pack(
                padx=16,
                pady=(0, 12),
                fill="x",
                before=self._action_status_lbl,
            )
        else:
            self._warning_box.pack_forget()

        self._delete_btn.configure(
            state="normal" if (delete_count > 0 and at_risk == 0) else "disabled"
        )
        self._force_delete_btn.configure(state="normal" if at_risk > 0 else "disabled")

    def _prev_page(self) -> None:
        if self._page > 0:
            self._page -= 1
            self._render_grid()

    def _next_page(self) -> None:
        total_pages = max(1, math.ceil(len(self.groups) / GROUPS_PER_PAGE))
        if self._page < total_pages - 1:
            self._page += 1
            self._render_grid()

    def _delete_selected(self) -> None:
        targets = [e for g in self.groups for e in g.entries if not e.keep]
        if targets:
            self._execute_deletion(targets)

    def _open_force_delete(self) -> None:
        at_risk = [g for g in self.groups if g.all_marked_delete]
        targets = [e for g in self.groups for e in g.entries if not e.keep]
        if not targets:
            return
        ForceDeleteModal(
            self,
            file_count=len(targets),
            at_risk_groups=len(at_risk),
            permanent=self.settings_manager.settings.permanent_delete,
            on_confirm=lambda: self._execute_deletion(targets),
        )

    def _execute_deletion(self, targets: list[FileEntry]) -> None:
        permanent = self.settings_manager.settings.permanent_delete
        deleted, errors = delete_entries(targets, permanent=permanent)
        deleted_set = set(deleted)

        updated: list[DuplicateGroup] = []
        for group in self.groups:
            group.entries = [e for e in group.entries if e.path not in deleted_set]
            if len(group.entries) >= 2:
                updated.append(group)

        self.groups = updated
        if errors:
            self._status_message = f"Deleted {len(deleted)} file(s) with {len(errors)} error(s)."
        else:
            mode_txt = "permanently deleted" if permanent else "moved to Recycle Bin / Trash"
            self._status_message = f"{len(deleted)} file(s) {mode_txt}."

        self._action_status_lbl.configure(text=self._status_message)
        self._render_grid()
        if self.on_groups_updated:
            self.on_groups_updated(self.groups, self._status_message)

    def _close(self) -> None:
        if self.on_groups_updated:
            self.on_groups_updated(self.groups, self._status_message)
        self.destroy()
