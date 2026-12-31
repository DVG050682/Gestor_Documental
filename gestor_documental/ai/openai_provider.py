from __future__ import annotations

import openai

from .ai_provider import (AGOTADO, ESPERA, MAX_TOKENS, REINTENTOS, SIN_CONEXION, ErrorIA, ProveedorIA, Respuesta,
                          Uso, error_http, interpretar)


class ProveedorOpenAI(ProveedorIA):
    def __init__(self, clave: str, modelo: str, base_url: str | None = None):
        super().__init__(clave, modelo)
        self.cliente = openai.OpenAI(api_key=clave, base_url=base_url or "https://api.openai.com/v1",
                                     timeout=ESPERA, max_retries=REINTENTOS)

    def completar(self, instrucciones: str, mensaje: str, esquema: dict) -> Respuesta:
        try:
            r = self.cliente.responses.create(
                model=self.modelo, instructions=instrucciones, input=mensaje, max_output_tokens=MAX_TOKENS,
                store=False,  # que el proveedor no conserve la respuesta para consultarla después
                text={"format": {"type": "json_schema", "name": "clasificacion", "schema": esquema, "strict": True}})
        except openai.APIStatusError as e:
            raise error_http(e.status_code) from e
        except openai.APITimeoutError as e:
            raise ErrorIA(AGOTADO, cobro_incierto=True) from e
        except openai.APIConnectionError as e:
            raise ErrorIA(SIN_CONEXION, detener=True) from e
        uso = Uso(r.usage.input_tokens, r.usage.output_tokens) if r.usage else Uso()
        if any(c.type == "refusal" for m in r.output if m.type == "message" for c in m.content):
            raise ErrorIA("La IA ha declinado responder sobre este contenido.", uso=uso)
        if r.status != "completed":
            raise ErrorIA("La respuesta de la IA ha quedado incompleta.", uso=uso)
        return interpretar(r.output_text, uso)

    def modelos(self) -> list[str]:
        try:
            return sorted(m.id for m in self.cliente.models.list() if m.id.startswith("gpt-"))
        except openai.APIStatusError as e:
            raise error_http(e.status_code) from e
        except openai.APIConnectionError as e:
            raise ErrorIA(SIN_CONEXION, detener=True) from e
