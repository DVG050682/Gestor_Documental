"""Vigila una carpeta y avisa una sola vez cuando los cambios se calman."""
from __future__ import annotations

import logging
from pathlib import Path
from threading import Lock, Timer
from typing import Callable

from watchdog.events import EVENT_TYPE_CLOSED_NO_WRITE, EVENT_TYPE_OPENED, FileSystemEventHandler
from watchdog.observers import Observer

log = logging.getLogger(__name__)


class VigilanteCarpeta(FileSystemEventHandler):
    def __init__(self, al_cambiar: Callable[[], None], calma: float = 2.0):
        self.al_cambiar, self.calma = al_cambiar, calma
        self._observador = None
        self._temporizador: Timer | None = None
        self._candado = Lock()

    def iniciar(self, carpeta: Path) -> None:
        self.detener()
        if not carpeta.is_dir():
            return
        try:
            observador = Observer()
            observador.daemon = True
            observador.schedule(self, str(carpeta), recursive=True)
            observador.start()
            self._observador = observador
        except OSError as e:  # p. ej. unidades de red sin notificaciones: queda el botón Actualizar
            log.warning("No se puede vigilar la carpeta de origen: %s", type(e).__name__)

    def detener(self) -> None:
        observador, self._observador = self._observador, None
        if observador:
            observador.stop()
            observador.join(5)
        with self._candado:
            if self._temporizador:
                self._temporizador.cancel()
                self._temporizador = None

    def on_any_event(self, event) -> None:
        if event.event_type in (EVENT_TYPE_OPENED, EVENT_TYPE_CLOSED_NO_WRITE):
            return
        with self._candado:
            if self._temporizador:
                self._temporizador.cancel()
            if self._observador:
                self._temporizador = Timer(self.calma, self.al_cambiar)
                self._temporizador.daemon = True
                self._temporizador.start()
