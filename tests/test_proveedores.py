"""Los SDK oficiales contra un servidor local que imita cada API. Nunca se sale a Internet."""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib import import_module

import pytest

from gestor_documental.ai.ai_manager import PROVEEDORES, crear_proveedor
from gestor_documental.ai.ai_provider import ErrorIA
from gestor_documental.ai.classifier import ESQUEMA

DATOS = {"hola": "mundo"}


def exito(proveedor, texto=json.dumps(DATOS), fin=None):
    if proveedor == "anthropic":
        return {"id": "m", "type": "message", "role": "assistant", "model": "x", "stop_sequence": None,
                "content": [{"type": "text", "text": texto}] if texto else [], "stop_reason": fin or "end_turn",
                "usage": {"input_tokens": 100, "output_tokens": 20}}
    if proveedor == "openai":
        parte = {"type": "refusal", "refusal": "no"} if fin == "refusal" else {
            "type": "output_text", "text": texto, "annotations": []}
        return {"id": "r", "object": "response", "created_at": 1, "model": "x", "error": None,
                "status": "incomplete" if fin == "incomplete" else "completed",
                "incomplete_details": {"reason": "max_output_tokens"} if fin == "incomplete" else None,
                "output": [{"type": "message", "id": "m", "role": "assistant", "status": "completed", "content": [parte]}],
                "usage": {"input_tokens": 100, "output_tokens": 20, "total_tokens": 120,
                          "input_tokens_details": {"cached_tokens": 0}, "output_tokens_details": {"reasoning_tokens": 0}},
                "parallel_tool_calls": True, "tool_choice": "auto", "tools": []}
    return {"candidates": [{"content": {"role": "model", "parts": [{"text": texto}]}, "finishReason": fin or "STOP"}],
            "usageMetadata": {"promptTokenCount": 100, "candidatesTokenCount": 15, "thoughtsTokenCount": 5}}


@pytest.fixture
def servidor(monkeypatch):
    for variable in ("ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_BASE_URL", "GOOGLE_API_KEY", "GEMINI_API_KEY"):
        monkeypatch.delenv(variable, raising=False)

    class Manejador(BaseHTTPRequestHandler):
        def do_POST(self):
            cuerpo = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            s.peticiones.append((self.path, dict(self.headers.items()), cuerpo))
            codigo, datos = s.respuestas.pop(0) if len(s.respuestas) > 1 else s.respuestas[0]
            contenido = json.dumps(datos).encode()
            self.send_response(codigo)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(contenido)))
            self.send_header("retry-after", "0")
            self.end_headers()
            self.wfile.write(contenido)

        def log_message(self, *a):
            pass
    s = ThreadingHTTPServer(("127.0.0.1", 0), Manejador)
    s.peticiones, s.respuestas = [], []
    s.url = f"http://127.0.0.1:{s.server_port}"
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield s
    s.shutdown()
    s.server_close()


def nuevo(servidor, proveedor):
    return crear_proveedor(proveedor, "clave-falsa", next(iter(PROVEEDORES[proveedor].modelos)), servidor.url)


@pytest.mark.parametrize("proveedor", list(PROVEEDORES))
def test_solicitud_y_respuesta(servidor, proveedor):
    servidor.respuestas = [(200, exito(proveedor))]
    r = nuevo(servidor, proveedor).completar("INSTRUCCIONES", "MENSAJE", ESQUEMA)
    assert r.datos == DATOS and (r.uso.entrada, r.uso.salida) == (100, 20)
    ruta, cabeceras, cuerpo = servidor.peticiones[0]
    if proveedor == "anthropic":
        assert ruta == "/v1/messages" and cuerpo["system"] == "INSTRUCCIONES"
        assert cuerpo["output_config"] == {"format": {"type": "json_schema", "schema": ESQUEMA}, "effort": "low"}
        assert "thinking" not in cuerpo and "temperature" not in cuerpo
    elif proveedor == "openai":
        assert ruta == "/responses" and cuerpo["store"] is False and cuerpo["instructions"] == "INSTRUCCIONES"
        assert cuerpo["text"]["format"]["strict"] is True and cuerpo["text"]["format"]["schema"] == ESQUEMA
    else:
        config = cuerpo["generationConfig"]
        assert ruta.endswith("gemini-3.8-flash:generateContent") and config["responseMimeType"] == "application/json"
        assert config["responseJsonSchema"] == ESQUEMA
        assert cuerpo["systemInstruction"]["parts"][0]["text"] == "INSTRUCCIONES"
    assert "clave-falsa" not in ruta and "clave-falsa" in str(cabeceras)


@pytest.mark.parametrize("proveedor,fin", [
    ("anthropic", "refusal"), ("anthropic", "max_tokens"), ("anthropic", "schema_enforcement_failed"),
    ("openai", "refusal"), ("openai", "incomplete"), ("gemini", "SAFETY"), ("gemini", "MAX_TOKENS")])
def test_respuestas_sin_resultado_se_cobran_y_no_se_usan(servidor, proveedor, fin):
    servidor.respuestas = [(200, exito(proveedor, fin=fin))]
    with pytest.raises(ErrorIA) as e:
        nuevo(servidor, proveedor).completar("i", "m", ESQUEMA)
    assert e.value.uso.entrada == 100 and not e.value.detener


@pytest.mark.parametrize("proveedor", list(PROVEEDORES))
def test_json_roto_clave_mala_y_sin_conexion(servidor, proveedor, monkeypatch):
    modulo = import_module(f"gestor_documental.ai.{proveedor}_provider")
    monkeypatch.setattr(modulo, "REINTENTOS", 0)
    servidor.respuestas = [(200, exito(proveedor, texto='{"a": '))]
    with pytest.raises(ErrorIA, match="interpretar"):
        nuevo(servidor, proveedor).completar("i", "m", ESQUEMA)
    error = {"error": {"code": 400, "message": "API key not valid. SECRETO", "status": "INVALID_ARGUMENT"}}
    servidor.respuestas = [(400 if proveedor == "gemini" else 401, error)]
    with pytest.raises(ErrorIA, match="clave") as e:
        nuevo(servidor, proveedor).completar("i", "m", ESQUEMA)
    assert e.value.detener and "SECRETO" not in str(e.value)
    servidor.url = "http://127.0.0.1:9"
    with pytest.raises(ErrorIA, match="conexión") as e:
        nuevo(servidor, proveedor).completar("i", "m", ESQUEMA)
    assert e.value.detener


@pytest.mark.parametrize("proveedor", list(PROVEEDORES))
def test_reintenta_un_fallo_pasajero(servidor, proveedor):
    servidor.respuestas = [(503, {"error": {"code": 503, "message": "x", "status": "UNAVAILABLE"}}),
                           (200, exito(proveedor))]
    assert nuevo(servidor, proveedor).completar("i", "m", ESQUEMA).datos == DATOS
    assert len(servidor.peticiones) == 2
