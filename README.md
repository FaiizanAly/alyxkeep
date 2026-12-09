<div align="center">

<img src="logo/alyxkeep_logo.png" alt="alyxkeep logo" width="96" />

# alyxkeep

**A fast, 100% offline desktop utility for Windows to find exact duplicate files and organize cluttered folders safely.**

![Python](https://img.shields.io/badge/Python-3.10%2B-0071E3?style=flat-square)
![CustomTkinter](https://img.shields.io/badge/UI-CustomTkinter-0071E3?style=flat-square)
![Windows 11](https://img.shields.io/badge/Windows%2011-Supported-0071E3?style=flat-square)
![Offline](https://img.shields.io/badge/100%25%20Offline-Zero%20Uploads-34C759?style=flat-square)
![Version](https://img.shields.io/badge/Release-v1.0.0-1D1D1F?style=flat-square)

<p align="center">
  <a href="https://github.com/FaiizanAly/alyxkeep/releases/download/v1.0.0/alyxkeep-v1.0.0-windows.zip">
    <img src="https://img.shields.io/badge/Download_for_Windows-v1.0.0_(.zip)-0071E3?style=for-the-badge&logo=windows&logoColor=white" alt="Download alyxkeep v1.0.0 for Windows" />
  </a>
</p>

</div>

---

## ✨ What is alyxkeep?

Photos, videos, and documents easily pile up across messy folders over time. **alyxkeep** is a lightweight Windows desktop utility that scans only the folders you select to solve two everyday problems—with zero cloud uploads:

1. **Find & Clean Exact Duplicates** — Detect identical files even if they were renamed across different folders.
2. **Auto-Organize Messy Folders** — Sort scattered files by file type with a mandatory preview and one-click undo.

---

## 🚀 Key Features

- 🔍 **Content-Based Duplicate Finder:** Uses a 3-stage pipeline (**Exact File Size → 64 KB Partial SHA-256 → Full SHA-256**) to detect identical files regardless of filename or folder location.
- 🖼️ **Dedicated Grid Review Window:** Opens a responsive, macOS-inspired multi-column thumbnail grid (`64x64` async previews) with group-level and individual checkboxes, auto-select presets (`Keep Oldest`, `Keep Newest`, `Keep Shortest Path`), and live recoverable space tracking.
- 🗂️ **Smart File Organizer:** Sorts cluttered directories into `Photos`, `Videos`, `Documents`, `Audio`, `Archives`, and `Others` with a mandatory `Preview` table, `Copy` or `Move` modes, collision-safe auto-renaming (`file_1.jpg`), and one-click JSON `Undo`.
- 🛡️ **Privacy & Safety First:** 100% local on-device execution (zero internet or cloud uploads), default Recycle Bin deletion (`send2trash`), last-copy protection warning, and 2-step `Force Delete` confirmation.
- ✨ **Minimal Apple-Inspired Light UI:** Clean, distraction-free interface built with CustomTkinter and Pillow.

---

## ⚡ Quick Start — Option 1: Windows `.exe` (No Python Required)

1. [**Click here to download `alyxkeep-v1.0.0-windows.zip`**](https://github.com/FaiizanAly/alyxkeep/releases/download/v1.0.0/alyxkeep-v1.0.0-windows.zip) directly (or browse all builds on the [**Releases**](https://github.com/FaiizanAly/alyxkeep/releases) page).
2. Extract the `.zip` archive to any folder on your PC.
3. Double-click **`alyxkeep.exe`** to launch the app immediately.

> **Note:** For new open-source builds, Windows SmartScreen may show *"Windows protected your PC"*. Click **More info → Run anyway** to proceed.

---

## 🛠️ Developer Setup — Option 2: Run from Source / Build `.exe`

Run **alyxkeep** directly from source on Windows 11:

```bash
git clone https://github.com/FaiizanAly/alyxkeep.git
cd alyxkeep
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
python main.py
```

To build the standalone Windows executable (`dist\alyxkeep\alyxkeep.exe`):

```bash
python -m pip install pyinstaller
python -m PyInstaller --noconfirm --noconsole --windowed --name "alyxkeep" --icon="logo\alyxkeep.ico" --add-data "logo;logo" --collect-all customtkinter main.py
```

*(You can also double-click `build_exe.bat` to automate the virtual environment setup and PyInstaller build.)*

---

## 📁 Project Architecture

```text
alyxkeep/
├── main.py                        # Entry point & Windows AppUserModelID setup
├── utils.py                       # Resource path resolver (PyInstaller-safe) & window icon helper
├── build_exe.bat                  # One-click Windows PyInstaller build script
├── setup_and_run.bat              # One-click venv setup & launch script
├── requirements.txt               # Dependencies (customtkinter, Pillow, send2trash)
├── logo/
│   ├── alyxkeep_logo.png          # App logo (source PNG)
│   └── alyxkeep.ico               # Multi-size Windows icon (16px–256px)
├── core/
│   ├── deduplicator.py            # 3-stage size + SHA-256 duplicate engine & safe delete
│   ├── organizer.py               # File categorization, preview builder, collision-safe move/copy & undo
│   └── settings.py                # JSON settings persistence & US English formatters
├── ui/
│   ├── app.py                     # Main window & sidebar navigation
│   ├── duplicates_view.py         # Duplicate scanner & persistent reopen summary card
│   ├── duplicate_review_window.py # Compact multi-column grid review window with pagination
│   ├── organizer_view.py          # File organizer UI with preview table & undo
│   ├── folder_tree.py             # Expandable folder & subfolder checkbox tree
│   ├── modals.py                  # Guide, Settings, Force Delete & Developer Credits modals
│   ├── perf.py                    # Async thumbnail LRU cache, tooltips & smooth scrolling
│   └── theme.py                   # Apple Light Mode color palette & typography
└── tests/
    └── test_core.py               # Unit tests for core deduplicator, organizer & settings
```

---

<details>
<summary>👨‍💻 Developer & Credits</summary>

Created by **Faizan Ali** (`alyxfai`)

- **GitHub:** [github.com/FaiizanAly](https://github.com/FaiizanAly)
- **LinkedIn:** [linkedin.com/in/faiizanaly](https://www.linkedin.com/in/faiizanaly/)
- **Instagram:** [instagram.com/faiizanaly](https://instagram.com/faiizanaly)
- **X (Twitter):** [x.com/faiizanaly](https://x.com/faiizanaly)

</details>
