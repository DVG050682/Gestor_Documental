"""Proceso auxiliar: muere sin limpiar nada (os._exit) en el punto indicado."""
import os
import sys
from pathlib import Path

from gestor_documental.organization.migration import migrar_biblioteca
from gestor_documental.services import Servicios

raiz, accion, modo, punto = Path(sys.argv[1]), sys.argv[2], sys.argv[3], sys.argv[4]
srv = Servicios(raiz / "datos")
srv.iniciar()
srv.tx.forzar_copia = modo == "copiando"
srv.tx._punto = lambda nombre: os._exit(77) if nombre == punto else None
if accion == "incorporar":
    print(srv.organizador.incorporar([raiz / "entrada" / "doc.txt"], "03_SALUD"))
elif accion == "copia":
    print(srv.organizador.incorporar([raiz / "entrada" / "doc.txt"], "03_SALUD", copiar=True))
elif accion == "eliminar":
    srv.tx.eliminar(srv.organizador.listar("PAPELERA")[0][0].id, "ELIMINAR")
elif accion == "reorganizar":
    srv.reorganizador.ejecutar(srv.reorganizador.mover_carpeta("03_SALUD/Medicos", "03_SALUD/Consultas"))
elif accion == "migrar":
    migrar_biblioteca(srv, raiz / "nueva")
sys.exit(0)
