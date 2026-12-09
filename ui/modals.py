"""Modal dialogs for Guide, Settings, Developer Credits, and Force Delete in alyxkeep."""

from __future__ import annotations

import webbrowser
from pathlib import Path
from tkinter import filedialog
from typing import Callable

import customtkinter as ctk

from core.settings import SettingsManager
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
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    font,
)


class _BaseModal(ctk.CTkToplevel):
    """Centered modal base window styled in Apple-inspired Light Mode."""

    def __init__(self, parent: ctk.CTkBaseClass, title: str, width: int, height: int) -> None:
        super().__init__(parent, fg_color=BG_MAIN)
        self.title(title)
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()
        apply_window_icon(self)

        parent.update_idletasks()
        px = parent.winfo_rootx()
        py = parent.winfo_rooty()
        pw = parent.winfo_width()
        ph = parent.winfo_height()
        x = px + max(0, (pw - width) // 2)
        y = py + max(0, (ph - height) // 2)
        self.geometry(f"{width}x{height}+{x}+{y}")
        self.focus_force()


class GuideModal(_BaseModal):
    """In-app guide explaining Duplicates and Organizer in 4 simple steps."""

    def __init__(self, parent: ctk.CTkBaseClass, topic: str = "all") -> None:
        height = 500 if topic == "all" else 340
        super().__init__(parent, title="alyxkeep — Guide", width=540, height=height)

        container = ctk.CTkScrollableFrame(self, fg_color=BG_MAIN)
        container.pack(fill="both", expand=True, padx=20, pady=(16, 8))

        if topic in ("all", "duplicates"):
            self._add_section(
                container,
                "Duplicates Finder",
                [
                    "1. Click '+ Add Folder' and check the folders or subfolders you want to scan.",
                    "2. Click 'Scan for Duplicates' to compare exact file sizes and SHA-256 content hashes.",
                    "3. Review each group: alyxkeep keeps 1 copy by default. Toggle Keep/Delete as needed.",
                    "4. Click 'Delete Selected' to safely move unwanted copies to the Recycle Bin / Trash.",
                ],
            )

        if topic in ("all", "organizer"):
            self._add_section(
                container,
                "Media & File Organizer",
                [
                    "1. Add and check the source folders containing your scattered files.",
                    "2. Choose a destination folder and select Copy (safe default) or Move.",
                    "3. Click 'Preview' to inspect every file's detected category and target path.",
                    "4. Click 'Start Organize'. If you used Move, you can click 'Undo Last Organize' anytime.",
                ],
            )

        footer = ctk.CTkFrame(self, fg_color="transparent")
        footer.pack(fill="x", padx=20, pady=(4, 16))

        ctk.CTkButton(
            footer,
            text="Got It",
            width=100,
            height=34,
            corner_radius=8,
            fg_color=ACCENT,
            hover_color=ACCENT_HOVER,
            text_color="#FFFFFF",
            font=font(13, "bold"),
            command=self.destroy,
        ).pack(side="right")

    def _add_section(self, parent: ctk.CTkBaseClass, heading: str, steps: list[str]) -> None:
        card = ctk.CTkFrame(
            parent,
            fg_color=BG_CARD,
            corner_radius=12,
            border_width=1,
            border_color=BORDER,
        )
        card.pack(fill="x", pady=(0, 14))

        ctk.CTkLabel(
            card,
            text=heading,
            font=font(15, "bold"),
            text_color=TEXT_PRIMARY,
            anchor="w",
        ).pack(fill="x", padx=16, pady=(14, 6))

        for step in steps:
            ctk.CTkLabel(
                card,
                text=step,
                font=font(12),
                text_color=TEXT_SECONDARY,
                anchor="w",
                justify="left",
                wraplength=460,
            ).pack(fill="x", padx=16, pady=3)

        ctk.CTkFrame(card, fg_color="transparent", height=10).pack()


class SettingsModal(_BaseModal):
    """Application preferences modal persisted via SettingsManager."""

    def __init__(
        self,
        parent: ctk.CTkBaseClass,
        settings_manager: SettingsManager,
        on_save: Callable[[], None] | None = None,
    ) -> None:
        super().__init__(parent, title="alyxkeep — Settings", width=500, height=430)
        self.settings_manager = settings_manager
        self.on_save = on_save
        s = settings_manager.settings

        body = ctk.CTkFrame(self, fg_color=BG_MAIN)
        body.pack(fill="both", expand=True, padx=24, pady=20)

        ctk.CTkLabel(
            body,
            text="Preferences",
            font=font(18, "bold"),
            text_color=TEXT_PRIMARY,
            anchor="w",
        ).pack(fill="x", pady=(0, 14))

        # Auto-Select Rule card
        rule_card = ctk.CTkFrame(
            body,
            fg_color=BG_CARD,
            corner_radius=12,
            border_width=1,
            border_color=BORDER,
        )
        rule_card.pack(fill="x", pady=(0, 12))

        ctk.CTkLabel(
            rule_card,
            text="Duplicates Auto-Select Rule (Which Copy to Keep)",
            font=font(13, "bold"),
            text_color=TEXT_PRIMARY,
            anchor="w",
        ).pack(fill="x", padx=14, pady=(12, 6))

        self._rule_var = ctk.StringVar(value=s.auto_select_rule)
        for value, label in (
            ("oldest", "Oldest Modified Date (Shortest path tie-breaker)"),
            ("newest", "Newest Modified Date (Shortest path tie-breaker)"),
            ("preferred_folder", "Prefer Files Inside a Specific Folder"),
        ):
            ctk.CTkRadioButton(
                rule_card,
                text=label,
                variable=self._rule_var,
                value=value,
                font=font(12),
                text_color=TEXT_PRIMARY,
                fg_color=ACCENT,
                hover_color=ACCENT_HOVER,
                border_color=BORDER,
                command=self._toggle_preferred_row,
            ).pack(anchor="w", padx=16, pady=3)

        self._pref_row = ctk.CTkFrame(rule_card, fg_color="transparent")
        self._pref_row.pack(fill="x", padx=16, pady=(6, 12))

        self._pref_entry = ctk.CTkEntry(
            self._pref_row,
            placeholder_text="Select preferred folder...",
            fg_color=BG_MAIN,
            border_color=BORDER,
            text_color=TEXT_PRIMARY,
            font=font(12),
            height=30,
        )
        self._pref_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        if s.preferred_folder:
            self._pref_entry.insert(0, s.preferred_folder)

        ctk.CTkButton(
            self._pref_row,
            text="Browse",
            width=76,
            height=30,
            corner_radius=8,
            fg_color=BG_MAIN,
            hover_color=BG_HOVER,
            border_width=1,
            border_color=BORDER,
            text_color=TEXT_PRIMARY,
            font=font(12),
            command=self._browse_preferred,
        ).pack(side="right")

        self._toggle_preferred_row()

        # Deletion & Welcome card
        safety_card = ctk.CTkFrame(
            body,
            fg_color=BG_CARD,
            corner_radius=12,
            border_width=1,
            border_color=BORDER,
        )
        safety_card.pack(fill="x", pady=(0, 12))

        self._perm_var = ctk.BooleanVar(value=s.permanent_delete)
        ctk.CTkCheckBox(
            safety_card,
            text="Permanently delete files (bypass Recycle Bin / Trash)",
            variable=self._perm_var,
            font=font(12),
            text_color=TEXT_PRIMARY,
            fg_color=DANGER,
            hover_color=DANGER_HOVER,
            border_color=BORDER,
            checkmark_color="#FFFFFF",
        ).pack(anchor="w", padx=14, pady=(12, 6))

        self._welcome_var = ctk.BooleanVar(value=s.show_welcome_card)
        ctk.CTkCheckBox(
            safety_card,
            text="Show welcome card on startup",
            variable=self._welcome_var,
            font=font(12),
            text_color=TEXT_PRIMARY,
            fg_color=ACCENT,
            hover_color=ACCENT_HOVER,
            border_color=BORDER,
            checkmark_color="#FFFFFF",
        ).pack(anchor="w", padx=14, pady=(2, 12))

        # Action buttons
        btn_row = ctk.CTkFrame(body, fg_color="transparent")
        btn_row.pack(fill="x", pady=(8, 0))

        ctk.CTkButton(
            btn_row,
            text="Save Settings",
            width=120,
            height=34,
            corner_radius=8,
            fg_color=ACCENT,
            hover_color=ACCENT_HOVER,
            text_color="#FFFFFF",
            font=font(13, "bold"),
            command=self._save,
        ).pack(side="right")

        ctk.CTkButton(
            btn_row,
            text="Cancel",
            width=90,
            height=34,
            corner_radius=8,
            fg_color=BG_CARD,
            hover_color=BG_HOVER,
            border_width=1,
            border_color=BORDER,
            text_color=TEXT_PRIMARY,
            font=font(13),
            command=self.destroy,
        ).pack(side="right", padx=(0, 8))

    def _toggle_preferred_row(self) -> None:
        enabled = self._rule_var.get() == "preferred_folder"
        state = "normal" if enabled else "disabled"
        self._pref_entry.configure(state=state)

    def _browse_preferred(self) -> None:
        folder = filedialog.askdirectory(title="Select Preferred Folder")
        if folder:
            self._pref_entry.configure(state="normal")
            self._pref_entry.delete(0, "end")
            self._pref_entry.insert(0, str(Path(folder)))
            self._toggle_preferred_row()

    def _save(self) -> None:
        s = self.settings_manager.settings
        s.auto_select_rule = self._rule_var.get()
        s.preferred_folder = self._pref_entry.get().strip()
        s.permanent_delete = bool(self._perm_var.get())
        s.show_welcome_card = bool(self._welcome_var.get())
        self.settings_manager.save()
        if self.on_save:
            self.on_save()
        self.destroy()


class DeveloperModal(_BaseModal):
    """Minimalist developer credit modal with gentle heartbeat pulse animation."""

    LINKS = (
        ("GitHub", "https://github.com/FaiizanAly"),
        ("LinkedIn", "https://www.linkedin.com/in/faiizanaly/"),
        ("Instagram", "https://instagram.com/faiizanaly"),
        ("X", "https://x.com/faiizanaly"),
    )

    def __init__(self, parent: ctk.CTkBaseClass) -> None:
        super().__init__(parent, title="alyxkeep — Developer", width=400, height=320)
        self._pulse_job: str | None = None
        self._pulse_step = 0
        self.protocol("WM_DELETE_WINDOW", self._on_close)

        card = ctk.CTkFrame(
            self,
            fg_color=BG_CARD,
            corner_radius=14,
            border_width=1,
            border_color=BORDER,
        )
        card.pack(fill="both", expand=True, padx=20, pady=20)

        credit_row = ctk.CTkFrame(card, fg_color="transparent")
        credit_row.pack(pady=(26, 8))

        ctk.CTkLabel(
            credit_row,
            text="Created with ",
            font=font(15, "bold"),
            text_color=TEXT_PRIMARY,
        ).pack(side="left")

        self._heart_label = ctk.CTkLabel(
            credit_row,
            text="❤️",
            font=font(16, "bold"),
            text_color=DANGER,
            width=26,
        )
        self._heart_label.pack(side="left")

        ctk.CTkLabel(
            credit_row,
            text=" by Faizan Ali",
            font=font(15, "bold"),
            text_color=TEXT_PRIMARY,
        ).pack(side="left")

        ctk.CTkLabel(
            card,
            text="Connect online",
            font=font(12),
            text_color=TEXT_SECONDARY,
        ).pack(pady=(0, 14))

        links_frame = ctk.CTkFrame(card, fg_color="transparent")
        links_frame.pack(fill="x", padx=28)
        links_frame.grid_columnconfigure((0, 1), weight=1)

        for idx, (label, url) in enumerate(self.LINKS):
            row_idx = idx // 2
            col_idx = idx % 2
            ctk.CTkButton(
                links_frame,
                text=label,
                height=34,
                corner_radius=8,
                fg_color=BG_MAIN,
                hover_color=BG_HOVER,
                border_width=1,
                border_color=BORDER,
                text_color=ACCENT,
                font=font(12, "bold"),
                command=lambda target=url: webbrowser.open(target),
            ).grid(row=row_idx, column=col_idx, padx=6, pady=6, sticky="ew")

        ctk.CTkButton(
            card,
            text="Close",
            width=90,
            height=30,
            corner_radius=8,
            fg_color=ACCENT,
            hover_color=ACCENT_HOVER,
            text_color="#FFFFFF",
            font=font(12, "bold"),
            command=self._on_close,
        ).pack(pady=(16, 12))

        self._animate_heartbeat()

    def _animate_heartbeat(self) -> None:
        """Gentle heartbeat pulse on the ❤️ icon (low-CPU 600ms interval)."""
        if not self.winfo_exists():
            return
        size = 18 if self._pulse_step % 2 == 0 else 15
        self._heart_label.configure(font=font(size, "bold"))
        self._pulse_step += 1
        self._pulse_job = self.after(600, self._animate_heartbeat)

    def _on_close(self) -> None:
        if self._pulse_job is not None:
            try:
                self.after_cancel(self._pulse_job)
            except Exception:  # noqa: BLE001
                pass
            self._pulse_job = None
        self.destroy()


class ForceDeleteModal(_BaseModal):
    """2-step confirmation modal requiring 'DELETE' when no copy will remain."""

    def __init__(
        self,
        parent: ctk.CTkBaseClass,
        file_count: int,
        at_risk_groups: int,
        permanent: bool,
        on_confirm: Callable[[], None],
    ) -> None:
        super().__init__(parent, title="alyxkeep — Force Delete Confirmation", width=460, height=300)
        self.on_confirm = on_confirm

        banner = ctk.CTkFrame(
            self,
            fg_color=DANGER_SOFT,
            corner_radius=12,
            border_width=1,
            border_color=DANGER,
        )
        banner.pack(fill="x", padx=20, pady=(20, 12))

        ctk.CTkLabel(
            banner,
            text="Warning: No copy of this file will remain",
            font=font(14, "bold"),
            text_color=DANGER,
            anchor="w",
        ).pack(fill="x", padx=14, pady=(12, 4))

        action_word = "permanently deleted" if permanent else "moved to the Recycle Bin / Trash"
        ctk.CTkLabel(
            banner,
            text=(
                f"{file_count} file(s) across {at_risk_groups} group(s) where every copy is "
                f"marked Delete will be {action_word}."
            ),
            font=font(12),
            text_color=TEXT_PRIMARY,
            anchor="w",
            justify="left",
            wraplength=390,
        ).pack(fill="x", padx=14, pady=(0, 12))

        ctk.CTkLabel(
            self,
            text="Type DELETE below to confirm:",
            font=font(12, "bold"),
            text_color=TEXT_PRIMARY,
            anchor="w",
        ).pack(fill="x", padx=22, pady=(4, 6))

        self._entry = ctk.CTkEntry(
            self,
            placeholder_text="DELETE",
            fg_color=BG_MAIN,
            border_color=BORDER,
            text_color=TEXT_PRIMARY,
            font=font(13, "bold"),
            height=34,
        )
        self._entry.pack(fill="x", padx=22)
        self._entry.bind("<KeyRelease>", self._validate_input)

        btn_row = ctk.CTkFrame(self, fg_color="transparent")
        btn_row.pack(fill="x", padx=22, pady=(18, 16))

        self._confirm_btn = ctk.CTkButton(
            btn_row,
            text="Confirm Force Delete",
            width=165,
            height=34,
            corner_radius=8,
            fg_color=DANGER,
            hover_color=DANGER_HOVER,
            text_color="#FFFFFF",
            font=font(13, "bold"),
            state="disabled",
            command=self._confirm,
        )
        self._confirm_btn.pack(side="right")

        ctk.CTkButton(
            btn_row,
            text="Cancel",
            width=90,
            height=34,
            corner_radius=8,
            fg_color=BG_CARD,
            hover_color=BG_HOVER,
            border_width=1,
            border_color=BORDER,
            text_color=TEXT_PRIMARY,
            font=font(13),
            command=self.destroy,
        ).pack(side="right", padx=(0, 8))

    def _validate_input(self, _event: object = None) -> None:
        is_valid = self._entry.get().strip() == "DELETE"
        self._confirm_btn.configure(state="normal" if is_valid else "disabled")

    def _confirm(self) -> None:
        if self._entry.get().strip() != "DELETE":
            return
        self.destroy()
        self.on_confirm()
