"""Media & File Organizer view with mandatory preview, collision safety, and undo."""

from __future__ import annotations

import queue
import threading
from pathlib import Path
from tkinter import filedialog

import customtkinter as ctk

from core.organizer import (
    OrganizePlanItem,
    build_organize_preview,
    execute_organize,
    has_undo_log,
    undo_last_organize,
)
from core.settings import SettingsManager
from ui.folder_tree import FolderTreeSelector
from ui.modals import GuideModal
from ui.perf import bind_smooth_mousewheel
from ui.theme import (
    ACCENT,
    ACCENT_HOVER,
    BG_CARD,
    BG_HOVER,
    BG_MAIN,
    BORDER,
    SUCCESS,
    SUCCESS_HOVER,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    font,
)

MAX_PREVIEW_ROWS = 100


class OrganizerView(ctk.CTkFrame):
    """Tool 2: Categorizes scattered files into Photos, Videos, Documents, Audio, Archives, Others."""

    def __init__(
        self,
        master: ctk.CTkBaseClass,
        settings_manager: SettingsManager,
    ) -> None:
        super().__init__(master, fg_color=BG_MAIN)
        self.settings_manager = settings_manager
        self._plan: list[OrganizePlanItem] = []
        self._cancel_event: threading.Event | None = None
        self._org_queue: queue.Queue[tuple] = queue.Queue()
        self._build_ui()

    def _build_ui(self) -> None:
        # Header
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.pack(fill="x", padx=24, pady=(20, 10))

        title_col = ctk.CTkFrame(header, fg_color="transparent")
        title_col.pack(side="left", fill="x", expand=True)

        ctk.CTkLabel(
            title_col,
            text="Organizer",
            font=font(24, "bold"),
            text_color=TEXT_PRIMARY,
            anchor="w",
        ).pack(fill="x")

        ctk.CTkLabel(
            title_col,
            text="Consolidate scattered files into Photos, Videos, Documents, Audio, Archives, and Others.",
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
            command=lambda: GuideModal(self.winfo_toplevel(), topic="organizer"),
        ).pack(side="right", anchor="n")

        # Isolated Folder Tree Selector for Organizer
        self.folder_tree = FolderTreeSelector(
            self,
            on_change=self._on_folders_changed,
            height=150,
        )
        self.folder_tree.pack(fill="x", padx=24, pady=(0, 12))
        self.folder_tree.load_state(
            self.settings_manager.settings.organizer_roots,
            self.settings_manager.settings.organizer_checked,
        )

        # Destination & Mode Card
        opts = ctk.CTkFrame(
            self,
            fg_color=BG_CARD,
            corner_radius=12,
            border_width=1,
            border_color=BORDER,
        )
        opts.pack(fill="x", padx=24, pady=(0, 12))

        dest_row = ctk.CTkFrame(opts, fg_color="transparent")
        dest_row.pack(fill="x", padx=14, pady=(12, 8))

        ctk.CTkLabel(
            dest_row,
            text="Destination:",
            font=font(12, "bold"),
            text_color=TEXT_PRIMARY,
            width=90,
            anchor="w",
        ).pack(side="left")

        self._dest_entry = ctk.CTkEntry(
            dest_row,
            placeholder_text="Choose destination folder...",
            fg_color=BG_MAIN,
            border_color=BORDER,
            text_color=TEXT_PRIMARY,
            font=font(12),
            height=32,
        )
        self._dest_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        if self.settings_manager.settings.organizer_destination:
            self._dest_entry.insert(0, self.settings_manager.settings.organizer_destination)
        self._dest_entry.bind("<KeyRelease>", lambda _e: self._invalidate_preview())

        ctk.CTkButton(
            dest_row,
            text="Browse",
            width=82,
            height=32,
            corner_radius=8,
            fg_color=BG_MAIN,
            hover_color=BG_HOVER,
            border_width=1,
            border_color=BORDER,
            text_color=TEXT_PRIMARY,
            font=font(12),
            command=self._browse_destination,
        ).pack(side="right")

        action_row = ctk.CTkFrame(opts, fg_color="transparent")
        action_row.pack(fill="x", padx=14, pady=(0, 8))

        ctk.CTkLabel(
            action_row,
            text="Mode:",
            font=font(12, "bold"),
            text_color=TEXT_PRIMARY,
            width=90,
            anchor="w",
        ).pack(side="left")

        initial_mode = "Move" if self.settings_manager.settings.organizer_mode == "move" else "Copy"
        self._mode_seg = ctk.CTkSegmentedButton(
            action_row,
            values=["Copy", "Move"],
            width=150,
            height=30,
            corner_radius=8,
            fg_color=BG_MAIN,
            selected_color=ACCENT,
            selected_hover_color=ACCENT_HOVER,
            unselected_color=BG_MAIN,
            unselected_hover_color=BG_HOVER,
            text_color=TEXT_PRIMARY,
            font=font(12, "bold"),
            command=self._on_mode_changed,
        )
        self._mode_seg.set(initial_mode)
        self._mode_seg.pack(side="left")

        self._undo_btn = ctk.CTkButton(
            action_row,
            text="Undo Last Organize",
            width=150,
            height=32,
            corner_radius=8,
            fg_color=BG_MAIN,
            hover_color=BG_HOVER,
            border_width=1,
            border_color=BORDER,
            text_color=TEXT_PRIMARY,
            font=font(12, "bold"),
            state="normal" if has_undo_log() else "disabled",
            command=self._undo_last,
        )
        self._undo_btn.pack(side="right", padx=(8, 0))

        self._start_btn = ctk.CTkButton(
            action_row,
            text="Start Organize",
            width=130,
            height=32,
            corner_radius=8,
            fg_color=SUCCESS,
            hover_color=SUCCESS_HOVER,
            text_color="#FFFFFF",
            font=font(12, "bold"),
            state="disabled",
            command=self._start_organize,
        )
        self._start_btn.pack(side="right", padx=(8, 0))

        self._preview_btn = ctk.CTkButton(
            action_row,
            text="Preview",
            width=100,
            height=32,
            corner_radius=8,
            fg_color=ACCENT,
            hover_color=ACCENT_HOVER,
            text_color="#FFFFFF",
            font=font(12, "bold"),
            command=self._generate_preview,
        )
        self._preview_btn.pack(side="right")

        prog_row = ctk.CTkFrame(opts, fg_color="transparent")
        prog_row.pack(fill="x", padx=14, pady=(2, 12))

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
            text="Click 'Preview' to inspect files before organizing.",
            font=font(11),
            text_color=TEXT_SECONDARY,
            width=300,
            anchor="e",
        )
        self._status_label.pack(side="right")

        # Preview Table Container
        table_card = ctk.CTkFrame(
            self,
            fg_color=BG_MAIN,
            corner_radius=12,
            border_width=1,
            border_color=BORDER,
        )
        table_card.pack(fill="both", expand=True, padx=24, pady=(0, 20))

        col_head = ctk.CTkFrame(table_card, fg_color=BG_CARD, corner_radius=8, height=32)
        col_head.pack(fill="x", padx=8, pady=(8, 4))
        col_head.grid_columnconfigure(0, weight=4)
        col_head.grid_columnconfigure(1, weight=1)
        col_head.grid_columnconfigure(2, weight=5)

        for col_idx, heading in enumerate(("Source File", "Category", "Target Path")):
            ctk.CTkLabel(
                col_head,
                text=heading,
                font=font(12, "bold"),
                text_color=TEXT_PRIMARY,
                anchor="w",
            ).grid(row=0, column=col_idx, padx=10, pady=6, sticky="ew")

        self._table_scroll = ctk.CTkScrollableFrame(table_card, fg_color=BG_MAIN)
        self._table_scroll.pack(fill="both", expand=True, padx=6, pady=(0, 8))
        bind_smooth_mousewheel(self._table_scroll)
        self._show_empty_table("Select folders and a destination, then click 'Preview'.")

    def _on_folders_changed(self, roots: list[str], checked: list[str]) -> None:
        self.settings_manager.settings.organizer_roots = roots
        self.settings_manager.settings.organizer_checked = checked
        self.settings_manager.save()
        self._invalidate_preview()

    def _on_mode_changed(self, value: str) -> None:
        self.settings_manager.settings.organizer_mode = value.lower()
        self.settings_manager.save()
        self._invalidate_preview()

    def _browse_destination(self) -> None:
        folder = filedialog.askdirectory(title="Select Destination Folder")
        if folder:
            dest = str(Path(folder))
            self._dest_entry.delete(0, "end")
            self._dest_entry.insert(0, dest)
            self.settings_manager.settings.organizer_destination = dest
            self.settings_manager.save()
            self._invalidate_preview()

    def _invalidate_preview(self) -> None:
        self._plan = []
        self._start_btn.configure(state="disabled")

    def _show_empty_table(self, message: str) -> None:
        for w in self._table_scroll.winfo_children():
            w.destroy()
        ctk.CTkLabel(
            self._table_scroll,
            text=message,
            font=font(13),
            text_color=TEXT_SECONDARY,
        ).pack(pady=44)

    def _generate_preview(self) -> None:
        checked = self.folder_tree.get_checked_folders()
        dest_raw = self._dest_entry.get().strip()
        if not checked:
            self._status_label.configure(text="Please check at least one source folder.")
            return
        if not dest_raw:
            self._status_label.configure(text="Please choose a destination folder.")
            return

        dest = Path(dest_raw)
        self.settings_manager.settings.organizer_destination = str(dest)
        self.settings_manager.save()

        try:
            self._plan = build_organize_preview(checked, dest)
        except ValueError as exc:
            self._invalidate_preview()
            self._status_label.configure(text=str(exc))
            self._show_empty_table(str(exc))
            return
        self._render_preview_table()

    def _render_preview_table(self) -> None:
        for w in self._table_scroll.winfo_children():
            w.destroy()

        if not self._plan:
            self._start_btn.configure(state="disabled")
            self._show_empty_table("No files found to organize in the checked folders.")
            self._status_label.configure(text="Preview complete: 0 files.")
            return

        total_files = len(self._plan)
        if total_files > MAX_PREVIEW_ROWS:
            ctk.CTkLabel(
                self._table_scroll,
                text=f"Showing first {MAX_PREVIEW_ROWS} of {total_files} files",
                font=font(12, "bold"),
                text_color=ACCENT,
                anchor="w",
            ).pack(fill="x", padx=10, pady=(4, 8))

        display_items = self._plan[:MAX_PREVIEW_ROWS]
        for idx, item in enumerate(display_items):
            bg = BG_CARD if idx % 2 == 1 else BG_MAIN
            row = ctk.CTkFrame(self._table_scroll, fg_color=bg, corner_radius=6)
            row.pack(fill="x", padx=2, pady=1)
            row.grid_columnconfigure(0, weight=4)
            row.grid_columnconfigure(1, weight=1)
            row.grid_columnconfigure(2, weight=5)

            ctk.CTkLabel(
                row,
                text=str(item.source),
                font=font(11),
                text_color=TEXT_PRIMARY,
                anchor="w",
            ).grid(row=0, column=0, padx=10, pady=5, sticky="ew")

            ctk.CTkLabel(
                row,
                text=item.category,
                font=font(11, "bold"),
                text_color=ACCENT,
                anchor="w",
            ).grid(row=0, column=1, padx=10, pady=5, sticky="ew")

            ctk.CTkLabel(
                row,
                text=str(item.target),
                font=font(11),
                text_color=TEXT_SECONDARY,
                anchor="w",
            ).grid(row=0, column=2, padx=10, pady=5, sticky="ew")

        self._start_btn.configure(state="normal")
        self._status_label.configure(
            text=f"Preview ready: {total_files} file(s). Click 'Start Organize'."
        )

    def _start_organize(self) -> None:
        if not self._plan:
            return
        mode = self._mode_seg.get().lower()
        self._preview_btn.configure(state="disabled")
        self._start_btn.configure(state="disabled")
        self._undo_btn.configure(state="disabled")
        self._progress.set(0)
        self._cancel_event = threading.Event()
        self._org_queue = queue.Queue()

        plan_snapshot = list(self._plan)

        def worker() -> None:
            try:
                completed, errors = execute_organize(
                    plan=plan_snapshot,
                    mode=mode,
                    progress_callback=lambda frac, msg: self._org_queue.put(("progress", frac, msg)),
                    cancel_event=self._cancel_event,
                )
                self._org_queue.put(("done", completed, errors, mode))
            except Exception as exc:  # noqa: BLE001
                self._org_queue.put(("error", str(exc)))

        threading.Thread(target=worker, daemon=True).start()
        self.after(40, self._poll_org_queue)

    def _poll_org_queue(self) -> None:
        if not self.winfo_exists():
            return
        finished = False
        while True:
            try:
                item = self._org_queue.get_nowait()
            except queue.Empty:
                break
            kind = item[0]
            if kind == "progress":
                self._update_progress(item[1], item[2])
            elif kind == "done":
                self._on_organize_finished(item[1], item[2], item[3])
                finished = True
            elif kind == "error":
                self._on_organize_error(item[1])
                finished = True
        if not finished:
            self.after(40, self._poll_org_queue)

    def _on_organize_error(self, message: str) -> None:
        self._preview_btn.configure(state="normal")
        self._start_btn.configure(state="normal" if self._plan else "disabled")
        self._undo_btn.configure(state="normal" if has_undo_log() else "disabled")
        self._progress.set(0)
        self._status_label.configure(text=f"Organize error: {message}")

    def _update_progress(self, fraction: float, message: str) -> None:
        self._progress.set(max(0.0, min(1.0, fraction)))
        self._status_label.configure(text=message)

    def _on_organize_finished(
        self,
        completed: int,
        errors: list[tuple[Path, str]],
        mode: str,
    ) -> None:
        self._preview_btn.configure(state="normal")
        self._plan = []
        self._start_btn.configure(state="disabled")
        self._undo_btn.configure(state="normal" if has_undo_log() else "disabled")
        self._progress.set(1.0)

        verb = "moved" if mode == "move" else "copied"
        if errors:
            self._status_label.configure(
                text=f"{completed} file(s) {verb}, {len(errors)} error(s)."
            )
        else:
            self._status_label.configure(text=f"Done! {completed} file(s) {verb} safely.")
        self._show_empty_table(f"Organize complete ({completed} file(s) {verb}).")

    def _undo_last(self) -> None:
        restored, errors = undo_last_organize()
        self._undo_btn.configure(state="normal" if has_undo_log() else "disabled")
        if errors:
            self._status_label.configure(
                text=f"Restored {restored} file(s) with {len(errors)} error(s)."
            )
        else:
            self._status_label.configure(text=f"Undo complete: {restored} file(s) restored.")
