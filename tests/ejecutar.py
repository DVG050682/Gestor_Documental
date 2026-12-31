"""Lanza toda la batería repartida en procesos paralelos: python tests/ejecutar.py"""
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
CAIDAS = "tests/test_caidas.py"
# Las caídas arrancan un proceso por caso y son lo más lento: se reparten.
GRUPOS = [[CAIDAS, "-k", k] for k in (
    "incorporar and copiando and (copiando-copiando or copiada)",
    "incorporar and copiando and not (copiando-copiando or copiada)",
    "incorporar and not copiando", "test_corte_al_copiar", "eliminar", "migrar")]
PROVEEDORES = "tests/test_proveedores.py"  # cada SDK tarda en cargarse
GRUPOS += [[PROVEEDORES, "-k", k] for k in ("anthropic", "openai", "gemini")]
MITAD = "presupuesto or limite or errores_por or peligrosa or cierre or mientras"
GRUPOS += [["tests/test_bandeja.py", "-k", k] for k in (MITAD, f"not ({MITAD})")]
REORGANIZAR = "tests/test_reorganizacion.py"
GRUPOS += [[REORGANIZAR, "-k", k] for k in ("mitad and True", "mitad and False", "not mitad")]
REPARTIDOS = {"test_caidas.py", "test_reorganizacion.py", "test_proveedores.py", "test_bandeja.py"}
GRUPOS += [[f"tests/{p.name}"] for p in sorted((RAIZ / "tests").glob("test_*.py")) if p.name not in REPARTIDOS]
GRUPOS.sort(key=lambda g: "interfaz" not in g[0] and "bandeja" not in g[0])  # lo más largo, primero


def lanzar(grupo):
    r = subprocess.run([sys.executable, "-m", "pytest", "-q", "--tb=short", "--durations=2", "-p", "no:cacheprovider", *grupo],
                       cwd=RAIZ, capture_output=True, text=True, encoding="utf-8", errors="replace",
                       env={**os.environ, "PYTHONUTF8": "1"})
    return grupo, r


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    inicio, fallos = time.time(), 0
    with ThreadPoolExecutor(max(2, min(8, os.cpu_count() or 2))) as grupo_hilos:
        for grupo, r in grupo_hilos.map(lanzar, GRUPOS):
            fallos += r.returncode != 0
            print(f"{' '.join(grupo)}: {(r.stdout.strip().splitlines() or ['sin salida'])[-1]}")
            if r.returncode:
                print(r.stdout, r.stderr)
    print(f"{'HAY FALLOS' if fallos else 'TODO CORRECTO'} en {time.time() - inicio:.0f} s")
    sys.exit(bool(fallos))
