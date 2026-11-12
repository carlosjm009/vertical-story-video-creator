"""Tests del programador (run_scheduler.py): cuándo toca ejecutar y cómo se anota cada resultado.

Se simulan el pipeline, los avisos, el recuento de historias y el guardado del estado: no se lanza
ningún proceso ni se escribe en data/. Ejecútalos con el Python del entorno virtual
(ver docs/DESARROLLO.md): run_scheduler importa config, que necesita python-dotenv.
"""

import logging
import unittest
from datetime import datetime, timedelta
from unittest import mock

import run_scheduler

NOW = datetime(2026, 11, 12, 12, 0, 0)


def _iso(moment: datetime) -> str:
    return moment.isoformat(timespec="seconds")


class IsDueTests(unittest.TestCase):
    def test_due_when_it_has_never_run(self):
        self.assertTrue(run_scheduler._is_due({}, 8.0, NOW))

    def test_due_when_the_saved_date_is_not_valid(self):
        self.assertTrue(run_scheduler._is_due({"last_run_at": "esto no es una fecha"}, 8.0, NOW))

    def test_not_due_before_the_interval(self):
        state = {"last_run_at": _iso(NOW - timedelta(hours=7, minutes=59))}
        self.assertFalse(run_scheduler._is_due(state, 8.0, NOW))

    def test_due_exactly_at_the_interval(self):
        state = {"last_run_at": _iso(NOW - timedelta(hours=8))}
        self.assertTrue(run_scheduler._is_due(state, 8.0, NOW))

    def test_due_after_the_interval(self):
        state = {"last_run_at": _iso(NOW - timedelta(hours=20))}
        self.assertTrue(run_scheduler._is_due(state, 8.0, NOW))

    def test_due_when_the_clock_went_backwards(self):
        state = {"last_run_at": _iso(NOW + timedelta(hours=1))}
        self.assertTrue(run_scheduler._is_due(state, 8.0, NOW))

    def test_fractional_intervals(self):
        self.assertTrue(run_scheduler._is_due({"last_run_at": _iso(NOW - timedelta(minutes=31))}, 0.5, NOW))
        self.assertFalse(run_scheduler._is_due({"last_run_at": _iso(NOW - timedelta(minutes=29))}, 0.5, NOW))


class NextRunTextTests(unittest.TestCase):
    def test_adds_the_interval_to_the_last_run(self):
        state = {"last_run_at": "2026-11-12T10:00:00"}
        self.assertEqual(run_scheduler._next_run_text(state, 8.0), "2026-11-12 18:00")

    def test_without_a_previous_run(self):
        self.assertEqual(run_scheduler._next_run_text({}, 8.0), "en cuanto sea posible")


class CheckAndRunTests(unittest.TestCase):
    def setUp(self):
        logging.disable(logging.CRITICAL)
        self.addCleanup(logging.disable, logging.NOTSET)

        # Nada de esto debe ejecutarse de verdad: ni el pipeline, ni los avisos, ni escribir el estado.
        for name in ("_pending_stories", "run_bot", "notify", "_save_state"):
            patcher = mock.patch.object(run_scheduler, name)
            setattr(self, name.lstrip("_"), patcher.start())
            self.addCleanup(patcher.stop)

    def test_not_due_does_nothing(self):
        state = {"last_run_at": _iso(datetime.now())}
        self.assertEqual(run_scheduler.check_and_run(state, 8.0), "not_due")
        self.run_bot.assert_not_called()
        self.save_state.assert_not_called()

    def test_without_stories_it_notifies_only_once(self):
        self.pending_stories.return_value = 0
        state = {}

        self.assertEqual(run_scheduler.check_and_run(state, 8.0), "no_stories")
        self.assertEqual(run_scheduler.check_and_run(state, 8.0), "no_stories")

        self.assertEqual(self.notify.call_count, 1)
        self.assertTrue(state["no_stories_notified"])
        self.run_bot.assert_not_called()

    def test_successful_run_is_recorded_and_resets_counters(self):
        self.pending_stories.side_effect = [2, 1]  # antes de ejecutar y después de ejecutar
        self.run_bot.return_value = ("ok", "Vídeo generado correctamente.")
        state = {"consecutive_failures": 2, "no_stories_notified": True}

        self.assertEqual(run_scheduler.check_and_run(state, 8.0, force=True), "ok")

        self.run_bot.assert_called_once()
        self.assertEqual(state["last_status"], "ok")
        self.assertEqual(state["consecutive_failures"], 0)
        self.assertFalse(state["no_stories_notified"])
        self.assertIn("last_run_at", state)
        self.assertIn("last_finished_at", state)
        self.notify.assert_not_called()
        self.assertEqual(self.save_state.call_count, 2)  # al empezar y al terminar

    def test_processing_the_last_story_notifies_and_avoids_a_repeated_notice(self):
        self.pending_stories.side_effect = [1, 0]
        self.run_bot.return_value = ("ok", "Vídeo generado correctamente.")
        state = {}

        self.assertEqual(run_scheduler.check_and_run(state, 8.0, force=True), "ok")

        self.assertEqual(self.notify.call_count, 1)
        self.assertTrue(state["no_stories_notified"])

    def test_failure_counts_consecutive_failures_and_notifies(self):
        self.pending_stories.return_value = 1
        self.run_bot.return_value = ("failed", "fallo de audio")
        state = {"consecutive_failures": 1}

        self.assertEqual(run_scheduler.check_and_run(state, 8.0, force=True), "failed")

        self.assertEqual(state["consecutive_failures"], 2)
        self.assertEqual(state["last_status"], "failed")
        self.assertEqual(state["last_message"], "fallo de audio")
        self.notify.assert_called_once()
        self.assertIn("fallo de audio", self.notify.call_args[0][0])

    def test_timeout_is_reported_as_timeout_and_counts_as_a_failure(self):
        self.pending_stories.return_value = 1
        self.run_bot.return_value = ("timeout", "superó el límite")
        state = {}

        self.assertEqual(run_scheduler.check_and_run(state, 8.0, force=True), "timeout")

        self.assertEqual(state["consecutive_failures"], 1)
        self.notify.assert_called_once()

    def test_force_runs_even_when_it_is_not_due(self):
        self.pending_stories.return_value = 1
        self.run_bot.return_value = ("ok", "Vídeo generado correctamente.")
        state = {"last_run_at": _iso(datetime.now())}

        self.assertEqual(run_scheduler.check_and_run(state, 8.0, force=True), "ok")
        self.run_bot.assert_called_once()


if __name__ == "__main__":
    unittest.main()
