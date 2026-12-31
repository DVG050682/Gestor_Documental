"""Errores con mensajes pensados para mostrarse al usuario."""


class ErrorGestor(Exception):
    """Error previsto: su texto puede enseñarse tal cual en la interfaz."""


class ErrorOperacion(ErrorGestor):
    """Una operación sobre archivos no se ha podido realizar."""


class ErrorConfiguracion(ErrorGestor):
    pass


class BibliotecaNoDisponible(ErrorGestor):
    """La carpeta de la biblioteca no está accesible (p. ej. disco desconectado)."""


class Cancelado(ErrorGestor):
    pass
