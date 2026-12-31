"""Una sola instancia: dos procesos no deben «recuperar» las operaciones del otro."""
from __future__ import annotations

import os
from pathlib import Path

from ..errors import ErrorGestor


class BloqueoInstancia:
    """El sistema operativo libera el bloqueo aunque el programa se cierre de golpe."""

    def __init__(self, ruta: Path):
        self.ruta, self._f = ruta, None

    def adquirir(self) -> None:
        self.ruta.parent.mkdir(parents=True, exist_ok=True)
        f = open(self.ruta, "a+b")
        try:
            f.seek(0)
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as e:
            f.close()
            raise ErrorGestor("El gestor documental ya está abierto.") from e
        self._f = f

    def liberar(self) -> None:
        if self._f:
            self._f.close()
            self._f = None
