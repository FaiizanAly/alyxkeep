"""Main application window and sidebar navigation for alyxkeep."""

from __future__ import annotations

import customtkinter as ctk

from core.settings import SettingsManager
from ui.duplicates_view import DuplicatesView
from ui.modals import DeveloperModal, GuideModal, SettingsModal
from ui.organizer_view import OrganizerView
from utils import apply_window_icon
from ui.theme import (
    ACCENT,
    ACCENT_HOVER,
    BG_CARD,
    BG_HOVER,
    BG_MAIN,
    BORDER,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    font,
)


class AlyxkeepApp(ctk.CTk):
    """Root desktop window for alyxkeep in Apple-inspired Light Mode."""

    def __init__(self) -> None:
        ctk.set_appearance_mode("light")
        ctk.set_default_color_theme("blue")
        super().__init__(fg_color=BG_MAIN)

        self.title("alyxkeep")
        self.geometry("1160x740")
        self.minsize(960, 620)
        apply_window_icon(self, is_root=True)

        self.settings_manager = SettingsManager()
        self._active_tab = "duplicates"
        self._nav_buttons: dict[str, ctk.CTkButton] = {}

        self._build_layout()
        self._select_tab("duplicates")

    def _build_layout(self) -> None:
        # Left Sidebar (fixed 220px width)
        sidebar = ctk.CTkFrame(
            self,
            width=220,
            corner_radius=0,
            fg_color=BG_CARD,
        )
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)

        # Subtle 1px divider between sidebar and main content
        divider = ctk.CTkFrame(self, width=1, corner_radius=0, fg_color=BORDER)
        divider.pack(side="left", fill="y")

        # Sidebar Header: alyxkeep + subtle subtitle
        brand_box = ctk.CTkFrame(sidebar, fg_color="transparent")
        brand_box.pack(fill="x", padx=20, pady=(24, 20))

        ctk.CTkLabel(
            brand_box,
            text="alyxkeep",
            font=font(22, "bold"),
            text_color=TEXT_PRIMARY,
            anchor="w",
        ).pack(fill="x")

        ctk.CTkLabel(
            brand_box,
            text="by alyxfai",
            font=font(10),
            text_color=TEXT_SECONDARY,
            anchor="w",
        ).pack(fill="x", pady=(1, 0))

        # Primary Navigation Tabs
        nav_group = ctk.CTkFrame(sidebar, fg_color="transparent")
        nav_group.pack(fill="x", padx=14)

        for key, label in (("duplicates", "Duplicates"), ("organizer", "Organizer")):
            btn = ctk.CTkButton(
                nav_group,
                text=label,
                height=38,
                corner_radius=10,
                anchor="w",
                font=font(13, "bold"),
                command=lambda k=key: self._select_tab(k),
            )
            btn.pack(fill="x", pady=3)
            self._nav_buttons[key] = btn

        # Spacer pushes bottom tabs down
        ctk.CTkFrame(sidebar, fg_color="transparent").pack(fill="both", expand=True)

        # Bottom Navigation Tabs
        bottom_divider = ctk.CTkFrame(sidebar, height=1, fg_color=BORDER)
        bottom_divider.pack(fill="x", padx=16, pady=(0, 10))

        bottom_group = ctk.CTkFrame(sidebar, fg_color="transparent")
        bottom_group.pack(fill="x", padx=14, pady=(0, 16))

        for label, cmd in (
            ("Guide", lambda: GuideModal(self, topic="all")),
            ("Settings", lambda: SettingsModal(self, self.settings_manager)),
            ("Developer", lambda: DeveloperModal(self)),
        ):
            ctk.CTkButton(
                bottom_group,
                text=label,
                height=34,
                corner_radius=8,
                anchor="w",
                fg_color="transparent",
                hover_color=BG_HOVER,
                text_color=TEXT_SECONDARY,
                font=font(12, "bold"),
                command=cmd,
            ).pack(fill="x", pady=2)

        # Main Content Host
        self._content = ctk.CTkFrame(self, fg_color=BG_MAIN, corner_radius=0)
        self._content.pack(side="left", fill="both", expand=True)

        self._views: dict[str, ctk.CTkFrame] = {
            "duplicates": DuplicatesView(self._content, self.settings_manager),
            "organizer": OrganizerView(self._content, self.settings_manager),
        }

    def _select_tab(self, tab_key: str) -> None:
        self._active_tab = tab_key
        for key, btn in self._nav_buttons.items():
            if key == tab_key:
                btn.configure(
                    fg_color=ACCENT,
                    hover_color=ACCENT_HOVER,
                    text_color="#FFFFFF",
                )
            else:
                btn.configure(
                    fg_color="transparent",
                    hover_color=BG_HOVER,
                    text_color=TEXT_PRIMARY,
                )

        for key, view in self._views.items():
            if key == tab_key:
                view.pack(fill="both", expand=True)
            else:
                view.pack_forget()
