"""PROYECTO: Diputado de Distrito
AYUDANTE DE PRUEBAS: la suite no sale a la red (auditoría M-A1-13).
VERSIÓN: 1.0.0
FECHA: 2026-12-18
ESTADO: candidato
ANTERIOR: ninguna (fichero nuevo)
MOTIVO: la auditoría vio dos intentos de conexión a `datos.diputadodedistrito.es` y `contador.diputadodedistrito.es` durante un lote de pruebas
  (rechazados por el proxy con 403) y ningún mecanismo que impida que un test salga a la red. Una prueba que necesita la red no es
  reproducible por terceros ni en la imagen de CI (sin red de datos, sin R2).
QUÉ HACE: `instalar()` sustituye `socket.socket.connect` y `connect_ex` por versiones que lanzan `RedBloqueada` (un `OSError`, así que el
  código bajo prueba que ya trata un corte de red lo trata igual) cuando el destino NO es loopback (127.0.0.0/8, ::1, `localhost`, 0.0.0.0) ni
  un socket de dominio Unix. Los servidores locales de los tests (`http.server`, `socket` en 127.0.0.1) siguen funcionando.
  `create_connection`, `urllib`, `http.client` y `ssl` pasan por `socket.socket.connect`, así que quedan cubiertos.
MARCA EXPLÍCITA (la lista de usos solo puede encoger; la vigila `tests.test_sin_red_en_suite`):
  - `@permite_red("motivo legible")` sobre un test, un método o una clase de tests: el bloqueo se levanta mientras se ejecuta.
  - `with con_red("motivo legible"):` para un tramo.
  - `DDD_PRUEBAS_CON_RED=1` en el entorno: ensayo manual con red (nunca en la CI).
ACTIVACIÓN: `tests.test_sin_red_en_suite` llama a `instalar()` al importarse. `motor/herramientas/repartir_tests.py` importa TODOS los módulos de
  prueba en cada grupo de la CI antes de ejecutar el suyo, así que el bloqueo rige en toda la suite repartida sin tocar cómo la CI lanza los
  tests (ni sitecustomize ni ganchos de unittest). Con `python -m unittest tests.test_x` suelto solo rige si importas este ayudante.
LÍMITE DECLARADO: solo cubre el proceso de Python. Los scripts de Node/Chromium (`pruebas/tests/*.js`) son otro proceso: los vigila el
  trinquete con una lista de excepciones (`tests.test_sin_red_en_suite.JS_SIN_FILTRO_DE_RED`).
"""
from __future__ import annotations

import contextlib
import functools
import ipaddress
import os
import socket

ENV_PERMITIR = "DDD_PRUEBAS_CON_RED"
NOMBRES_LOCALES = frozenset({"localhost", "ip6-localhost", "ip6-loopback", ""})


class RedBloqueada(OSError):
    """Un test intentó conectar con un host que no es loopback sin marca explícita."""


def es_local(direccion) -> bool:
    """True si `direccion` (como la recibe `socket.connect`) es un socket Unix o un destino loopback."""
    if isinstance(direccion, (str, bytes)):  # AF_UNIX (ruta o espacio abstracto)
        return True
    if not isinstance(direccion, tuple) or not direccion:
        return False
    host = direccion[0]
    if isinstance(host, bytes):
        host = host.decode("ascii", "replace")
    if not isinstance(host, str):
        return False
    if host.lower() in NOMBRES_LOCALES:
        return True
    try:
        ip = ipaddress.ip_address(host.split("%", 1)[0])  # «%» = ámbito IPv6
    except ValueError:
        return False  # un nombre que no es localhost: se resolvería por red
    mapeada = getattr(ip, "ipv4_mapped", None)
    ip = mapeada or ip
    return ip.is_loopback or ip.is_unspecified


_originales: dict[str, object] = {}
_marcados = 0  # tests que ahora mismo llevan marca de red (el bloqueo está levantado)


def activo() -> bool:
    return bool(_originales)


def _vigilar(direccion) -> None:
    if _marcados > 0 or os.environ.get(ENV_PERMITIR) == "1" or es_local(direccion):
        return
    raise RedBloqueada(f"red bloqueada en la suite: connect a {direccion!r}. Usa un servidor local o marca el test con "
                       f"@permite_red('motivo') (pruebas/tests/_sin_red.py); DDD_PRUEBAS_CON_RED=1 solo para ensayos manuales.")


def instalar() -> bool:
    """Activa el bloqueo en este proceso (idempotente). Devuelve True si lo ha activado ahora."""
    if _originales:
        return False
    conectar, conectar_ex = socket.socket.connect, socket.socket.connect_ex

    def connect(self, direccion):
        _vigilar(direccion)
        return conectar(self, direccion)

    def connect_ex(self, direccion):
        _vigilar(direccion)
        return conectar_ex(self, direccion)

    _originales.update(connect=conectar, connect_ex=conectar_ex)
    socket.socket.connect, socket.socket.connect_ex = connect, connect_ex
    return True


def desinstalar() -> None:
    """Restaura `connect`/`connect_ex` (para las pruebas de este ayudante)."""
    if not _originales:
        return
    socket.socket.connect, socket.socket.connect_ex = _originales["connect"], _originales["connect_ex"]
    _originales.clear()


def _exigir_motivo(motivo) -> str:
    if not isinstance(motivo, str) or len(motivo.split()) < 2:
        raise ValueError("la marca de red lleva un motivo legible de al menos dos palabras")
    return motivo


@contextlib.contextmanager
def con_red(motivo: str):
    """Levanta el bloqueo mientras dura el bloque. El motivo queda en el código, a la vista del revisor."""
    global _marcados
    _exigir_motivo(motivo)
    _marcados += 1
    try:
        yield
    finally:
        _marcados -= 1


def permite_red(motivo: str):
    """Decorador de una función, un método o una clase de `unittest.TestCase`: el test puede salir a la red."""
    _exigir_motivo(motivo)

    def marcar(objeto):
        if isinstance(objeto, type):
            ejecutar = objeto.run

            @functools.wraps(ejecutar)
            def run(self, *args, **kwargs):
                with con_red(motivo):
                    return ejecutar(self, *args, **kwargs)

            objeto.run = run
        else:
            funcion = objeto

            @functools.wraps(funcion)
            def objeto(*args, **kwargs):
                with con_red(motivo):
                    return funcion(*args, **kwargs)

        objeto.__permite_red__ = motivo
        return objeto

    return marcar
