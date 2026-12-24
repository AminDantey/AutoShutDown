# AutoShutDown

[English](README.md) | [فارسی](README.fa.md)

AutoShutDown is a lightweight Windows desktop app for scheduling a power action by countdown or by time of day. It uses a compact dark interface and Windows-native power controls.

## 🚀 For easy installation and use

Download the executable file `AutoShutDown.exe` from the [Releases](https://github.com/AminDantey/AutoShutDown/releases/latest) section. No Python installation is required to run this version.

## Features

- Schedule shutdown, restart, sleep, hibernate, or lock.
- Set a countdown in hours, minutes, and seconds, or choose a 24-hour time.
- Use 30-minute, 1-hour, and 2-hour countdown presets.
- See a live `HH:MM:SS` countdown and a warning during the final 30 seconds.
- Cancel an active timer; pending Windows shutdown and restart countdowns are aborted too.
- Run locally after installation; the app does not require an internet connection.

## Requirements

- Windows 10 or Windows 11
- Python 3.10 or later (developed and tested with Python 3.14)

No administrator privileges are normally required. Sleep or hibernate availability depends on the computer's Windows power configuration.

## Installation

1. Install Python for Windows and ensure `python` is available in a terminal.
2. Open a terminal in the project directory.
3. (Recommended) Create and activate a virtual environment:

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

4. Install the dependencies:

   ```powershell
   python -m pip install -r requirements.txt
   ```

## Run

```powershell
python app.py
```

Choose a power action and a scheduling mode, enter a valid time, then select **Start Timer**. The app displays a warning in the final 30 seconds. Select **Cancel Timer** to cancel; for shutdown and restart, AutoShutDown also sends Windows' native abort command.

Specific times use the local 24-hour clock. If the time has passed today, it is scheduled for the next day. Closing the window while a timer is active asks whether to cancel the timer first.

## Build a standalone Windows executable

After installing the requirements, build a single-file, windowed executable from PowerShell:

```powershell
pyinstaller --noconfirm --clean --onefile --windowed `
  --name AutoShutDown `
  --icon assets\AutoShutDown.ico `
  --add-data "assets\AutoShutDown.ico;assets" `
  --collect-all customtkinter `
  app.py
```

The executable is written to `dist\AutoShutDown.exe`. The packaged app includes CustomTkinter resources and does not need Python installed on the target computer. Build it on Windows for Windows.

## Project structure

```text
AutoShutDown/
├── app.py                    # Application entry point
├── autoshutdown/
│   ├── gui.py                # CustomTkinter interface
│   ├── power.py              # Windows-native power operations
│   └── scheduling.py         # Time validation and after()-based timer
├── assets/
│   └── AutoShutDown.ico      # Application icon
├── tests/
│   ├── test_power.py         # Mocked Windows power-operation tests
│   └── test_scheduling.py    # Safe timer and time-calculation tests
├── requirements.txt
└── README.md
```

Run the safe automated tests with:

```powershell
python -m unittest discover -v
```

The power integration tests mock native operations; they never shut down, restart, sleep, hibernate, or lock the test computer.
