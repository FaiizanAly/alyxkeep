<div align="center">

<img src="https://capsule-render.vercel.app/api?type=waving&color=0:0071E3,100:34AADC&height=140&section=header&text=alyxkeep&fontSize=46&fontColor=ffffff&animation=fadeIn&fontAlignY=38" alt="alyxkeep banner" width="100%" />

<img src="logo/alyxkeep_logo.png" alt="alyxkeep logo" width="92" />

<br />

<img src="https://readme-typing-svg.demolab.com?font=Segoe+UI&weight=600&size=18&duration=3000&pause=1000&color=0071E3&center=true&vCenter=true&width=650&lines=100%25+Offline+Duplicate+Finder+%26+Smart+File+Organizer;Find+Exact+Duplicates+by+Content+Regardless+of+Filename;Clean%2C+Fast+%26+Private+Desktop+Utility+for+Windows" alt="Typing SVG" />

<br />

![Windows 11](https://img.shields.io/badge/Windows%2011-Supported-0071E3?style=flat-square)
![Offline](https://img.shields.io/badge/100%25%20Offline-Zero%20Uploads-34C759?style=flat-square)
![Python](https://img.shields.io/badge/Python-3.10%2B-0071E3?style=flat-square)
![CustomTkinter](https://img.shields.io/badge/UI-CustomTkinter-0071E3?style=flat-square)
![Version](https://img.shields.io/badge/Release-v1.0.0-1D1D1F?style=flat-square)

<p align="center">
  <a href="https://github.com/FaiizanAly/alyxkeep/releases/download/v1.0.0/alyxkeep-v1.0.0-windows.zip">
    <img src="https://img.shields.io/badge/Download_for_Windows-v1.0.0_(.zip)-0071E3?style=for-the-badge&logo=windows&logoColor=white" alt="Download alyxkeep v1.0.0 for Windows" />
  </a>
</p>

</div>

---

## ✨ Key Features

| Feature | How It Helps |
| :--- | :--- |
| 🔍 **Content-Based Duplicate Finder** | Detects exact byte-for-byte duplicates using a 3-stage pipeline (**File Size → 64 KB Partial SHA-256 → Full SHA-256**), even when files are renamed across different folders. |
| 🖼️ **macOS-Style Grid Review Window** | Opens a dedicated, lag-free multi-column thumbnail grid (`64x64` async previews) with group-level & individual checkboxes, quick presets (`Keep Oldest`, `Keep Newest`, `Keep Shortest Path`), and live freed-space tracking. |
| 🗂️ **Smart File Organizer** | Automatically sorts messy folders into `Photos`, `Videos`, `Documents`, `Audio`, `Archives`, and `Others` with a mandatory `Preview` table, `Copy` or `Move` modes, collision-safe renaming (`photo_1.jpg`), and one-click JSON `Undo`. |
| 🛡️ **100% Offline & Safe** | Zero cloud uploads or telemetry. Deletes safely to the Windows Recycle Bin (`send2trash`), warns before deleting the last copy, and requires typing `DELETE` for permanent removal. |

---

## 🚀 How to Run

### 🖥️ Option A: For Normal Users (No Python Required — Recommended)

1. Click the [**Download for Windows (`alyxkeep-v1.0.0-windows.zip`)**](https://github.com/FaiizanAly/alyxkeep/releases/download/v1.0.0/alyxkeep-v1.0.0-windows.zip) button above.
2. Right-click the downloaded `.zip` file → **Extract All...** to any folder on your PC.
3. Open the extracted `alyxkeep` folder and double-click **`alyxkeep.exe`**.

> **Note:** If Windows SmartScreen shows a prompt on first launch (*"Windows protected your PC"*), click **More info → Run anyway**.

---

### 🐍 Option B: For Python Users (Run from Source Code)

```bash
git clone https://github.com/FaiizanAly/alyxkeep.git
cd alyxkeep
python -m pip install -r requirements.txt
python main.py
```

---

<details>
<summary>🛠️ <b>Developer Setup, Build `.exe` & Architecture</b></summary>

<br />

#### 1. Virtual Environment & Unit Tests
```bash
python -m venv .venv
.venv\Scripts\activate
python -m pip install -r requirements.txt
python -m unittest discover -s tests
```

#### 2. Build Standalone Windows `.exe`
```bash
python -m pip install pyinstaller
python -m PyInstaller --noconfirm --noconsole --windowed --name "alyxkeep" --icon="logo\alyxkeep.ico" --add-data "logo;logo" --collect-all customtkinter main.py
```
*(Or simply double-click `build_exe.bat` to generate `dist\alyxkeep\alyxkeep.exe` automatically.)*

#### 3. Project Architecture
```text
alyxkeep/
├── main.py                        # Entry point & Windows AppUserModelID setup
├── utils.py                       # PyInstaller-safe resource resolver & window icon helper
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

</details>

<details>
<summary>👨‍💻 <b>Developer & Credits</b></summary>

<br />

Created with ❤️ by **Faizan Ali** (`alyxfai`)

- **GitHub:** [github.com/FaiizanAly](https://github.com/FaiizanAly)
- **LinkedIn:** [linkedin.com/in/faiizanaly](https://www.linkedin.com/in/faiizanaly/)
- **Instagram:** [instagram.com/faiizanaly](https://instagram.com/faiizanaly)
- **X (Twitter):** [x.com/faiizanaly](https://x.com/faiizanaly)

</details>

<div align="center">

<img src="https://capsule-render.vercel.app/api?type=waving&color=0:0071E3,100:34AADC&height=90&section=footer" alt="alyxkeep footer" width="100%" />

</div>
