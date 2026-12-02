# VERSIÓN: 1.0.0
# CAMBIOS: 1.0.0: fichero nuevo (T-683): `live_fetch` reintenta con espera creciente ante cortes de conexión del geoserver del INE.
# ANTERIOR: ninguna (fichero nuevo)
"""T-683: un servidor local que corta la conexión sin responder (como el geoserver del INE desde los runners) y luego sirve."""
import socket
import threading
import unittest

from herramientas import adquirir_fuentes_oficiales as a


class _Servidor:
    """Cierra sin responder las primeras `cortes` conexiones y después responde 200 con `cuerpo`."""

    def __init__(self, cortes: int, cuerpo: bytes = b'{"features": []}'):
        self.cortes, self.cuerpo, self.conexiones = cortes, cuerpo, 0
        self.sock = socket.socket()
        self.sock.bind(("127.0.0.1", 0))
        self.sock.listen(8)
        self.url = f"http://127.0.0.1:{self.sock.getsockname()[1]}/items"
        self.hilo = threading.Thread(target=self._servir, daemon=True)
        self.hilo.start()

    def _servir(self):
        while True:
            try:
                conn, _ = self.sock.accept()
            except OSError:
                return
            self.conexiones += 1
            conn.recv(4096)
            if self.conexiones > self.cortes:
                conn.sendall(b"HTTP/1.1 200 OK\r\nContent-Length: %d\r\nConnection: close\r\n\r\n" % len(self.cuerpo) + self.cuerpo)
            conn.close()

    def cerrar(self):
        self.sock.close()


class ReintentosIne(unittest.TestCase):
    def _probar(self, cortes, **kw):
        srv = _Servidor(cortes)
        self.addCleanup(srv.cerrar)
        esperas: list = []
        try:
            return srv, esperas, a.live_fetch(srv.url, sleep=esperas.append, **kw)
        except RuntimeError as exc:
            return srv, esperas, exc

    def test_sin_cortes_no_espera(self):
        srv, esperas, cuerpo = self._probar(0)
        self.assertEqual(cuerpo, b'{"features": []}')
        self.assertEqual((esperas, srv.conexiones), ([], 1))

    def test_se_recupera_tras_cinco_cortes_con_espera_creciente(self):
        srv, esperas, cuerpo = self._probar(5)
        self.assertEqual(cuerpo, b'{"features": []}')
        self.assertEqual(esperas, [5, 10, 20, 40, 60])
        self.assertEqual(srv.conexiones, 6)

    def test_agota_los_intentos_y_dice_la_causa(self):
        srv, esperas, exc = self._probar(99)
        self.assertIsInstance(exc, RuntimeError)
        self.assertIn("No se pudo descargar la fuente oficial", str(exc))
        self.assertEqual((srv.conexiones, len(esperas)), (6, 5))

    def test_las_esperas_nunca_bajan(self):
        self.assertEqual(list(a.ESPERAS_REINTENTO), sorted(a.ESPERAS_REINTENTO))


if __name__ == "__main__":
    unittest.main()
