"""Bandeja de entrada: detección, análisis y aprobación. Nada se incorpora sin el usuario."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from threading import Event, Lock, RLock
from typing import Callable

from sqlalchemy import select
from sqlalchemy.orm.attributes import flag_modified

from ..ai import classifier
from ..ai.ai_provider import ErrorIA
from ..database.models import (Analisis, Decision, Descarte, Documento, DocumentoPersona, Entrada, EstadoDoc, EstadoEntrada,
                               EstadoOp, Operacion, Persona, TextoExtraido, TipoOp, ahora)
from ..documents import document_reader
from ..documents.pdf_reader import OCR
from ..errors import ErrorGestor, ErrorOperacion
from ..people.people_manager import TITULAR
from ..security.recovery_manager import ResultadoLote
from . import coherence
from .files import hash_archivo, nombre_libre
from .library import PENDIENTE, PREFIJO, normalizar
from .organizer import listar_entrada

NO_IA = "no_ia|"  # clave de los contenidos que no deben enviarse
APROBADO = "Aprobado por el usuario"
CAMPOS_DATOS = {"tipo_documental": "tipo", "asunto": "asunto", "organismo": "organismo"}


@dataclass
class EstadoBandeja:
    entradas: list[Entrada]
    inestables: int  # archivos que aún se están copiando o están bloqueados


class Bandeja:
    def __init__(self, bd, config, bib, tx, organizador, ia, personas):
        self.bd, self.config, self.bib, self.tx = bd, config, bib, tx
        self.organizador, self.ia, self.personas = organizador, ia, personas
        self._candado = Lock()
        self._propuestas = RLock()  # quien lee y reescribe propuestas; siempre un instante
        self._ultima = None

    # --- detección --------------------------------------------------------------------
    def sincronizar(self, cancelado: Callable[[], bool] = lambda: False) -> EstadoBandeja:
        """Actualiza la bandeja. Solo lee los archivos nuevos o cambiados."""
        with self._candado:
            vistos, inestables = listar_entrada(Path(self.config.carpeta_origen)), 0
            with self.bd.sesion() as s:
                conocidas = {e.ruta: e for e in s.scalars(select(Entrada))}
            firmas: dict[str, tuple[str, int, int]] = {}
            for v in vistos:
                if cancelado():
                    break
                ruta = str(v.ruta)
                try:
                    antes = v.ruta.stat()
                    e = conocidas.get(ruta)
                    if e and (e.tamano, e.mtime_ns) == (antes.st_size, antes.st_mtime_ns):
                        firmas[ruta] = (e.sha256, e.tamano, e.mtime_ns)
                        continue
                    sha, despues = hash_archivo(v.ruta), v.ruta.stat()
                    if (antes.st_size, antes.st_mtime_ns) != (despues.st_size, despues.st_mtime_ns):
                        raise PermissionError
                    firmas[ruta] = (sha, antes.st_size, antes.st_mtime_ns)
                except FileNotFoundError:
                    continue
                except OSError:
                    inestables += 1
            presentes = {str(v.ruta) for v in vistos}
            with self.bd.sesion() as s:
                activos = {sha: i for i, sha in s.execute(select(Documento.id, Documento.sha256).where(
                    Documento.estado == EstadoDoc.ACTIVO))}
                for e in list(s.scalars(select(Entrada))):
                    if e.ruta not in presentes:
                        s.delete(e)
                s.flush()
                actuales = {e.ruta: e for e in s.scalars(select(Entrada))}
                for ruta, (sha, tamano, mtime) in firmas.items():
                    e = actuales.get(ruta)
                    if e is None:
                        e = Entrada(ruta=ruta, sha256=sha, tamano=tamano, mtime_ns=mtime, estado=EstadoEntrada.NUEVO,
                                    aviso="")
                        s.add(e)
                    elif e.sha256 != sha:
                        e.sha256, e.estado, e.propuesta, e.aviso = sha, EstadoEntrada.NUEVO, None, ""
                    e.tamano, e.mtime_ns = tamano, mtime
                    self._actualizar_estado(s, e, activos.get(sha))
            self._unificar()
            with self.bd.sesion() as s:
                orden = {str(v.ruta): i for i, v in enumerate(vistos)}
                entradas = sorted(s.scalars(select(Entrada)), key=lambda e: orden.get(e.ruta, 0))
            return EstadoBandeja(entradas, inestables)

    def pendientes(self) -> int:
        """Archivos que aún esperan una decisión."""
        bandeja = self.sincronizar()
        terminados = (EstadoEntrada.INCORPORADO, EstadoEntrada.RECHAZADO)
        return sum(e.estado not in terminados for e in bandeja.entradas) + bandeja.inestables

    def _unificar(self) -> None:
        """Carpetas coherentes y nombres descriptivos en todas las propuestas pendientes."""
        with self._propuestas, self.bd.sesion() as s:
            filas = {e.id: e for e in s.scalars(select(Entrada).where(Entrada.estado.not_in(
                (EstadoEntrada.INCORPORADO, EstadoEntrada.RECHAZADO)))) if e.propuesta}
            for e in filas.values():
                if (coherence.clasificar(e.propuesta) == coherence.IDENTIDAD
                        and "tipo_documental" not in coherence.manuales(e.propuesta)):
                    leido = s.get(TextoExtraido, e.sha256)
                    tipo = classifier.tipo_por_lectura_mecanica(leido.texto) if leido else None
                    if tipo and coherence.clase_identidad(e.propuesta["tipo_documental"]) != tipo:
                        e.propuesta = {**e.propuesta, "tipo_documental": tipo}
            titulares: dict[int, list[str]] = {}
            for doc_id, nombre in s.execute(select(DocumentoPersona.documento_id, Persona.nombre).join(
                    Persona, Persona.id == DocumentoPersona.persona_id).where(DocumentoPersona.rol == TITULAR)):
                titulares.setdefault(doc_id, []).append(nombre)
            archivados = [coherence.Archivado(d.tipo_documental, d.organismo, sorted(titulares.get(d.id, [])),
                                              d.ruta[len(PREFIJO):].rpartition("/")[0])
                          for d in s.scalars(select(Documento).where(
                              Documento.estado == EstadoDoc.ACTIVO, Documento.tipo_documental.is_not(None)))]
            familia = self.bib.raiz / coherence.FAMILIA
            datos = ({i: (Path(e.ruta).name, e.propuesta) for i, e in filas.items()}, archivados,
                     self.config.nombre_titular, self.personas.formas(),
                     sorted(d.name for d in familia.iterdir() if d.is_dir()) if familia.is_dir() else [])
            if repr(datos) == self._ultima:
                return
            for i, p in coherence.unificar(*datos).items():
                if p.get("carpeta"):
                    # Se aprovecha la carpeta equivalente que ya exista («identidad», «Identidad»).
                    try:
                        real = self.bib.carpeta(p["carpeta"]).relative_to(self.bib.raiz).as_posix()
                    except ErrorGestor:
                        continue  # nombre que Windows no admite: se queda la propuesta que había
                    if p.get("carpeta_ia") == p["carpeta"]:
                        p["carpeta_ia"] = real
                    p["carpeta"] = real
                if p != filas[i].propuesta:
                    filas[i].propuesta = p
            datos = ({i: (Path(e.ruta).name, e.propuesta) for i, e in filas.items()}, *datos[1:])
            self._ultima = repr(datos)

    def _actualizar_estado(self, s, e: Entrada, documento_id: int | None) -> None:
        if documento_id:
            if e.estado != EstadoEntrada.INCORPORADO and e.propuesta and s.scalar(select(Operacion.id).where(
                    Operacion.documento_id == documento_id, Operacion.origen == e.ruta,
                    Operacion.motivo.startswith(APROBADO))):
                # El programa se cerró entre la copia aprobada y sus metadatos: se completan ahora.
                self._guardar_metadatos(s, documento_id, e.propuesta)
            e.estado = EstadoEntrada.INCORPORADO
            return
        if e.estado == EstadoEntrada.INCORPORADO:
            e.estado = EstadoEntrada.ANALIZADO if e.propuesta else EstadoEntrada.NUEVO
        if e.estado == EstadoEntrada.NUEVO and not e.propuesta:
            previo = s.get(Analisis, e.sha256)
            if previo:
                e.propuesta, e.estado = dict(previo.datos), EstadoEntrada.ANALIZADO

    def _vigente(self, entrada_id: int) -> Entrada:
        """La entrada, tras comprobar que el archivo es el mismo que vio el usuario."""
        with self.bd.sesion() as s:
            e = s.get(Entrada, entrada_id)
        try:
            if e is None:
                raise FileNotFoundError
            info = Path(e.ruta).stat()
        except OSError as error:
            raise ErrorOperacion("El archivo ya no está en la carpeta de origen.") from error
        if (info.st_size, info.st_mtime_ns) != (e.tamano, e.mtime_ns):
            raise ErrorOperacion("El archivo ha cambiado. Actualiza la bandeja y vuelve a revisarlo.")
        return e

    # --- texto y privacidad -----------------------------------------------------------
    def texto(self, e: Entrada) -> TextoExtraido:
        with self.bd.sesion() as s:
            guardado = s.get(TextoExtraido, e.sha256)
        if guardado and guardado.metodo != "OCR":  # las de versiones anteriores no probaban a girar la página
            return guardado
        lectura = document_reader.leer(Path(e.ruta))
        with self.bd.sesion() as s:
            return s.merge(TextoExtraido(sha256=e.sha256, texto=lectura.texto, metodo=lectura.metodo,
                                         aviso=lectura.aviso))

    def termino_excluido(self, e: Entrada, texto: str) -> str | None:
        """Término de la lista de exclusión que aparece en la ruta o en el contenido."""
        try:
            ruta = str(Path(e.ruta).relative_to(self.config.carpeta_origen))
        except ValueError:
            ruta = Path(e.ruta).name
        donde = f" {normalizar(ruta)} {normalizar(texto)} "
        return self._termino(donde)

    def _termino(self, donde: str) -> str | None:
        for termino in self.config.ia_exclusiones.splitlines():
            if normalizar(termino) and f" {normalizar(termino)} " in donde:
                return termino.strip()
        return None

    def no_enviar(self, doc: Documento, texto: str) -> bool:
        """Si un documento de la biblioteca no debe salir hacia la IA: lo excluyó el usuario o contiene un término prohibido."""
        with self.bd.sesion() as s:
            if s.get(Descarte, NO_IA + doc.sha256):
                return True
        ficha = " ".join(filter(None, (doc.ruta, doc.tipo_documental, doc.organismo, doc.asunto, doc.resumen)))
        return self._termino(f" {normalizar(ficha)} {normalizar(texto)} ") is not None

    def mensaje(self, e: Entrada, texto: str) -> tuple[str, bool]:
        """Exactamente lo que se envía, además de las instrucciones fijas."""
        with self.bd.sesion() as s:
            correcciones = [tuple(f) for f in s.execute(
                select(Decision.tipo_documental, Decision.organismo, Decision.carpeta_final)
                .where(Decision.carpeta_propuesta != Decision.carpeta_final).order_by(Decision.id.desc()).limit(20))]
        recortado, omitido = classifier.recortar(texto, self.config.ia_max_caracteres)
        return classifier.componer_mensaje(Path(e.ruta).name, recortado, self.bib.carpetas(), correcciones), omitido

    def previsualizar_envio(self, entrada_id: int) -> str:
        e = self._vigente(entrada_id)
        lectura = self.texto(e)
        termino = self.termino_excluido(e, lectura.texto)
        if termino or e.estado == EstadoEntrada.EXCLUIDO:
            return f"Este documento NO se enviará: está excluido{f' por el término «{termino}»' if termino else ''}."
        mensaje, _ = self.mensaje(e, lectura.texto)
        return f"{mensaje}\n\n--- INSTRUCCIONES FIJAS ---\n{classifier.INSTRUCCIONES}"

    # --- análisis ---------------------------------------------------------------------
    def analizar(self, ids: list[int], progreso: Callable[[int, str], None] = lambda n, t: None,
                 cancelado: Callable[[], bool] = lambda: False, repetir: bool = False) -> ResultadoLote:
        """Analiza en paralelo con límite. Al cancelar o fallar, lo ya hecho se conserva."""
        proveedor = self.ia.proveedor()
        resultado, parar = ResultadoLote(), Event()

        def una(entrada_id: int) -> int | None:
            if parar.is_set() or cancelado():
                return None
            return self._analizar(entrada_id, proveedor, repetir)

        with ThreadPoolExecutor(max(1, min(8, self.config.ia_simultaneas))) as hilos:
            tareas = {hilos.submit(una, i): i for i in ids}
            for n, tarea in enumerate(as_completed(tareas), 1):
                progreso(n, f"Analizados {n} de {len(ids)}")
                try:
                    if tarea.result() is not None:
                        resultado.correctas.append(tareas[tarea])
                except (ErrorGestor, OSError) as error:
                    detener = isinstance(error, ErrorIA) and error.detener
                    if not detener:
                        resultado.errores.append(self._marcar_error(tareas[tarea], str(error)))
                    elif not parar.is_set():  # el documento no tiene la culpa: sigue pendiente
                        parar.set()
                        resultado.errores.insert(0, f"Análisis detenido: {error}")
        self._unificar()
        return resultado

    def _marcar_error(self, entrada_id: int, mensaje: str) -> str:
        with self.bd.sesion() as s:
            e = s.get(Entrada, entrada_id)
            if e is None:
                return mensaje
            if "confianza" not in (e.propuesta or {}):
                e.estado = EstadoEntrada.ERROR
            e.aviso = mensaje
            return f"{Path(e.ruta).name}: {mensaje}"

    def _analizar(self, entrada_id: int, proveedor, repetir: bool) -> int:
        e = self._vigente(entrada_id)
        if e.estado in (EstadoEntrada.EXCLUIDO, EstadoEntrada.INCORPORADO):
            raise ErrorOperacion("Está excluido del análisis o ya está en la biblioteca.")
        with self.bd.sesion() as s:
            previo = s.get(Analisis, e.sha256)
        aviso = ""
        if previo and not repetir:
            propuesta = dict(previo.datos)
        else:
            lectura = self.texto(e)
            termino = self.termino_excluido(e, lectura.texto)
            if termino:
                with self.bd.sesion() as s:
                    fila = s.get(Entrada, entrada_id)
                    fila.estado, fila.aviso = EstadoEntrada.EXCLUIDO, f"No enviado: contiene «{termino}»."
                return entrada_id
            if not lectura.texto.strip():
                raise ErrorOperacion("No se ha encontrado texto que analizar. Clasifícalo a mano.")
            mensaje, omitido = self.mensaje(e, lectura.texto)
            r = self.ia.consultar(proveedor, e.sha256, classifier.INSTRUCCIONES, mensaje, classifier.ESQUEMA)
            propuesta = classifier.validar(r.datos, self.bib)
            aviso = " ".join(filter(None, (lectura.aviso, "Texto obtenido por OCR: revisa los datos."
                                           if lectura.metodo == OCR else "",
                                           "Solo se ha enviado el principio y el final del texto." if omitido else "")))
        with self._propuestas, self.bd.sesion() as s:
            if not previo or repetir:
                s.merge(Analisis(sha256=e.sha256, proveedor=self.config.ia_proveedor, modelo=proveedor.modelo,
                                 datos=propuesta))
            fila = s.get(Entrada, entrada_id)
            if fila and fila.sha256 == e.sha256:
                escrito = {} if repetir else fila.propuesta or {}
                propios = sorted(coherence.manuales(escrito))  # lo que ya había escrito el usuario prevalece
                if propios:
                    propuesta = {**propuesta, **{c: escrito[c] for c in propios}, "manual": propios}
                fila.propuesta, fila.estado, fila.aviso = propuesta, EstadoEntrada.ANALIZADO, aviso
        return entrada_id

    # --- decisiones -------------------------------------------------------------------
    def modificar(self, ids: list[int], cambios: dict) -> dict[int, Entrada]:
        """Correcciones del usuario sobre la propuesta (o una propuesta manual). Devuelve todas las entradas,
        porque el cambio puede afectar a otras parecidas."""
        cambios = dict(cambios)
        if cambios.get("carpeta"):
            cambios["carpeta"] = self.bib.carpeta(cambios["carpeta"]).relative_to(self.bib.raiz).as_posix()
        if cambios.get("fecha_documento"):
            fecha = classifier.validar_fecha(cambios["fecha_documento"])
            if not fecha:
                raise ErrorGestor("La fecha del documento no es válida.")
            cambios["fecha_documento"] = fecha
        with self._propuestas:
            with self.bd.sesion() as s:
                for e in s.scalars(select(Entrada).where(Entrada.id.in_(ids))):
                    e.propuesta = self._corregir(Path(e.ruta).name, e.propuesta or {}, cambios)
            self._unificar()
            with self.bd.sesion() as s:
                return {e.id: e for e in s.scalars(select(Entrada))}

    @staticmethod
    def _corregir(archivo: str, p: dict, cambios: dict) -> dict:
        p, propios = dict(p), coherence.manuales(p)
        for campo, valor in cambios.items():
            if campo == "nombre":
                if not valor:  # vacío: vuelve el nombre automático
                    p.pop("nombre", None)
                    propios.discard("nombre")
                    continue
                valor = coherence.nombre_usuario(valor, archivo)
                if valor == coherence.nombre_final(archivo, p):
                    continue
            if (valor or None) != (p.get(campo) or None):
                p[campo] = valor
                propios.add(campo)
                if campo == "fecha_documento":
                    p["fecha_dudosa"] = False
        p["manual"] = sorted(propios)
        return p

    def marcar(self, ids: list[int], estado: str) -> None:
        """Posponer, rechazar, excluir de la IA o devolver a pendientes (NUEVO)."""
        with self.bd.sesion() as s:
            for e in s.scalars(select(Entrada).where(Entrada.id.in_(ids), Entrada.estado != EstadoEntrada.INCORPORADO)):
                if estado == EstadoEntrada.NUEVO and e.propuesta and "confianza" in e.propuesta:
                    e.estado = EstadoEntrada.ANALIZADO
                else:
                    e.estado = estado
                e.aviso = ""
                # La exclusión acompaña al contenido, también cuando ya esté en la biblioteca.
                if estado == EstadoEntrada.EXCLUIDO:
                    s.merge(Descarte(clave=NO_IA + e.sha256))
                elif estado == EstadoEntrada.NUEVO and (previa := s.get(Descarte, NO_IA + e.sha256)):
                    s.delete(previa)

    def aprobar(self, ids: list[int], copiar: bool = True,
                progreso: Callable[[int, str], None] = lambda n, t: None) -> ResultadoLote:
        tipo = TipoOp.COPIA if copiar else TipoOp.INCORPORACION
        nombres = {}

        def accion(entrada_id: int, lote: int) -> int:
            e = self._vigente(entrada_id)
            nombres[entrada_id] = Path(e.ruta).name
            p = e.propuesta or {}
            if not p.get("carpeta"):
                raise ErrorOperacion("falta elegir la carpeta de destino.")
            with self.bd.sesion() as s:
                if s.scalar(select(Documento.id).where(Documento.sha256 == e.sha256,
                                                       Documento.estado == EstadoDoc.ACTIVO)):
                    raise ErrorOperacion("ya hay un documento idéntico en la biblioteca.")
            origen = Path(e.ruta)
            nombre = coherence.nombre_final(origen.name, p)
            motivo = APROBADO + (f". IA ({p['confianza']}): {p['motivo']}" if p.get("motivo") else "")
            op_id = self.tx.ejecutar(tipo, origen, nombre_libre(self.bib.carpeta(p["carpeta"]) / nombre),
                                     lote_id=lote, motivo=motivo, sha_esperado=e.sha256)
            with self.bd.sesion() as s:
                self._guardar_metadatos(s, s.get(Operacion, op_id).documento_id, p)
                if p.get("carpeta_ia"):
                    s.add(Decision(tipo_documental=p.get("tipo_documental"), organismo=p.get("organismo"),
                                   carpeta_propuesta=p["carpeta_ia"], carpeta_final=p["carpeta"]))
                s.get(Entrada, entrada_id).estado = EstadoEntrada.INCORPORADO
            return op_id
        r = self.organizador._lote(f"Aprobar {len(ids)} documentos", ids, accion, progreso)
        r.errores = [self._con_nombre(e, nombres) for e in r.errores]
        return r

    @staticmethod
    def _con_nombre(error: str, nombres: dict[int, str]) -> str:
        prefijo, _, resto = error.partition(": ")
        return f"{nombres.get(int(prefijo.rsplit(' ', 1)[-1]), prefijo)}: {resto}"

    def _guardar_metadatos(self, s, documento_id: int, p: dict) -> None:
        doc = s.get(Documento, documento_id)
        for campo in ("tipo_documental", "organismo", "asunto", "resumen"):
            if p.get(campo) and not getattr(doc, campo):
                setattr(doc, campo, p[campo])
        if p.get("fecha_documento") and not doc.fecha_documento:
            doc.fecha_documento = date.fromisoformat(p["fecha_documento"])
        if p.get("personas") and not s.scalar(select(DocumentoPersona.persona_id).where(
                DocumentoPersona.documento_id == documento_id)):
            self.personas.vincular(s, documento_id, p["personas"])

    def confianza_alta(self) -> list[Entrada]:
        with self.bd.sesion() as s:
            return [e for e in s.scalars(select(Entrada).where(Entrada.estado == EstadoEntrada.ANALIZADO))
                    if e.propuesta and e.propuesta.get("confianza") == "alta" and e.propuesta.get("carpeta") != PENDIENTE
                    and not e.propuesta.get("fecha_dudosa") and not e.propuesta.get("revisar")]

    # --- datos de lo ya aprobado ------------------------------------------------------
    def datos_documento(self, documento_id: int) -> dict:
        doc = self.organizador.documento(documento_id)
        with self.bd.sesion() as s:
            personas = [{"nombre": n, "rol": r} for n, r in s.execute(
                select(Persona.nombre, DocumentoPersona.rol).join(Persona, Persona.id == DocumentoPersona.persona_id)
                .where(DocumentoPersona.documento_id == documento_id).order_by(DocumentoPersona.rol.desc(), Persona.nombre))]
        return {**{c: getattr(doc, c) or "" for c in CAMPOS_DATOS}, "personas": personas,
                "fecha_documento": doc.fecha_documento.isoformat() if doc.fecha_documento else None}

    def editar_documento(self, documento_id: int, datos: dict) -> bool:
        """Corrige los datos de un documento de la biblioteca y lo anota en el historial. El archivo no se toca."""
        fecha = classifier.validar_fecha(datos["fecha_documento"]) if datos.get("fecha_documento") else None
        if datos.get("fecha_documento") and not fecha:
            raise ErrorGestor("La fecha del documento no es válida.")
        antes = self.datos_documento(documento_id)
        cambiados = [f"{etiqueta} (antes «{antes[c] or 'vacío'}»)" for c, etiqueta in CAMPOS_DATOS.items()
                     if datos[c].strip() != antes[c]]
        if fecha != antes["fecha_documento"]:
            cambiados.append(f"fecha (antes «{antes['fecha_documento'] or 'vacía'}»)")
        otras = datos["personas"] != antes["personas"]
        if otras:
            nombres = ", ".join(f"{p['nombre']} ({p['rol']})" for p in antes["personas"])
            cambiados.append(f"personas (antes «{nombres or 'ninguna'}»)")
        if not cambiados:
            return False
        with self.tx.candado, self.bd.sesion() as s:
            doc = s.get(Documento, documento_id)
            for campo in CAMPOS_DATOS:
                setattr(doc, campo, datos[campo].strip() or None)
            doc.fecha_documento = date.fromisoformat(fecha) if fecha else None
            flag_modified(doc, "actualizado")  # esa fecha es la del archivo: sirve para detectar cambios externos
            if otras:
                self.personas.reemplazar(s, documento_id, datos["personas"])
            s.add(Operacion(tipo=TipoOp.EDICION, estado=EstadoOp.COMPLETADA, documento_id=doc.id, origen=doc.ruta,
                            destino=doc.ruta, sha256=doc.sha256, tamano=doc.tamano, finalizada=ahora(),
                            motivo=f"Datos corregidos: {'; '.join(cambiados)}", resultado="Solo datos"))
        return True
