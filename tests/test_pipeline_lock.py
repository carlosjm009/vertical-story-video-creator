"""Tests de modules/pipeline_lock.py: solo puede haber una ejecución del pipeline a la vez.

Trabajan sobre un directorio temporal. Incluyen una prueba con un proceso de verdad: el candado
debe liberarse solo cuando el proceso que lo tiene muere sin soltarlo (cancelar desde la interfaz,
límite de tiempo del programador...).
"""

import os
import subprocess
import sys
import tempfile
import textwrap
import time
import unittest
from pathlib import Path

from modules.pipeline_lock import (
    EXIT_BUSY,
    PipelineBusyError,
    PipelineLock,
    describe_holder,
    is_busy,
    read_holder,
)

ROOT = Path(__file__).resolve().parent.parent

# Proceso hijo que toma el candado, avisa y se queda esperando (hasta que lo maten).
_HOLDER_SCRIPT = textwrap.dedent(
    """
    import sys, time
    sys.path.insert(0, {root!r})
    from modules.pipeline_lock import PipelineLock

    lock = PipelineLock({path!r})
    print("locked" if lock.acquire() else "busy", flush=True)
    time.sleep(120)
    """
)


class LockTestCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)  # se ejecuta el último: antes hay que soltar los candados
        self.path = Path(tmp.name) / "data" / "pipeline.lock"  # la carpeta "data" aún no existe

    def new_lock(self, path=None) -> PipelineLock:
        lock = PipelineLock(path or self.path)
        self.addCleanup(lock.release)
        return lock


class PipelineLockTests(LockTestCase):
    def test_acquire_creates_the_missing_folder_and_file(self):
        lock = self.new_lock()
        self.assertTrue(lock.acquire())
        self.assertTrue(lock.held)
        self.assertTrue(self.path.is_file())

    def test_a_second_lock_on_the_same_file_is_refused_until_the_first_is_released(self):
        first = self.new_lock()
        second = self.new_lock()

        self.assertTrue(first.acquire())
        self.assertFalse(second.acquire())
        self.assertFalse(second.held)

        first.release()
        self.assertTrue(second.acquire())

    def test_acquire_is_idempotent_for_the_same_object(self):
        lock = self.new_lock()
        self.assertTrue(lock.acquire())
        self.assertTrue(lock.acquire())
        lock.release()
        self.assertFalse(lock.held)
        lock.release()  # soltar un candado que no se tiene no hace nada

    def test_different_files_do_not_interfere(self):
        first = self.new_lock(self.path)
        other = self.new_lock(self.path.with_name("otro.lock"))
        self.assertTrue(first.acquire())
        self.assertTrue(other.acquire())

    def test_context_manager_holds_the_lock_and_releases_it_on_exit(self):
        with PipelineLock(self.path) as lock:
            self.assertTrue(lock.held)
            self.assertTrue(is_busy(self.path))
        self.assertFalse(is_busy(self.path))

    def test_context_manager_raises_when_another_one_has_the_lock(self):
        holder = self.new_lock()
        self.assertTrue(holder.acquire())

        with self.assertRaises(PipelineBusyError) as caught:
            with PipelineLock(self.path):
                self.fail("No debería entrar: el candado lo tiene otro")
        self.assertIn("en curso", str(caught.exception))

    def test_context_manager_releases_the_lock_even_if_the_code_inside_fails(self):
        with self.assertRaises(ValueError):
            with PipelineLock(self.path):
                raise ValueError("fallo cualquiera")
        self.assertFalse(is_busy(self.path))

    def test_exit_busy_is_distinct_from_success_and_failure(self):
        self.assertNotIn(EXIT_BUSY, (0, 1))


class IsBusyTests(LockTestCase):
    def test_free_when_nobody_holds_it_and_when_the_file_does_not_exist(self):
        self.assertFalse(self.path.exists())
        self.assertFalse(is_busy(self.path))

    def test_busy_while_held_and_free_after_release(self):
        holder = self.new_lock()
        holder.acquire()
        self.assertTrue(is_busy(self.path))
        holder.release()
        self.assertFalse(is_busy(self.path))

    def test_checking_does_not_keep_the_lock(self):
        self.assertFalse(is_busy(self.path))
        self.assertTrue(self.new_lock().acquire())

    def test_a_path_that_cannot_be_opened_counts_as_free(self):
        # Una carpeta no se puede abrir como archivo: comprobar no debe impedir trabajar.
        folder = self.path.parent
        folder.mkdir(parents=True)
        self.assertFalse(is_busy(folder))


class HolderInfoTests(LockTestCase):
    def test_info_is_written_while_held_and_cleared_on_release(self):
        lock = self.new_lock()
        lock.acquire()
        info = read_holder(self.path)
        self.assertEqual(info.get("pid"), os.getpid())
        self.assertIn("since", info)

        lock.release()
        self.assertEqual(read_holder(self.path), {})

    def test_describe_holder_mentions_pid_and_falls_back_without_info(self):
        lock = self.new_lock()
        lock.acquire()
        text = describe_holder(self.path)
        self.assertIn("en curso", text)
        self.assertIn(f"PID {os.getpid()}", text)

        lock.release()
        self.assertEqual(describe_holder(self.path), "Ya hay una ejecución del pipeline en curso.")

    def test_read_holder_of_a_missing_file_is_empty(self):
        self.assertEqual(read_holder(self.path), {})


class AnotherProcessTests(LockTestCase):
    def test_lock_held_by_another_process_is_released_when_that_process_dies(self):
        code = _HOLDER_SCRIPT.format(root=str(ROOT), path=str(self.path))
        child = subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE, text=True)
        self.addCleanup(child.wait)
        self.addCleanup(child.kill)  # (se ejecuta antes que child.wait)
        self.addCleanup(child.stdout.close)

        self.assertEqual(child.stdout.readline().strip(), "locked")

        # Mientras el hijo vive, desde aquí se ve ocupado y no se puede tomar
        self.assertTrue(is_busy(self.path))
        self.assertFalse(PipelineLock(self.path).acquire())
        # Algunos lanzadores de Python en Windows crean un proceso intermedio: el PID que publica el
        # proceso que sostiene el candado no tiene por qué ser el de Popen. Lo importante es que haya
        # un dueño identificable y que el candado se libere al terminar el proceso hijo.
        holder = read_holder(self.path)
        self.assertIsInstance(holder.get("pid"), int)
        self.assertTrue(holder["pid"] > 0)

        # Se mata sin darle opción a soltarlo (como hace "Cancelar" o el límite de tiempo)
        child.kill()
        child.wait()

        # El sistema operativo lo libera; en Windows puede tardar un instante
        deadline = time.monotonic() + 10
        while is_busy(self.path) and time.monotonic() < deadline:
            time.sleep(0.1)
        self.assertFalse(is_busy(self.path))
        self.assertTrue(self.new_lock().acquire())


if __name__ == "__main__":
    unittest.main()
