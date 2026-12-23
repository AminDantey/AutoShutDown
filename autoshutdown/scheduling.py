"""Scheduling helpers and a Tk-compatible, drift-resistant timer."""

from __future__ import annotations

import math
import time
from datetime import datetime, timedelta
from typing import Callable, Protocol

from autoshutdown.power import PowerAction


class PowerOperations(Protocol):
    def schedule(self, action: PowerAction, seconds: int) -> None: ...

    def cancel(self) -> None: ...

    def execute(self, action: PowerAction) -> None: ...


def parse_countdown(hours: str, minutes: str, seconds: str) -> int:
    """Validate three duration fields and return their total number of seconds."""
    values: list[int] = []
    for label, value in (("hours", hours), ("minutes", minutes), ("seconds", seconds)):
        text = value.strip()
        if text and (not text.isascii() or not text.isdigit()):
            raise ValueError(f"{label.capitalize()} must be a non-negative whole number.")
        values.append(int(text or "0"))

    hour_value, minute_value, second_value = values
    if minute_value > 59 or second_value > 59:
        raise ValueError("Minutes and seconds must be between 0 and 59.")

    total = hour_value * 3600 + minute_value * 60 + second_value
    if total == 0:
        raise ValueError("Enter a duration greater than zero.")
    return total


def next_occurrence(now: datetime, hour: int, minute: int) -> datetime:
    """Return the next local occurrence of a 24-hour time."""
    if not 0 <= hour <= 23 or not 0 <= minute <= 59:
        raise ValueError("Enter a valid time using a 24-hour clock.")

    target = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
    if target <= now:
        target += timedelta(days=1)
    return target


class AfterScheduler(Protocol):
    def after(self, milliseconds: int, callback: Callable[[], None]) -> str: ...

    def after_cancel(self, callback_id: str) -> None: ...


class TimerController:
    """Drive timer updates through a Tk-style ``after`` scheduler."""

    WARNING_SECONDS = 30

    def __init__(
        self,
        scheduler: AfterScheduler,
        power: PowerOperations,
        on_tick: Callable[[int], None],
        on_warning: Callable[[PowerAction, int], None],
        on_complete: Callable[[PowerAction], None],
        on_cancel: Callable[[], None],
        on_error: Callable[[Exception], None],
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._scheduler = scheduler
        self._power = power
        self._on_tick = on_tick
        self._on_warning = on_warning
        self._on_complete = on_complete
        self._on_cancel = on_cancel
        self._on_error = on_error
        self._clock = clock
        self._deadline: float | None = None
        self._action: PowerAction | None = None
        self._callback_id: str | None = None
        self._active = False
        self._warning_started = False
        self._windows_shutdown_pending = False

    @property
    def active(self) -> bool:
        return self._active

    def start(self, action: PowerAction, duration_seconds: int) -> None:
        if self._active:
            raise RuntimeError("A timer is already active.")
        if duration_seconds <= 0:
            raise ValueError("Timer duration must be greater than zero.")

        self._action = action
        self._deadline = self._clock() + duration_seconds
        self._active = True
        self._warning_started = False
        self._windows_shutdown_pending = False
        self._tick()

    def cancel(self) -> bool:
        if not self._active:
            return False

        if self._windows_shutdown_pending:
            try:
                self._power.cancel()
            except Exception as error:
                self._on_error(error)
                return False

        self._stop()
        self._on_cancel()
        return True

    def _stop(self) -> None:
        self._active = False
        self._deadline = None
        self._action = None
        self._windows_shutdown_pending = False
        if self._callback_id is not None:
            self._scheduler.after_cancel(self._callback_id)
            self._callback_id = None

    def _tick(self) -> None:
        self._callback_id = None
        if not self._active or self._deadline is None or self._action is None:
            return

        remaining = max(0.0, self._deadline - self._clock())
        display_seconds = math.ceil(remaining)
        self._on_tick(display_seconds)

        if not self._warning_started and remaining <= self.WARNING_SECONDS:
            self._warning_started = True
            self._on_warning(self._action, display_seconds)
            if self._action in (PowerAction.SHUTDOWN, PowerAction.RESTART):
                try:
                    self._power.schedule(self._action, display_seconds)
                    self._windows_shutdown_pending = True
                except Exception as error:
                    self._stop()
                    self._on_error(error)
                    return

        if remaining <= 0:
            action = self._action
            windows_shutdown_pending = self._windows_shutdown_pending
            self._stop()
            if not windows_shutdown_pending:
                try:
                    self._power.execute(action)
                except Exception as error:
                    self._on_error(error)
                    return
            self._on_complete(action)
            return

        next_second = remaining - (display_seconds - 1)
        delay_ms = max(1, math.ceil(next_second * 1000))
        self._callback_id = self._scheduler.after(delay_ms, self._tick)
