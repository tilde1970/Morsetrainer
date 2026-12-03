"""Messzeile nach jedem Test, um einen Absturz in Tk einzugrenzen: Was wächst
im Prozess? Nur eingeschaltet mit MORSETRAINER_TEST_MESSEN=1 (Workflow
„Einzeltest“). Zählt nur und sammelt nichts ein, damit der Ablauf möglichst
bleibt wie ohne Messung.

Felder: rss = Speicher in MB, threads = Threads des Prozesses, fds = offene
Dateien, tk = noch lebende Tcl-Interpreter, vars/bilder = Tk-Variablen und
-Bilder, dazu die Namen der Python-Threads neben dem Hauptthread."""
import gc
import os
import sys
import threading
import tkinter
import unittest


def _status(key: str) -> int:
    try:
        with open("/proc/self/status") as status:
            for line in status:
                if line.startswith(key + ":"):
                    return int(line.split()[1])
    except OSError:
        pass
    return -1  # nicht Linux


def _open_files() -> int:
    try:
        return len(os.listdir("/proc/self/fd"))
    except OSError:
        return -1


def line() -> str:
    interpreters, variables, images = set(), 0, 0
    objects = gc.get_objects()
    for obj in objects:
        kind = type(obj)
        if issubclass(kind, tkinter.Variable):
            variables += 1
        elif issubclass(kind, tkinter.Image):
            images += 1
        # Der Interpreter selbst steht nicht in der Liste, nur wer ihn hält.
        for held in gc.get_referents(obj):
            if type(held).__name__ == "tkapp":
                interpreters.add(id(held))
    del objects
    names = [t.name for t in threading.enumerate() if t is not threading.main_thread()]
    return (f"MESS rss={_status('VmRSS') // 1024} threads={_status('Threads')} fds={_open_files()} "
            f"tk={len(interpreters)} vars={variables} bilder={images} py={names}")


def install() -> None:
    run = unittest.TestCase.run

    def measured(self, result=None):
        try:
            return run(self, result)
        finally:
            print(f"\n{line()} nach {self.id()}", file=sys.__stderr__, flush=True)

    unittest.TestCase.run = measured
