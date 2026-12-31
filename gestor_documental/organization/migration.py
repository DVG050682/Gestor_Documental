"""Cambio de ubicación de la biblioteca: copia verificada; la carpeta antigua no se toca."""
from __future__ import annotations

import os
import shutil
from pathlib import Path
from typing import Callable

from ..database.models import EstadoOp, TipoOp
from ..errors import Cancelado, ErrorGestor
from .files import MAX_RUTA, borrar_archivo, copiar_a_disco, hash_archivo
from .library import _error_recorrido


def _inventario(raiz: Path) -> dict[Path, tuple[int, int]]:
    salida = {}
    for base, _, nombres in os.walk(raiz, onerror=_error_recorrido):
        for n in nombres:
            ruta = Path(base) / n
            info = ruta.stat()
            salida[ruta.relative_to(raiz)] = (info.st_size, info.st_mtime_ns)
    return salida


def migrar_biblioteca(servicios, nueva: Path, progreso: Callable[[int, int, str], None] = lambda *a: None,
                      cancelado: Callable[[], bool] = lambda: False) -> int:
    """Devuelve el número de archivos migrados. Si falla o se cancela, todo sigue como estaba."""
    tx, bib = servicios.tx, servicios.biblioteca
    with servicios.candado:
        bib.comprobar()
        antigua, nueva = bib.raiz, nueva.resolve()
        servicios.validar_carpetas(Path(servicios.config.carpeta_origen), nueva, antigua)
        if nueva.exists() and any(nueva.iterdir()):
            raise ErrorGestor("La nueva carpeta debe estar vacía.")
        inventario = _inventario(antigua)
        largas = [r for r in inventario if len(str(nueva / r)) > MAX_RUTA]
        if largas:
            raise ErrorGestor(f"{len(largas)} archivos tendrían una ruta demasiado larga en esa carpeta.")
        nueva_existia = nueva.exists()
        nueva.mkdir(parents=True, exist_ok=True)
        necesario = int(sum(t for t, _ in inventario.values()) * 1.05) + 50 * 1024 * 1024
        if shutil.disk_usage(nueva).free < necesario:
            if not nueva_existia:
                nueva.rmdir()
            raise ErrorGestor(f"No hay espacio suficiente: hacen falta {necesario // 1024**2} MB.")

        servicios.copias.crear("antes-de-migrar")
        op = tx._registrar(tipo=TipoOp.MIGRACION, origen=str(antigua), destino=str(nueva),
                           motivo="Cambio de carpeta de la biblioteca")
        copiados: list[Path] = []
        try:
            for base, dirs, _ in os.walk(antigua, onerror=_error_recorrido):
                for d in dirs:
                    (nueva / (Path(base) / d).relative_to(antigua)).mkdir(exist_ok=True)
            for n, relativa in enumerate(inventario, 1):
                if cancelado():
                    raise Cancelado("Migración cancelada. La biblioteca sigue en su sitio.")
                progreso(n, len(inventario), relativa.name)
                destino = nueva / relativa
                copiados.append(destino)
                copiar_a_disco(antigua / relativa, destino)
                if hash_archivo(destino) != hash_archivo(antigua / relativa):
                    raise ErrorGestor(f"La verificación ha fallado en {relativa}.")
            if _inventario(antigua) != inventario:
                raise ErrorGestor("La biblioteca cambió durante la migración. Cierra los documentos "
                                  "abiertos y vuelve a intentarlo.")
            tx._punto("migracion_copiada")
            servicios.config.carpeta_destino = str(nueva)
            try:
                servicios.config.guardar()  # aquí se hace efectivo el cambio
            except OSError:
                servicios.config.carpeta_destino = str(antigua)
                raise
        except Exception as e:
            limpio = _limpiar(nueva, copiados, nueva_existia)
            tx._cerrar(op.id, EstadoOp.FALLIDA, f"{e}" + ("" if limpio else f" Quedan restos en {nueva}"))
            raise
        bib.raiz = nueva
        tx._punto("migracion_confirmada")
        tx._cerrar(op.id, EstadoOp.COMPLETADA, f"{len(inventario)} archivos verificados. "
                   f"La carpeta antigua se conserva en {antigua}")
        return len(inventario)


def _limpiar(nueva: Path, copiados: list[Path], conservar_raiz: bool) -> bool:
    """Quita solo lo que hemos copiado nosotros; rmdir nunca borra carpetas con contenido."""
    try:
        for archivo in copiados:
            if archivo.exists():
                borrar_archivo(archivo)
        for base, _, _ in os.walk(nueva, topdown=False):
            if Path(base) != nueva or not conservar_raiz:
                os.rmdir(base)
        return True
    except OSError:
        return False
