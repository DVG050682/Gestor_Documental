"""Todas las pruebas trabajan con documentos ficticios en carpetas temporales."""
import keyring
import pytest
from keyring.backend import KeyringBackend

from gestor_documental.i18n import poner_idioma
from gestor_documental.services import Servicios


class ClavesEnMemoria(KeyringBackend):
    """Las pruebas nunca tocan las credenciales reales de Windows."""
    priority = 1

    def __init__(self):
        self.datos = {}

    def get_password(self, servicio, usuario):
        return self.datos.get((servicio, usuario))

    def set_password(self, servicio, usuario, clave):
        self.datos[servicio, usuario] = clave

    def delete_password(self, servicio, usuario):
        if self.datos.pop((servicio, usuario), None) is None:
            raise keyring.errors.PasswordDeleteError


@pytest.fixture(autouse=True)
def claves():
    anterior, almacen = keyring.get_keyring(), ClavesEnMemoria()
    keyring.set_keyring(almacen)
    yield almacen
    keyring.set_keyring(anterior)


@pytest.fixture(autouse=True)
def en_espanol():
    poner_idioma("es")
    yield
    poner_idioma("es")


class Entorno:
    def __init__(self, raiz):
        self.raiz, self.datos = raiz, raiz / "datos"
        self.origen, self.destino = raiz / "entrada", raiz / "biblioteca"
        self.origen.mkdir(exist_ok=True)
        self.srv = None

    def abrir(self):
        self.srv = Servicios(self.datos)
        self.srv.iniciar()
        if not self.srv.configurado:
            self.srv.configurar(self.origen, self.destino)
        return self.srv

    def cerrar(self):
        if self.srv:
            self.srv.cerrar()
            self.srv = None

    def reabrir(self):
        self.cerrar()
        return self.abrir()

    def archivo(self, nombre="factura.txt", texto="contenido ficticio"):
        ruta = self.origen / nombre
        ruta.write_text(texto, encoding="utf-8")
        return ruta

    def incorporar(self, nombre="factura.txt", carpeta="08_FINANZAS", texto="contenido ficticio", **kw):
        r = self.srv.organizador.incorporar([self.archivo(nombre, texto)], carpeta, **kw)
        assert not r.errores, r.errores
        return r.correctas[0]

    def docs(self, estado="ACTIVO"):
        return self.srv.organizador.listar(estado)[0]

    def op(self, op_id):
        return next(o for o in self.srv.organizador.operaciones() if o.id == op_id)

    def parciales(self):
        return list(self.raiz.rglob("*.gd-parcial"))


@pytest.fixture
def ent(tmp_path):
    e = Entorno(tmp_path)
    e.abrir()
    yield e
    e.cerrar()
