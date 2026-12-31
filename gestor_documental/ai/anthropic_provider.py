from __future__ import annotations

import anthropic

from .ai_provider import (AGOTADO, ESPERA, MAX_TOKENS, REINTENTOS, SIN_CONEXION, ErrorIA, ProveedorIA, Respuesta,
                          Uso, error_http, interpretar)

# Modelos anteriores que no admiten el parámetro de esfuerzo.
SIN_ESFUERZO = ("claude-3", "claude-haiku-4", "claude-sonnet-4-5", "claude-opus-4-1")


class ProveedorAnthropic(ProveedorIA):
    def __init__(self, clave: str, modelo: str, base_url: str | None = None):
        super().__init__(clave, modelo)
        self.cliente = anthropic.Anthropic(api_key=clave, base_url=base_url or "https://api.anthropic.com",
                                           timeout=ESPERA, max_retries=REINTENTOS)

    def completar(self, instrucciones: str, mensaje: str, esquema: dict) -> Respuesta:
        salida: dict = {"format": {"type": "json_schema", "schema": esquema}}
        if not self.modelo.startswith(SIN_ESFUERZO):
            salida["effort"] = "low"  # clasificar no necesita razonamiento largo
        try:
            r = self.cliente.messages.create(model=self.modelo, max_tokens=MAX_TOKENS, system=instrucciones,
                                             messages=[{"role": "user", "content": mensaje}], output_config=salida)
        except anthropic.APIStatusError as e:
            raise error_http(e.status_code) from e
        except anthropic.APITimeoutError as e:
            raise ErrorIA(AGOTADO, cobro_incierto=True) from e
        except anthropic.APIConnectionError as e:
            raise ErrorIA(SIN_CONEXION, detener=True) from e
        uso = Uso(r.usage.input_tokens, r.usage.output_tokens)
        if r.stop_reason == "refusal":
            raise ErrorIA("La IA ha declinado responder sobre este contenido.", uso=uso)
        if r.stop_reason != "end_turn":
            raise ErrorIA(f"La respuesta de la IA ha quedado incompleta ({r.stop_reason}).", uso=uso)
        return interpretar(next((b.text for b in reversed(r.content) if b.type == "text"), ""), uso)

    def modelos(self) -> list[str]:
        try:
            return [m.id for m in self.cliente.models.list()]
        except anthropic.APIStatusError as e:
            raise error_http(e.status_code) from e
        except anthropic.APIConnectionError as e:
            raise ErrorIA(SIN_CONEXION, detener=True) from e
