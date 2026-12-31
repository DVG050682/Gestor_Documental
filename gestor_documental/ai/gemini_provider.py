from __future__ import annotations

import httpx
import httpx2
from google import genai
from google.genai import errors, types

from .ai_provider import (AGOTADO, ESPERA, MAX_TOKENS, REINTENTOS, SIN_CONEXION, ErrorIA, ProveedorIA, Respuesta,
                          Uso, error_http, interpretar)

# Según lo que haya instalado, el SDK de Google usa una u otra biblioteca de red.
FALLOS_RED = (httpx.TransportError, httpx2.TransportError)
ESPERA_AGOTADA = (httpx.TimeoutException, httpx2.TimeoutException)


class ProveedorGemini(ProveedorIA):
    def __init__(self, clave: str, modelo: str, base_url: str | None = None):
        super().__init__(clave, modelo)
        self.cliente = genai.Client(api_key=clave, vertexai=False, http_options=types.HttpOptions(
            base_url=base_url or "https://generativelanguage.googleapis.com", timeout=int(ESPERA * 1000),
            retry_options=types.HttpRetryOptions(attempts=REINTENTOS + 1)))

    def completar(self, instrucciones: str, mensaje: str, esquema: dict) -> Respuesta:
        try:
            r = self.cliente.models.generate_content(
                model=self.modelo, contents=mensaje, config=types.GenerateContentConfig(
                    system_instruction=instrucciones, max_output_tokens=MAX_TOKENS,
                    response_mime_type="application/json", response_json_schema=esquema))
        except errors.APIError as e:
            raise self._error(e) from e
        except ESPERA_AGOTADA as e:
            raise ErrorIA(AGOTADO, cobro_incierto=True) from e
        except FALLOS_RED as e:
            raise ErrorIA(SIN_CONEXION, detener=True) from e
        u = r.usage_metadata
        uso = Uso(u.prompt_token_count or 0, (u.candidates_token_count or 0) + (u.thoughts_token_count or 0)
                  ) if u else Uso()
        if not r.candidates:
            raise ErrorIA("La IA ha declinado responder sobre este contenido.", uso=uso)
        motivo = r.candidates[0].finish_reason
        if motivo != types.FinishReason.STOP:
            raise ErrorIA(f"La IA no ha completado la respuesta ({motivo.name if motivo else 'sin motivo'}).", uso=uso)
        return interpretar(r.text or "", uso)

    @staticmethod
    def _error(e: errors.APIError) -> ErrorIA:
        # Google responde 400, no 401, a una clave incorrecta.
        return error_http(401 if e.code == 400 and "API key" in (e.message or "") else e.code)

    def modelos(self) -> list[str]:
        try:
            return sorted(m.name.removeprefix("models/") for m in self.cliente.models.list()
                          if "generateContent" in (m.supported_actions or []))
        except errors.APIError as e:
            raise self._error(e) from e
        except FALLOS_RED as e:
            raise ErrorIA(SIN_CONEXION, detener=True) from e
