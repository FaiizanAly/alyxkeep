"""Dedicated large Grid View + Right Action Panel window for reviewing duplicates."""

from __future__ import annotations

import math
import os
import platform
import subprocess
from pathlib import Path
from typing import Callable

import customtkinter as ctk

from core.deduplicator import (
    DuplicateGroup,
    FileEntry,
    apply_auto_select,
    delete_entries,
)
from core.organizer import categorize_file
from core.settings import SettingsManager, format_date, format_size
from ui.modals import ForceDeleteModal
from ui.perf import AsyncThumbnailManager, attach_tooltip, bind_smooth_mousewheel
from utils import apply_window_icon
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

GROUPS_PER_PAGE = 15


def _truncate(text: str, max_len: int) -> str:
    """Truncate text cleanly with an ellipsis for compact macOS-style tiles."""
    if len(text) <= max_len:
        return text
    return f"{text[: max_len - 1]}…"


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
        apply_window_icon(self)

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
        self._active_rule = settings_manager.settings.auto_select_rule
        self._thumb_mgr = AsyncThumbnailManager(self, max_cache_size=400)
        self._group_warnings: dict[int, ctk.CTkLabel] = {}
        self._group_checks: dict[int, ctk.BooleanVar] = {}
        self._entry_widgets: dict[
            tuple[int, int], tuple[ctk.CTkFrame, ctk.CTkLabel, ctk.BooleanVar]
        ] = {}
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
            width=260,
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
            text="< Prev",
            width=74,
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
            width=92,
        )
        self._page_lbl.pack(side="left", padx=6)

        self._next_btn = ctk.CTkButton(
            self._page_controls,
            text="Next >",
            width=74,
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
        self._grid_scroll.pack(fill="both", expand=True, padx=12, pady=(0, 6))
        bind_smooth_mousewheel(self._grid_scroll)

        # Left Bottom Pagination Bar
        bottom_bar = ctk.CTkFrame(self._left_area, fg_color="transparent")
        bottom_bar.pack(fill="x", padx=20, pady=(2, 12))

        self._bottom_range_lbl = ctk.CTkLabel(
            bottom_bar,
            text="",
            font=font(11),
            text_color=TEXT_SECONDARY,
            anchor="w",
        )
        self._bottom_range_lbl.pack(side="left")

        bottom_controls = ctk.CTkFrame(bottom_bar, fg_color="transparent")
        bottom_controls.pack(side="right")

        self._prev_btn_bottom = ctk.CTkButton(
            bottom_controls,
            text="< Prev",
            width=74,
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
        self._prev_btn_bottom.pack(side="left")

        self._page_lbl_bottom = ctk.CTkLabel(
            bottom_controls,
            text="Page 1 of 1",
            font=font(12, "bold"),
            text_color=TEXT_SECONDARY,
            width=92,
        )
        self._page_lbl_bottom.pack(side="left", padx=6)

        self._next_btn_bottom = ctk.CTkButton(
            bottom_controls,
            text="Next >",
            width=74,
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
        self._next_btn_bottom.pack(side="left")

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
            wraplength=200,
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
            wraplength=228,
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
        self._thumb_mgr.reset_generation()
        for w in self._grid_scroll.winfo_children():
            w.destroy()
        self._group_warnings.clear()
        self._group_checks.clear()
        self._entry_widgets.clear()

        canvas = getattr(self._grid_scroll, "_parent_canvas", None)
        if canvas is not None:
            canvas.yview_moveto(0.0)

        total_groups = len(self.groups)
        total_pages = max(1, math.ceil(total_groups / GROUPS_PER_PAGE))
        self._page = max(0, min(self._page, total_pages - 1))

        page_text = f"Page {self._page + 1} of {total_pages}"
        prev_state = "normal" if self._page > 0 else "disabled"
        next_state = "normal" if self._page < total_pages - 1 else "disabled"

        self._page_lbl.configure(text=page_text)
        self._prev_btn.configure(state=prev_state)
        self._next_btn.configure(state=next_state)

        self._page_lbl_bottom.configure(text=page_text)
        self._prev_btn_bottom.configure(state=prev_state)
        self._next_btn_bottom.configure(state=next_state)

        if total_groups == 0:
            self._bottom_range_lbl.configure(text="")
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
        self._bottom_range_lbl.configure(
            text=f"Showing groups {start + 1}–{end} of {total_groups}"
        )

        for g_idx in range(start, end):
            group = self.groups[g_idx]
            cols = 5 if len(group.entries) <= 5 else 6
            card = ctk.CTkFrame(
                self._grid_scroll,
                fg_color=BG_MAIN,
                corner_radius=10,
                border_width=1,
                border_color=BORDER,
            )
            card.pack(fill="x", padx=4, pady=4)
            for col_i in range(cols):
                card.grid_columnconfigure(col_i, weight=1, uniform=f"g{g_idx}")

            # Compact Group Header (row=0) with Group-Level Select Duplicates Checkbox
            header_left = ctk.CTkFrame(card, fg_color="transparent")
            header_left.grid(
                row=0,
                column=0,
                columnspan=max(1, cols - 1),
                padx=(10, 4),
                pady=(6, 2),
                sticky="w",
            )

            ctk.CTkLabel(
                header_left,
                text=(
                    f"Group {g_idx + 1}  •  {len(group.entries)} copies  •  "
                    f"{format_size(group.size)} each"
                ),
                font=font(12, "bold"),
                text_color=TEXT_PRIMARY,
                anchor="w",
            ).pack(side="left")

            has_any_delete = any(not e.keep for e in group.entries)
            grp_var = ctk.BooleanVar(value=has_any_delete)
            self._group_checks[g_idx] = grp_var
            ctk.CTkCheckBox(
                header_left,
                text="Select Duplicates",
                variable=grp_var,
                height=20,
                checkbox_width=16,
                checkbox_height=16,
                corner_radius=4,
                fg_color=ACCENT,
                hover_color=ACCENT_HOVER,
                border_color=BORDER,
                text_color=TEXT_SECONDARY,
                font=font(11, "bold"),
                command=lambda gi=g_idx: self._toggle_group(gi),
            ).pack(side="left", padx=(12, 0))

            warn_lbl = ctk.CTkLabel(
                card,
                text="No copy will remain" if group.all_marked_delete else "",
                font=font(11, "bold"),
                text_color=DANGER,
                anchor="e",
            )
            warn_lbl.grid(row=0, column=cols - 1, padx=(4, 10), pady=(6, 2), sticky="e")
            self._group_warnings[g_idx] = warn_lbl

            for e_idx, entry in enumerate(group.entries):
                row_i = 1 + (e_idx // cols)
                col_i = e_idx % cols
                self._render_grid_card(card, row_i, col_i, g_idx, e_idx, entry)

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
        is_delete = not entry.keep
        item_card = ctk.CTkFrame(
            parent,
            width=150,
            height=155,
            fg_color=BG_CARD,
            corner_radius=9,
            border_width=1,
            border_color=DANGER if is_delete else SUCCESS,
        )
        item_card.grid_propagate(False)
        item_card.grid(row=row_i, column=col_i, padx=4, pady=(2, 6))
        item_card.grid_columnconfigure(0, weight=1)
        item_card.grid_columnconfigure(1, weight=1)

        # Top row: selection checkbox (checked = Delete) + status badge
        del_var = ctk.BooleanVar(value=is_delete)
        chk = ctk.CTkCheckBox(
            item_card,
            text="",
            variable=del_var,
            width=18,
            height=18,
            checkbox_width=16,
            checkbox_height=16,
            corner_radius=4,
            fg_color=DANGER,
            hover_color=DANGER_HOVER,
            border_color=BORDER,
            checkmark_color="#FFFFFF",
            command=lambda gi=g_idx, ei=e_idx: self._toggle_entry(gi, ei),
        )
        chk.grid(row=0, column=0, padx=(6, 2), pady=(5, 2), sticky="w")

        badge_lbl = ctk.CTkLabel(
            item_card,
            text="Delete" if is_delete else "Keep",
            font=font(9, "bold"),
            text_color=DANGER if is_delete else "#1B7A34",
            fg_color=DANGER_SOFT if is_delete else SUCCESS_SOFT,
            corner_radius=5,
            height=18,
            padx=6,
            cursor="hand2",
        )
        badge_lbl.grid(row=0, column=1, padx=(2, 6), pady=(5, 2), sticky="e")
        badge_lbl.bind("<Button-1>", lambda _e, gi=g_idx, ei=e_idx: self._on_badge_click(gi, ei))

        # Center Thumbnail (64x64)
        preview = self._make_large_preview(item_card, entry.path)
        preview.grid(row=1, column=0, columnspan=2, pady=(1, 3))

        # Compact Metadata
        name_lbl = ctk.CTkLabel(
            item_card,
            text=_truncate(entry.path.name, 19),
            font=font(11, "bold"),
            text_color=TEXT_PRIMARY,
            anchor="center",
        )
        name_lbl.grid(row=2, column=0, columnspan=2, padx=6, sticky="ew")
        attach_tooltip(name_lbl, str(entry.path))

        parent_hint = entry.path.parent.name or str(entry.path.parent)
        folder_lbl = ctk.CTkLabel(
            item_card,
            text=_truncate(parent_hint, 20),
            font=font(10),
            text_color=TEXT_SECONDARY,
            anchor="center",
        )
        folder_lbl.grid(row=3, column=0, columnspan=2, padx=6, sticky="ew")
        attach_tooltip(folder_lbl, str(entry.path))

        ctk.CTkLabel(
            item_card,
            text=f"{format_size(entry.size)} • {format_date(entry.modified_ts)}",
            font=font(9),
            text_color=TEXT_SECONDARY,
            anchor="center",
        ).grid(row=4, column=0, columnspan=2, padx=4, pady=(0, 4), sticky="ew")

        self._entry_widgets[(g_idx, e_idx)] = (item_card, badge_lbl, del_var)

    def _make_large_preview(self, parent: ctk.CTkBaseClass, path: Path) -> ctk.CTkBaseClass:
        category = categorize_file(path)
        badge_text, badge_color = BADGE_MAP.get(category, ("FILE", TEXT_SECONDARY))
        lbl = ctk.CTkLabel(
            parent,
            text=badge_text,
            width=64,
            height=64,
            corner_radius=8,
            fg_color=BG_MAIN,
            text_color=badge_color,
            font=font(13, "bold"),
            cursor="hand2",
        )
        lbl.bind("<Button-1>", lambda _e, p=path: _open_file_in_os(p))
        if path.suffix.lower() in IMAGE_EXTS:
            self._thumb_mgr.request_thumbnail(lbl, path, 64)
        return lbl

    def _sync_entry_visuals(self, g_idx: int, e_idx: int, is_delete: bool) -> None:
        widgets = self._entry_widgets.get((g_idx, e_idx))
        if widgets is None:
            return
        item_card, badge_lbl, del_var = widgets
        if bool(del_var.get()) != is_delete:
            del_var.set(is_delete)
        item_card.configure(border_color=DANGER if is_delete else SUCCESS)
        badge_lbl.configure(
            text="Delete" if is_delete else "Keep",
            text_color=DANGER if is_delete else "#1B7A34",
            fg_color=DANGER_SOFT if is_delete else SUCCESS_SOFT,
        )

    def _toggle_group(self, g_idx: int) -> None:
        group = self.groups[g_idx]
        grp_var = self._group_checks.get(g_idx)
        select_dupes = bool(grp_var.get()) if grp_var is not None else True

        if select_dupes:
            apply_auto_select(
                [group],
                rule=self._active_rule,
                preferred_folder=self.settings_manager.settings.preferred_folder,
            )
        else:
            for entry in group.entries:
                entry.keep = True

        for e_idx, entry in enumerate(group.entries):
            self._sync_entry_visuals(g_idx, e_idx, not entry.keep)

        warn_lbl = self._group_warnings.get(g_idx)
        if warn_lbl is not None:
            warn_lbl.configure(
                text="No copy will remain" if group.all_marked_delete else ""
            )

        self._update_summary()

    def _on_badge_click(self, g_idx: int, e_idx: int) -> None:
        widgets = self._entry_widgets.get((g_idx, e_idx))
        if widgets is not None:
            _card, _badge, del_var = widgets
            del_var.set(not del_var.get())
        self._toggle_entry(g_idx, e_idx)

    def _toggle_entry(self, g_idx: int, e_idx: int) -> None:
        group = self.groups[g_idx]
        entry = group.entries[e_idx]
        widgets = self._entry_widgets.get((g_idx, e_idx))
        if widgets is not None:
            _item_card, _badge_lbl, del_var = widgets
            is_delete = bool(del_var.get())
            entry.keep = not is_delete
            self._sync_entry_visuals(g_idx, e_idx, is_delete)
        else:
            entry.keep = not entry.keep

        grp_var = self._group_checks.get(g_idx)
        if grp_var is not None:
            grp_var.set(any(not e.keep for e in group.entries))

        warn_lbl = self._group_warnings.get(g_idx)
        if warn_lbl is not None:
            warn_lbl.configure(
                text="No copy will remain" if group.all_marked_delete else ""
            )

        self._update_summary()

    def _reapply_rule(self, rule: str) -> None:
        self._active_rule = rule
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
        self._thumb_mgr.shutdown()
        if self.on_groups_updated:
            self.on_groups_updated(self.groups, self._status_message)
        self.destroy()
