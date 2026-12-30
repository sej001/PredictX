import time
import unittest

from threading import Event

from src.monitoring.monitoring_controller import (
    MonitoringController,
    ModeUnavailable,
)


class TestMonitoringController(unittest.TestCase):

    def setUp(self):

        self.saved = []

        self.release = Event()
        self.entered = Event()

        self.controller = MonitoringController(

            prepare=lambda mode: None,

            predict=lambda mode: {
                "timestamp": "2026-01-01T12:00:00+00:00",
                "simulation_mode": mode,
            },

            save=self.saved.append,
        )

    def tearDown(self):

        self.release.set()

        self.controller.stop()

        self.wait_for(
            lambda: self.controller.get_status()["status"]
            in ("stopped", "error")
        )

    def wait_for(self, condition, timeout=3):

        deadline = time.monotonic() + timeout

        while time.monotonic() < deadline:

            if condition():

                return

            time.sleep(0.01)

        self.fail(
            "Monitoring condition did not complete in time."
        )

    def start_and_wait(self):

        self.assertTrue(
            self.controller.start(interval=10)
        )

        self.wait_for(
            lambda: self.controller.get_status()[
                "readings_saved"
            ] == 1
        )

    def test_initial_status(self):

        self.assertEqual(
            self.controller.get_status()["status"],
            "stopped"
        )

    def test_start_saves_reading(self):

        self.start_and_wait()

        self.assertEqual(
            self.controller.get_status()["status"],
            "running"
        )

        self.assertEqual(len(self.saved), 1)

    def test_duplicate_start_rejected(self):

        self.start_and_wait()

        self.assertFalse(
            self.controller.start(interval=10)
        )

    def test_stop_interrupts_wait(self):

        self.start_and_wait()

        self.assertTrue(
            self.controller.stop()
        )

        self.wait_for(
            lambda: self.controller.get_status()[
                "status"
            ] == "stopped"
        )

        self.assertEqual(len(self.saved), 1)

    def test_stop_when_idle(self):

        self.assertFalse(
            self.controller.stop()
        )

    def test_restart(self):

        self.start_and_wait()

        self.controller.stop()

        self.wait_for(
            lambda: self.controller.get_status()[
                "status"
            ] == "stopped"
        )

        self.start_and_wait()

        self.assertEqual(len(self.saved), 2)

        self.assertEqual(
            self.controller.get_status()["readings_saved"],
            1
        )

    def test_invalid_interval(self):

        for interval in (0, -1, True, 1, "10", 10.0):

            with self.subTest(interval=interval):

                with self.assertRaises(ValueError):

                    self.controller.start(interval=interval)

    def test_invalid_mode(self):

        for mode in ("invalid", None, [], True):

            with self.subTest(mode=mode):

                with self.assertRaises(ValueError):

                    self.controller.start(mode=mode)

    def test_unavailable_mode(self):

        def prepare(mode):

            raise ModeUnavailable(
                "Mode is unavailable."
            )

        self.controller._prepare = prepare

        self.assertTrue(
            self.controller.start()
        )

        self.wait_for(
            lambda: self.controller.get_status()[
                "status"
            ] == "error"
        )

        self.assertEqual(
            self.controller.get_status()["last_error"],
            "Mode is unavailable."
        )

        self.assertEqual(len(self.saved), 0)

    def test_failure_is_reported(self):

        def save(result):

            raise RuntimeError(
                "Test storage failure"
            )

        self.controller._save = save

        with self.assertLogs(
            "src.monitoring.monitoring_controller",
            level="ERROR"
        ):

            self.controller.start()

            self.wait_for(
                lambda: self.controller.get_status()[
                    "status"
                ] == "error"
            )

        self.assertEqual(
            self.controller.get_status()["readings_saved"],
            0
        )

        self.assertEqual(
            self.controller.get_status()["last_error"],
            "Monitoring failed. Check the server logs."
        )

    def test_stop_during_prediction(self):

        def predict(mode):

            self.entered.set()

            self.release.wait(3)

            return {
                "timestamp": "2026-01-01T12:00:00+00:00"
            }

        self.controller._predict = predict

        self.assertTrue(self.controller.start())

        self.assertTrue(self.entered.wait(3))

        self.assertTrue(self.controller.stop())

        self.assertEqual(
            self.controller.get_status()["status"],
            "stopping"
        )

        self.assertFalse(self.controller.start())

        self.release.set()

        self.wait_for(
            lambda: self.controller.get_status()[
                "status"
            ] == "stopped"
        )

        self.assertEqual(len(self.saved), 0)


if __name__ == "__main__":

    unittest.main(verbosity=2)