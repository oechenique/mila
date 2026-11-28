"""Errores de las tools. El mensaje de cada uno es seguro para mostrarle al usuario:
nunca lleva detalles de la base, tablas ni rutas."""


class ErrorTool(Exception):
    """Base de los errores de las tools."""

    mensaje = "No pude hacer esa consulta."

    def __init__(self, mensaje: str | None = None) -> None:
        super().__init__(mensaje or self.mensaje)


class ParametroInvalido(ErrorTool):
    """El parámetro que llegó no sirve. El mensaje dice qué corregir."""

    mensaje = "El dato que me pasaste no sirve para esta consulta."


class ErrorConsulta(ErrorTool):
    """Falló la lectura de los datos. El detalle queda afuera a propósito."""

    mensaje = "No pude leer tus ventas en este momento. Probá de nuevo en un rato."
