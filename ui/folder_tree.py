"""Interactive expandable subfolder tree selector with checkboxes for alyxkeep."""

from __future__ import annotations

import os
from pathlib import Path
from tkinter import filedialog
from typing import Callable

import customtkinter as ctk

from ui.theme import (
    ACCENT,
    ACCENT_HOVER,
    BG_CARD,
    BG_HOVER,
    BG_MAIN,
    BORDER,
    DANGER,
    TEXT_PRIMARY,
    TEXT_SECONDARY,
    font,
)


def _norm_path_key(path: Path) -> str:
    """Return a normalized, case-insensitive (on Windows) resolved path key."""
    try:
        return os.path.normcase(str(path.resolve()))
    except OSError:
        return os.path.normcase(str(path))


class _TreeNode:
    """Internal node representing a folder in the interactive tree."""

    def __init__(self, path: Path, depth: int = 0, is_root: bool = False) -> None:
        self.path = path
        self.depth = depth
        self.is_root = is_root
        self.expanded = depth == 0
        self.checked = True
        self.children: list[_TreeNode] = []
        self._children_loaded = False

    def load_children(self) -> None:
        """Lazily enumerate immediate subdirectories."""
        if self._children_loaded:
            return
        self._children_loaded = True
        try:
            subdirs = sorted(
                (p for p in self.path.iterdir() if p.is_dir() and not p.is_symlink()),
                key=lambda p: p.name.lower(),
            )
            self.children = [_TreeNode(p, depth=self.depth + 1) for p in subdirs]
        except OSError:
            self.children = []


class FolderTreeSelector(ctk.CTkFrame):
    """Reusable interactive folder & subfolder tree with checkboxes."""

    def __init__(
        self,
        master: ctk.CTkBaseClass,
        on_change: Callable[[list[str], list[str]], None] | None = None,
        height: int = 190,
    ) -> None:
        super().__init__(
            master,
            fg_color=BG_CARD,
            corner_radius=12,
            border_width=1,
            border_color=BORDER,
        )
        self.on_change = on_change
        self._roots: list[_TreeNode] = []
        self._saved_checked: set[str] = set()
        self._has_saved_checked = False

        # Top toolbar
        toolbar = ctk.CTkFrame(self, fg_color="transparent")
        toolbar.pack(fill="x", padx=12, pady=(10, 6))

        ctk.CTkLabel(
            toolbar,
            text="Target Folders",
            font=font(13, "bold"),
            text_color=TEXT_PRIMARY,
        ).pack(side="left")

        ctk.CTkButton(
            toolbar,
            text="Clear",
            width=64,
            height=28,
            corner_radius=8,
            fg_color=BG_MAIN,
            hover_color=BG_HOVER,
            border_width=1,
            border_color=BORDER,
            text_color=TEXT_PRIMARY,
            font=font(12),
            command=self.clear_all,
        ).pack(side="right", padx=(6, 0))

        ctk.CTkButton(
            toolbar,
            text="Select All",
            width=82,
            height=28,
            corner_radius=8,
            fg_color=BG_MAIN,
            hover_color=BG_HOVER,
            border_width=1,
            border_color=BORDER,
            text_color=TEXT_PRIMARY,
            font=font(12),
            command=self.select_all,
        ).pack(side="right", padx=(6, 0))

        ctk.CTkButton(
            toolbar,
            text="+ Add Folder",
            width=106,
            height=28,
            corner_radius=8,
            fg_color=ACCENT,
            hover_color=ACCENT_HOVER,
            text_color="#FFFFFF",
            font=font(12, "bold"),
            command=self._prompt_add_folder,
        ).pack(side="right")

        # Scrollable tree container
        self._scroll = ctk.CTkScrollableFrame(
            self,
            fg_color=BG_MAIN,
            corner_radius=8,
            border_width=1,
            border_color=BORDER,
            height=height,
        )
        self._scroll.pack(fill="both", expand=True, padx=12, pady=(0, 12))

        self._render_tree()

    def load_state(self, roots: list[str], checked: list[str]) -> None:
        """Restore persisted roots and checked folder paths."""
        self._roots.clear()
        self._saved_checked = {_norm_path_key(Path(p)) for p in checked}
        self._has_saved_checked = True

        for raw in roots:
            path = Path(raw)
            if path.is_dir():
                node = _TreeNode(path, depth=0, is_root=True)
                self._apply_saved_checks(node)
                self._roots.append(node)
        self._render_tree()

    def _apply_saved_checks(self, node: _TreeNode) -> None:
        """Recursively apply persisted check states to a node and loaded children."""
        if self._has_saved_checked:
            node.checked = _norm_path_key(node.path) in self._saved_checked
        node.load_children()
        for child in node.children:
            self._apply_saved_checks(child)

    def _prompt_add_folder(self) -> None:
        """Open OS directory picker and add the selected root folder."""
        selected = filedialog.askdirectory(title="Select Folder")
        if selected:
            self.add_folder(Path(selected))

    def add_folder(self, folder: Path) -> bool:
        """Add a root folder and mark it and all its subfolders as checked."""
        folder = Path(folder)
        if not folder.is_dir():
            return False

        resolved_key = _norm_path_key(folder)
        for existing in self._roots:
            if _norm_path_key(existing.path) == resolved_key:
                return False

        node = _TreeNode(folder, depth=0, is_root=True)
        self._populate_all_checked(node, checked=True)
        self._roots.append(node)
        self._render_tree()
        self._notify_change()
        return True

    def _populate_all_checked(self, node: _TreeNode, checked: bool) -> None:
        """Recursively load subfolders and set their checked state."""
        node.checked = checked
        node.load_children()
        for child in node.children:
            self._populate_all_checked(child, checked)

    def select_all(self) -> None:
        """Check every folder and subfolder in the tree."""
        for root in self._roots:
            self._populate_all_checked(root, checked=True)
        self._render_tree()
        self._notify_change()

    def clear_all(self) -> None:
        """Uncheck all folders and subfolders (preserving added roots)."""
        for root in self._roots:
            self._populate_all_checked(root, checked=False)
        self._render_tree()
        self._notify_change()

    def _remove_root(self, root_node: _TreeNode) -> None:
        """Remove a root folder from the list."""
        self._roots = [r for r in self._roots if r is not root_node]
        self._render_tree()
        self._notify_change()

    def _toggle_expand(self, node: _TreeNode) -> None:
        """Expand or collapse a folder node."""
        node.expanded = not node.expanded
        if node.expanded:
            node.load_children()
        self._render_tree()

    def _toggle_check(self, node: _TreeNode, var: ctk.BooleanVar) -> None:
        """Toggle a node and propagate to all of its subfolders."""
        new_state = bool(var.get())
        self._populate_all_checked(node, checked=new_state)
        self._render_tree()
        self._notify_change()

    def _render_tree(self) -> None:
        """Rebuild the visible rows in the scrollable tree container."""
        for widget in self._scroll.winfo_children():
            widget.destroy()

        if not self._roots:
            empty = ctk.CTkLabel(
                self._scroll,
                text="No folders added yet. Click '+ Add Folder' to select folders to scan.",
                font=font(12),
                text_color=TEXT_SECONDARY,
            )
            empty.pack(pady=36)
            return

        for root in self._roots:
            self._render_node(root)

    def _render_node(self, node: _TreeNode) -> None:
        """Render a single folder row and its expanded children."""
        node.load_children()
        row = ctk.CTkFrame(self._scroll, fg_color="transparent", height=28)
        row.pack(fill="x", padx=4, pady=1)

        indent = node.depth * 20
        if indent > 0:
            spacer = ctk.CTkFrame(row, fg_color="transparent", width=indent, height=20)
            spacer.pack(side="left")

        if node.children:
            arrow = "▾" if node.expanded else "▸"
            ctk.CTkButton(
                row,
                text=arrow,
                width=22,
                height=22,
                corner_radius=6,
                fg_color="transparent",
                hover_color=BG_HOVER,
                text_color=TEXT_SECONDARY,
                font=font(12),
                command=lambda n=node: self._toggle_expand(n),
            ).pack(side="left", padx=(0, 2))
        else:
            leaf_pad = ctk.CTkFrame(row, fg_color="transparent", width=24, height=20)
            leaf_pad.pack(side="left")

        var = ctk.BooleanVar(value=node.checked)
        label_text = str(node.path) if node.is_root else node.path.name
        cb = ctk.CTkCheckBox(
            row,
            text=label_text,
            variable=var,
            font=font(12, "bold" if node.is_root else "normal"),
            text_color=TEXT_PRIMARY,
            fg_color=ACCENT,
            hover_color=ACCENT_HOVER,
            border_color=BORDER,
            checkmark_color="#FFFFFF",
            command=lambda n=node, v=var: self._toggle_check(n, v),
        )
        cb.pack(side="left", fill="x", expand=True)

        if node.is_root:
            ctk.CTkButton(
                row,
                text="×",
                width=24,
                height=22,
                corner_radius=6,
                fg_color="transparent",
                hover_color="#FDECEC",
                text_color=DANGER,
                font=font(13, "bold"),
                command=lambda n=node: self._remove_root(n),
            ).pack(side="right", padx=(4, 2))

        if node.expanded:
            for child in node.children:
                self._render_node(child)

    def get_checked_folders(self) -> list[Path]:
        """Return all explicitly checked folder and subfolder paths."""
        checked: list[Path] = []

        def collect(node: _TreeNode) -> None:
            if node.checked:
                checked.append(node.path)
            for child in node.children:
                collect(child)

        for root in self._roots:
            collect(root)
        return checked

    def get_state(self) -> tuple[list[str], list[str]]:
        """Return (root_paths, checked_paths) as string lists for persistence."""
        roots = [str(r.path) for r in self._roots]
        checked = [str(p) for p in self.get_checked_folders()]
        return roots, checked

    def _notify_change(self) -> None:
        if self.on_change:
            roots, checked = self.get_state()
            self.on_change(roots, checked)
