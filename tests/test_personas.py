import pytest

from gestor_documental.errors import ErrorGestor


@pytest.fixture
def g(ent):
    p = ent.srv.personas

    def doc(nombre, *personas):
        ent.incorporar(f"{nombre}.txt", texto=nombre)
        with p.bd.sesion() as s:
            d = max(ent.docs(), key=lambda d: d.id).id
            p.vincular(s, d, [{"nombre": n, "rol": r} for n, r in personas])
        return d
    p.doc = doc
    p.por = lambda nombre: [x for x in p.listar() if x["nombre"] == nombre]
    return p


def test_variantes_del_mismo_nombre(g):
    g.doc("a", ("Ana Ruiz Gil", "titular"))
    g.doc("b", ("RUÍZ GIL, ANA", "relacionada"))
    assert len(g.listar()) == 1 and g.listar()[0]["documentos"] == 2
    g.doc("c", ("Ana Ruiz", "titular"))  # podría ser ella o no: se propone y se avisa
    corta = g.por("Ana Ruiz")[0]
    assert corta["estado"] == "PROPUESTA" and corta["similar"] == "Ana Ruiz Gil"


def test_unir_conserva_alias_y_documentos(g):
    d = g.doc("a", ("Ana Ruiz Gil", "relacionada"), ("Ana Ruiz", "titular"))
    larga, corta = g.por("Ana Ruiz Gil")[0]["id"], g.por("Ana Ruiz")[0]["id"]
    otra = g.crear("Luis Gil")
    g.relacionar(corta, otra, "Madre")
    g.unir(corta, larga)
    p = next(x for x in g.listar() if x["id"] == larga)
    assert p["alias"] == ["Ana Ruiz"] and p["familia"] == ["madre de Luis Gil"] and p["estado"] == "CONFIRMADA"
    assert [(x.id, rol) for x, rol in g.documentos(larga)] == [(d, "titular")]
    g.doc("b", ("Ana Ruiz", "titular"))  # ya reconoce el alias
    assert len(g.listar()) == 2
    with pytest.raises(ErrorGestor):
        g.unir(corta, larga)


def test_separar_homonimos(g):
    d1, d2 = g.doc("a", ("Juan Pérez", "titular")), g.doc("b", ("Juan Pérez", "titular"))
    original = g.listar()[0]["id"]
    nueva = g.separar(original, [d2], "Juan Pérez")
    assert [d.id for d, _ in g.documentos(original)] == [d1] and [d.id for d, _ in g.documentos(nueva)] == [d2]
    g.doc("c", ("Juan Pérez", "titular"))  # ambiguo: no se asigna a ninguno de los dos
    assert len(g.por("Juan Pérez")) == 3


def test_renombrar_rol_y_validaciones(g):
    d = g.doc("a", ("J. Perez", "titular"))
    i = g.listar()[0]["id"]
    g.renombrar(i, "Juan Pérez Soto")
    g.confirmar(i)
    assert g.listar()[0]["alias"] == ["J. Perez"]
    g.cambiar_rol(i, d)
    assert g.documentos(i)[0][1] == "relacionada"
    for mala in (lambda: g.crear("  "), lambda: g.anadir_alias(i, "-"), lambda: g.unir(i, i), lambda: g.relacionar(i, i, "x")):
        with pytest.raises(ErrorGestor):
            mala()
