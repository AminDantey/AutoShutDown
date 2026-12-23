from __future__ import annotations

import unittest
from datetime import datetime
from typing import Callable

from autoshutdown.power import PowerAction
from autoshutdown.scheduling import TimerController, next_occurrence, parse_countdown


class FakeAfter:
    def __init__(self) -> None:
        self.now = 0.0
        self._next_id = 0
        self.callbacks: dict[str, tuple[float, Callable[[], None]]] = {}

    def after(self, milliseconds: int, callback: Callable[[], None]) -> str:
        self._next_id += 1
        callback_id = str(self._next_id)
        self.callbacks[callback_id] = (
            self.now + milliseconds / 1000,
            callback,
        )
        return callback_id

    def after_cancel(self, callback_id: str) -> None:
        self.callbacks.pop(callback_id, None)

    def advance(self, seconds: float) -> None:
        target = self.now + seconds
        while self.callbacks:
            callback_id, (due, callback) = min(
                self.callbacks.items(), key=lambda item: item[1][0]
            )
            if due > target:
                break
            self.now = due
            del self.callbacks[callback_id]
            callback()
        self.now = target


class FakePower:
    def __init__(self) -> None:
        self.scheduled: list[tuple[PowerAction, int]] = []
        self.cancelled = 0
        self.executed: list[PowerAction] = []

    def schedule(self, action: PowerAction, seconds: int) -> None:
        self.scheduled.append((action, seconds))

    def cancel(self) -> None:
        self.cancelled += 1

    def execute(self, action: PowerAction) -> None:
        self.executed.append(action)


class SchedulingTests(unittest.TestCase):
    def test_countdown_fields_are_validated_and_converted(self) -> None:
        self.assertEqual(parse_countdown("1", "2", "3"), 3723)
        self.assertEqual(parse_countdown("0", "", "30"), 30)

        for values in (
            ("-1", "0", "0"),
            ("0", "60", "0"),
            ("0", "0", "60"),
            ("0", "0", "0"),
            ("one", "0", "0"),
        ):
            with self.subTest(values=values), self.assertRaises(ValueError):
                parse_countdown(*values)

    def test_specific_time_today_and_next_day(self) -> None:
        now = datetime(2026, 12, 3, 2, 29, 30)
        self.assertEqual(
            next_occurrence(now, 2, 30),
            datetime(2026, 12, 3, 2, 30),
        )
        self.assertEqual(
            next_occurrence(now, 2, 0),
            datetime(2026, 12, 4, 2, 0),
        )

    def test_invalid_specific_time_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            next_occurrence(datetime.now(), 24, 0)
        with self.assertRaises(ValueError):
            next_occurrence(datetime.now(), 0, 60)

    def test_cancellation_removes_callback_without_executing_action(self) -> None:
        scheduler = FakeAfter()
        power = FakePower()
        timer = self.make_timer(scheduler, power)

        timer.start(PowerAction.SLEEP, 60)
        self.assertTrue(timer.active)
        self.assertTrue(timer.cancel())
        scheduler.advance(120)

        self.assertFalse(timer.active)
        self.assertEqual(power.executed, [])
        self.assertEqual(power.cancelled, 0)

    def test_shutdown_warning_starts_synchronized_windows_countdown(self) -> None:
        scheduler = FakeAfter()
        power = FakePower()
        warnings: list[tuple[PowerAction, int]] = []
        timer = self.make_timer(
            scheduler,
            power,
            on_warning=lambda action, seconds: warnings.append((action, seconds)),
        )

        timer.start(PowerAction.SHUTDOWN, 31)
        scheduler.advance(1)

        self.assertEqual(warnings, [(PowerAction.SHUTDOWN, 30)])
        self.assertEqual(power.scheduled, [(PowerAction.SHUTDOWN, 30)])
        self.assertTrue(timer.active)

        scheduler.advance(30)
        self.assertFalse(timer.active)
        self.assertEqual(power.executed, [])

    def test_cancel_aborts_a_pending_windows_countdown(self) -> None:
        scheduler = FakeAfter()
        power = FakePower()
        timer = self.make_timer(scheduler, power)
        timer.start(PowerAction.RESTART, 30)

        self.assertEqual(power.scheduled, [(PowerAction.RESTART, 30)])
        self.assertTrue(timer.cancel())
        self.assertEqual(power.cancelled, 1)

    def test_other_actions_execute_only_at_deadline(self) -> None:
        scheduler = FakeAfter()
        power = FakePower()
        timer = self.make_timer(scheduler, power)
        timer.start(PowerAction.HIBERNATE, 2)

        scheduler.advance(1)
        self.assertEqual(power.executed, [])
        scheduler.advance(1)
        self.assertEqual(power.executed, [PowerAction.HIBERNATE])

    def test_timer_uses_deferred_callbacks_instead_of_waiting(self) -> None:
        scheduler = FakeAfter()
        power = FakePower()
        timer = self.make_timer(scheduler, power)

        timer.start(PowerAction.LOCK, 10)

        self.assertTrue(timer.active)
        self.assertEqual(len(scheduler.callbacks), 1)

    @staticmethod
    def make_timer(
        scheduler: FakeAfter,
        power: FakePower,
        on_warning: Callable[[PowerAction, int], None] | None = None,
    ) -> TimerController:
        return TimerController(
            scheduler=scheduler,
            power=power,
            on_tick=lambda _: None,
            on_warning=on_warning or (lambda *_: None),
            on_complete=lambda _: None,
            on_cancel=lambda: None,
            on_error=lambda error: (_ for _ in ()).throw(error),
            clock=lambda: scheduler.now,
        )


if __name__ == "__main__":
    unittest.main()
