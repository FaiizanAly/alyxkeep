<div align="center">

# 🧹 alyxkeep
<sub>by alyxfai</sub>

<br>

**Organize scattered files and remove exact duplicates — 100% safe and runs entirely on your local computer.**

![Python](https://img.shields.io/badge/Python-3.10%2B-0071E3?style=flat-square)
![Platform](https://img.shields.io/badge/Windows%2011-Supported-0071E3?style=flat-square)
![Privacy](https://img.shields.io/badge/100%25%20Local-Offline%20%26%20Private-34C759?style=flat-square)
![License](https://img.shields.io/badge/License-MIT-34C759?style=flat-square)

</div>

---

## ✨ What is alyxkeep?

Photos, videos, and documents pile up across dozens of messy folders. **alyxkeep** is a clean, lightweight desktop app that helps you declutter and organize your storage—**without ever touching a folder you did not select.**

### 🔒 100% Safe & Runs Entirely on Your Local Computer
- **Zero Cloud Uploads:** Your personal photos, videos, and documents never leave your machine.
- **100% Offline:** No internet required, no accounts, no telemetry, and no external servers.
- **You Stay in Control:** Nothing is ever deleted or moved automatically without your explicit preview and confirmation.

---

## 🧰 Two Tools in One Clean App

### 🔍 Duplicates
Finds files that are **byte-for-byte identical, even when their filenames are completely different** (e.g., `IMG_001.jpg` vs. `copy_final.jpg`).

- Compares real file content (SHA-256 hash), not filenames
- Works across **Photos, Videos, Documents**, and all other file types
- Groups every identical copy with thumbnail previews, full folder paths, sizes, and dates
- Smartly suggests which copy to **Keep** (oldest by default) while letting you override any choice
- Sends deleted files to your **Recycle Bin / Trash** so you can recover them anytime

### 📂 Organizer
Consolidates scattered files from selected folders into clean **Photos, Videos, Documents, Audio, Archives,** and **Others** directories.

- **Copy** or **Move** mode — your choice
- Mandatory **Preview** shows exact source-to-destination paths before anything runs
- Same-name files are automatically renamed (`photo_1.jpg`), never overwritten
- One-click **Undo** restores moved files back to their original folders

---

## 🛡️ Safety Guarantees

| Protection | How it keeps your files safe |
| :--- | :--- |
| **100% Local Processing** | Everything runs offline on your own CPU and disk |
| **Strict Folder Scope** | Only folders and subfolders you explicitly check are scanned |
| **Recycle Bin Default** | Deleted files go to the OS Recycle Bin (permanent delete is off by default) |
| **Last-Copy Guardrail** | Standard Delete locks automatically if all copies of a file are selected; **Force Delete** requires typing `DELETE` |
| **Live File Verification** | Skips any file modified after the scan finished |
| **Zero Overwrites** | Automatic safe renaming prevents accidental file replacement |

---

## 🚀 Get Started

### 🪟 Windows 11 (Recommended)
1. Install [Python 3.10+](https://www.python.org/downloads/) and make sure to tick **Add python.exe to PATH**
2. Click **Code → Download ZIP** on this repository and extract it
3. Double-click **`setup_and_run.bat`** to install dependencies and launch **alyxkeep**

Want a standalone desktop `.exe`? Double-click **`build_exe.bat`** to generate `dist\alyxkeep\alyxkeep.exe`.

> **Note:** Windows SmartScreen may show *"Windows protected your PC"* for new open-source builds. Click **More info → Run anyway**.

### 🍎 macOS / 🐧 Linux (Experimental)
```bash
git clone https://github.com/FaiizanAly/alyxkeep.git
cd alyxkeep
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python main.py
```

---

<details>
<summary>🛠️ Developer Architecture & Folder Structure</summary>

```text
alyxkeep/
├── main.py                  # Application entry point
├── setup_and_run.bat        # Windows 11 one-click venv setup & launch script
├── build_exe.bat            # Windows 11 PyInstaller build script (dist\alyxkeep\alyxkeep.exe)
├── requirements.txt         # Runtime dependencies (customtkinter, Pillow, send2trash)
├── LICENSE                  # MIT License
├── README.md                # Documentation
├── core/
│   ├── __init__.py
│   ├── deduplicator.py      # Two-stage size + SHA-256 engine, auto-select, safe delete
│   ├── organizer.py         # Extension categorization, preview builder, collision-safe copy/move, undo log
│   └── settings.py          # settings.json persistence, US English date & size formatters
└── ui/
    ├── __init__.py
    ├── theme.py             # Apple-inspired Light Mode palette & cross-platform font helper
    ├── app.py               # Main window, 220px sidebar navigation, isolated tool views
    ├── folder_tree.py       # Expandable checkbox subfolder tree selector
    ├── duplicates_view.py   # Duplicates Finder UI, thumbnails, live recoverable space, guardrails
    ├── organizer_view.py    # Organizer UI, mandatory preview table, Copy/Move & Undo controls
    └── modals.py            # Guide, Settings, Developer Credits (animated ❤️), and Force Delete modals
```

</details>
