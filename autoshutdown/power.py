"""Windows-native power operations."""

from __future__ import annotations

import ctypes
import os
import subprocess
from enum import Enum


class PowerAction(str, Enum):
    SHUTDOWN = "Shutdown"
    RESTART = "Restart"
    SLEEP = "Sleep"
    HIBERNATE = "Hibernate"
    LOCK = "Lock"


class WindowsPowerOperations:
    """Perform native power actions; callers should always provide user intent."""

    def __init__(self) -> None:
        self._shutdown_pending = False

    def schedule(self, action: PowerAction, seconds: int) -> None:
        self._require_windows()
        if action not in (PowerAction.SHUTDOWN, PowerAction.RESTART):
            raise ValueError("Only shutdown and restart support a Windows countdown.")
        if seconds < 0:
            raise ValueError("The Windows countdown cannot be negative.")

        switch = "/s" if action is PowerAction.SHUTDOWN else "/r"
        self._launch(["shutdown.exe", switch, "/t", str(seconds)])
        self._shutdown_pending = True

    def cancel(self) -> None:
        self._require_windows()
        if not self._shutdown_pending:
            return

        self._launch(["shutdown.exe", "/a"])
        self._shutdown_pending = False

    def execute(self, action: PowerAction) -> None:
        self._require_windows()
        if action is PowerAction.SHUTDOWN:
            self._launch(["shutdown.exe", "/s", "/t", "0"])
        elif action is PowerAction.RESTART:
            self._launch(["shutdown.exe", "/r", "/t", "0"])
        elif action is PowerAction.SLEEP:
            self._suspend(hibernate=False)
        elif action is PowerAction.HIBERNATE:
            self._suspend(hibernate=True)
        elif action is PowerAction.LOCK:
            self._lock_workstation()
        else:
            raise ValueError(f"Unsupported power action: {action}")

    @staticmethod
    def _require_windows() -> None:
        if os.name != "nt":
            raise OSError("AutoShutDown power actions are available only on Windows.")

    @staticmethod
    def _launch(arguments: list[str]) -> None:
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        subprocess.Popen(arguments, creationflags=flags)

    @staticmethod
    def _suspend(hibernate: bool) -> None:
        success = ctypes.windll.powrprof.SetSuspendState(hibernate, False, False)
        if not success:
            raise OSError("Windows could not enter the requested power state.")

    @staticmethod
    def _lock_workstation() -> None:
        if not ctypes.windll.user32.LockWorkStation():
            raise OSError("Windows could not lock the current session.")
