# VERSIÓN: 1.0.0
# CAMBIOS: 1.0.0: fichero nuevo (T-683): `live_fetch` reintenta con espera creciente ante cortes de conexión, timeout y 5xx del INE; un 4xx no reintenta; tope de tiempo por pieza.
# ANTERIOR: ninguna (fichero nuevo; la revisión de #1236 añadió la política de 4xx/5xx y el tope antes de fusionar)
"""T-683: un servidor local que corta la conexión sin responder (como el geoserver del INE desde los runners) y luego sirve."""
import socket
import threading
import unittest

from herramientas import adquirir_fuentes_oficiales as a


class _Servidor:
    """Cierra sin responder las primeras `cortes` conexiones y después responde 200 con `cuerpo`."""

    def __init__(self, cortes: int, cuerpo: bytes = b'{"features": []}', estado: bytes = b""):
        """`estado`: línea HTTP con la que se responde a las primeras `cortes` conexiones (p. ej. b"503 Service Unavailable"); vacío = cierre sin responder."""
        self.cortes, self.cuerpo, self.conexiones, self.estado = cortes, cuerpo, 0, estado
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
            if self.conexiones <= self.cortes and self.estado:
                conn.sendall(b"HTTP/1.1 " + self.estado + b"\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
            elif self.conexiones > self.cortes:
                conn.sendall(b"HTTP/1.1 200 OK\r\nContent-Length: %d\r\nConnection: close\r\n\r\n" % len(self.cuerpo) + self.cuerpo)
            conn.close()

    def cerrar(self):
        self.sock.close()


class ReintentosIne(unittest.TestCase):
    def _probar(self, cortes, estado=b"", **kw):
        srv = _Servidor(cortes, estado=estado)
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

    def test_un_404_falla_al_momento_sin_esperar(self):
        srv, esperas, exc = self._probar(99, estado=b"404 Not Found")
        self.assertIsInstance(exc, RuntimeError)
        self.assertIn("404", str(exc))
        self.assertEqual((srv.conexiones, esperas), (1, []))

    def test_un_503_se_reintenta_hasta_recuperar(self):
        srv, esperas, cuerpo = self._probar(2, estado=b"503 Service Unavailable")
        self.assertEqual(cuerpo, b'{"features": []}')
        self.assertEqual((srv.conexiones, esperas), (3, [5, 10]))

    def test_el_presupuesto_por_pieza_corta_los_reintentos(self):
        srv = _Servidor(99)
        self.addCleanup(srv.cerrar)
        t = [0.0]
        esperas: list = []

        def dormir(s):
            esperas.append(s)
            t[0] += s

        with self.assertRaises(RuntimeError):
            a.live_fetch(srv.url, sleep=dormir, reloj=lambda: t[0], presupuesto=20)
        self.assertEqual(esperas, [5, 10])  # la tercera espera (20 s) llevaría a 35 s > 20 s
        self.assertEqual(srv.conexiones, 3)

    def test_las_esperas_nunca_bajan(self):
        self.assertEqual(list(a.ESPERAS_REINTENTO), sorted(a.ESPERAS_REINTENTO))


if __name__ == "__main__":
    unittest.main()
