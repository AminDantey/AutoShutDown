from __future__ import annotations

import unittest
from unittest.mock import patch

from autoshutdown.power import PowerAction, WindowsPowerOperations


class PowerOperationTests(unittest.TestCase):
    @patch("autoshutdown.power.subprocess.Popen")
    def test_shutdown_and_restart_use_native_countdown(self, popen) -> None:
        operations = WindowsPowerOperations()

        operations.schedule(PowerAction.SHUTDOWN, 30)
        operations.schedule(PowerAction.RESTART, 12)

        self.assertEqual(popen.call_args_list[0].args[0], ["shutdown.exe", "/s", "/t", "30"])
        self.assertEqual(popen.call_args_list[1].args[0], ["shutdown.exe", "/r", "/t", "12"])

    @patch("autoshutdown.power.subprocess.Popen")
    def test_cancel_aborts_pending_shutdown_countdown(self, popen) -> None:
        operations = WindowsPowerOperations()
        operations.schedule(PowerAction.SHUTDOWN, 30)

        operations.cancel()
        operations.cancel()

        self.assertEqual(popen.call_count, 2)
        self.assertEqual(popen.call_args.args[0], ["shutdown.exe", "/a"])

    @patch.object(WindowsPowerOperations, "_lock_workstation")
    def test_lock_uses_windows_workstation_api(self, lock) -> None:
        WindowsPowerOperations().execute(PowerAction.LOCK)
        lock.assert_called_once_with()

    @patch.object(WindowsPowerOperations, "_suspend")
    def test_sleep_and_hibernate_use_suspend_api(self, suspend) -> None:
        operations = WindowsPowerOperations()

        operations.execute(PowerAction.SLEEP)
        operations.execute(PowerAction.HIBERNATE)

        self.assertEqual(suspend.call_args_list[0].kwargs, {"hibernate": False})
        self.assertEqual(suspend.call_args_list[1].kwargs, {"hibernate": True})

    @patch("autoshutdown.power.subprocess.Popen")
    def test_immediate_shutdown_and_restart_use_native_commands(self, popen) -> None:
        operations = WindowsPowerOperations()

        operations.execute(PowerAction.SHUTDOWN)
        operations.execute(PowerAction.RESTART)

        self.assertEqual(popen.call_args_list[0].args[0], ["shutdown.exe", "/s", "/t", "0"])
        self.assertEqual(popen.call_args_list[1].args[0], ["shutdown.exe", "/r", "/t", "0"])


if __name__ == "__main__":
    unittest.main()
