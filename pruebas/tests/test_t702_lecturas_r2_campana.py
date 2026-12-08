"""PROYECTO: Diputado de Distrito
PRUEBA: T-702, las lecturas de R2 del estado de campaña reintentan ante PreconditionFailed.
VERSIÓN: 1.0.1
FECHA: 2026-12-03
ANTERIOR: archivo/legacy/tests/test_t702_lecturas_r2_campana_v1.0.0_20261203.py
CAMBIOS 1.0.1: T-717: los `run` falsos aceptan `timeout` y el argv esperado lleva los timeouts de la CLI (envoltorio `aws_r2`); mismas reglas.
MOTIVO: P00 47056274691 (lote de 15), nac26 cayó en «Cerrar P10 y empezar P20» (job 144082597401): `campana_estado.py empezar`
  leyó campanas/47056274691/pasos/nac12/P10/1.json y el CLI de aws devolvió PreconditionFailed en GetObject (descarga con
  If-Match sobre el ETag; nac12 reescribió el objeto entre la consulta y la descarga).
QUÉ HACE: un R2 falso que imita al CLI (consulta el ETag, deja pasar a otros escritores y descarga con If-Match; ETag =
  md5 del contenido, como R2). (1) La lectura se repite y devuelve la versión vigente. (2) Si el objeto cambia en todas las
  lecturas, falla cerrada con CAMPANA_R2_LECTURA_CONFLICTO tras un número acotado de lecturas y esperas crecientes.
  (3) Un 403 o un 404 no se reintentan; la escritura no cambia (ni If-Match ni reintento). (4) Ensayo de cadena: 15
  territorios (el lote real) en hilos, cada uno con `empezar` y `cerrar_paso` de P10, P20 y P30 sobre el mismo R2, con una
  reescritura intercalada en la primera lectura de cada objeto de paso; sin el arreglo (esperas vacías) cae.
"""
from __future__ import annotations

import hashlib
import json
import sys
import threading
import unittest
import unittest.mock
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
import campana_estado as ce  # noqa: E402

PRECONDICION = (b"download failed: An error occurred (PreconditionFailed) when calling the GetObject operation: "
                b"At least one of the pre-conditions you specified did not hold")
CAMPANA = "47056274691"
LOTE = 15  # provincias de un lote real de la P00


class P:
    def __init__(self, rc, err=b"", out=b""):
        self.returncode, self.stderr, self.stdout = rc, err, out


class R2Falso:
    """`aws s3 cp s3://b/k -` = consultar el ETag, (otros escriben) y descargar con If-Match."""

    def __init__(self, entre=None):
        self.obj: dict[str, bytes] = {}
        self.lock = threading.Lock()
        self.entre = entre  # entre(r2, clave): reescritura de otro territorio entre la consulta y la descarga
        self.n412 = 0
        self.lecturas = 0
        self.llamadas: list[list[str]] = []

    @staticmethod
    def etag(b: bytes) -> str:
        return hashlib.md5(b).hexdigest()

    def poner(self, clave: str, datos: bytes) -> None:
        with self.lock:
            self.obj[clave] = datos

    def run(self, cmd, input=None, capture_output=True, **_kw):
        self.llamadas.append(list(cmd))
        sub, rest = cmd[1], cmd[2:]
        if sub == "s3api" and rest[0] == "list-objects-v2":
            pre = rest[rest.index("--prefix") + 1]
            with self.lock:
                return P(0, out=json.dumps(sorted(k for k in self.obj if k.startswith(pre))).encode())
        origen, destino = rest[1], rest[2]
        if destino == "-":  # lectura
            clave = origen.split("/", 3)[3]
            with self.lock:
                self.lecturas += 1
                visto = self.obj.get(clave)
            if visto is None:
                return P(1, b'fatal error: An error occurred (404) when calling the HeadObject operation: Key "%s" does not exist' % clave.encode())
            etag = self.etag(visto)
            if self.entre:
                self.entre(self, clave)
            with self.lock:
                if self.etag(self.obj[clave]) != etag:
                    self.n412 += 1
                    return P(1, PRECONDICION)
                return P(0, out=self.obj[clave])
        clave = destino.split("/", 3)[3]  # escritura
        with self.lock:
            self.obj[clave] = input
        return P(0)


def _alm(r2: R2Falso, **kw):
    kw.setdefault("dormir", lambda s: None)
    return ce.AlmacenR2("b", "c", run=r2.run, **kw)


def _reescribir(r2: R2Falso, clave: str) -> None:
    d = json.loads(r2.obj[clave])
    d["hora"] = d.get("hora", "") + "+"
    r2.poner(clave, json.dumps(d, sort_keys=True).encode())


class LecturaConPreconditionFailed(unittest.TestCase):
    CLAVE = f"campanas/{CAMPANA}/pasos/nac12/P10/1.json"

    def test_sin_reintento_falla_como_en_el_run_real(self):
        r2 = R2Falso(entre=_reescribir)
        r2.poner(self.CLAVE, b'{"estado": "sin_resultado", "hora": "a"}')
        with self.assertRaises(ce.EstadoError) as cm:
            _alm(r2, esperas=()).leer(self.CLAVE)
        self.assertIn("CAMPANA_R2_LECTURA", str(cm.exception))
        self.assertIn("PreconditionFailed", str(cm.exception))

    def test_reintenta_y_devuelve_la_version_vigente(self):
        veces = []

        def entre(r2, clave):  # otro territorio reescribe solo en la primera lectura
            if not veces:
                veces.append(1)
                _reescribir(r2, clave)
        r2 = R2Falso(entre=entre)
        r2.poner(self.CLAVE, b'{"estado": "sin_resultado", "hora": "a"}')
        esperas = []
        dato = _alm(r2, dormir=esperas.append).leer(self.CLAVE)
        self.assertEqual(json.loads(dato)["hora"], "a+")  # la versión vigente, no la primera
        self.assertEqual((r2.n412, r2.lecturas, esperas), (1, 2, [0.5]))

    def test_pasado_el_limite_falla_cerrada_con_su_motivo(self):
        r2 = R2Falso(entre=_reescribir)  # cambia en TODAS las lecturas
        r2.poner(self.CLAVE, b'{"estado": "sin_resultado", "hora": "a"}')
        esperas = []
        with self.assertRaises(ce.EstadoError) as cm:
            _alm(r2, dormir=esperas.append).leer(self.CLAVE)
        self.assertIn("CAMPANA_R2_LECTURA_CONFLICTO", str(cm.exception))
        self.assertIn(self.CLAVE, str(cm.exception))
        self.assertEqual(r2.lecturas, len(ce.ESPERAS_LECTURA_S) + 1)  # acotado: no insiste sin fin
        self.assertEqual(esperas, sorted(esperas))  # creciente (no decreciente)
        self.assertLess(esperas[0], esperas[-1])
        self.assertLessEqual(sum(esperas), 15)  # y acotada en total

    def test_otros_fallos_no_se_reintentan(self):
        for err in (b"An error occurred (403) when calling the GetObject operation: Forbidden",
                    b"Could not connect to the endpoint URL"):
            llamadas = []

            def run(cmd, input=None, capture_output=True, e=err, **_kw):
                llamadas.append(cmd)
                return P(1, e)
            with self.assertRaises(ce.EstadoError) as cm:
                ce.AlmacenR2("b", "c", run=run, dormir=lambda s: self.fail("no debe esperar")).leer(self.CLAVE)
            self.assertIn("CAMPANA_R2_LECTURA ", str(cm.exception))
            self.assertEqual(len(llamadas), 1)
        self.assertIsNone(_alm(R2Falso()).leer(self.CLAVE))  # ausente: None, a la primera

    def test_la_escritura_conserva_su_condicion(self):
        r2 = R2Falso()
        _alm(r2).escribir(self.CLAVE, b"{}")
        self.assertEqual(r2.llamadas, [["aws", "s3", "cp", "-", f"s3://b/{self.CLAVE}", "--only-show-errors",
                                        "--endpoint-url", "https://c.r2.cloudflarestorage.com",
                                        "--cli-connect-timeout", "20", "--cli-read-timeout", "60"]])  # T-717: con timeouts
        llamadas = []

        def falla(cmd, input=None, capture_output=True, **_kw):
            llamadas.append(cmd)
            return P(1, PRECONDICION)
        with self.assertRaises(ce.EstadoError) as cm:
            ce.AlmacenR2("b", "c", run=falla, dormir=lambda s: self.fail("no debe esperar")).escribir(self.CLAVE, b"{}")
        self.assertIn("CAMPANA_R2_ESCRITURA", str(cm.exception))
        self.assertEqual(len(llamadas), 1)  # la escritura no reintenta ni cambia


class EnsayoLoteDeQuinceTerritorios(unittest.TestCase):
    """El lote real: 15 territorios escriben y leen el estado de campaña a la vez (P10 → P20 → P30)."""

    @classmethod
    def setUpClass(cls):
        cls._p = unittest.mock.patch.object(ce, "causa_paquete_territorial", return_value=None)
        cls._p.start()
        cls.terr = ce.resolver_territorios("congreso")[:LOTE]

    @classmethod
    def tearDownClass(cls):
        cls._p.stop()

    def _ensayo(self, **kw):
        vistas, lock = set(), threading.Lock()

        def entre(r2, clave):  # la primera lectura de cada objeto de paso coincide con otra escritura
            if "/pasos/" in clave:
                with lock:
                    nueva = clave not in vistas
                    vistas.add(clave)
                if nueva:
                    _reescribir(r2, clave)
        r2 = R2Falso(entre=entre)
        alm0 = _alm(r2, **kw)
        # La elección de ensayo solo tiene contrato en unos pocos territorios: el semáforo es el de un lote de 15 lanzados.
        sem = ce.comprobar("nac22", "2026-11")
        sem["territorios"] = [{"territorio": t, "color": "verde", "causas": []} for t in self.terr]
        sem["lanzados"], sem["lanzable"] = list(self.terr), True
        ce.guardar_semaforo(alm0, CAMPANA, sem)
        errores, barrera = [], threading.Barrier(LOTE)

        def territorio(t):
            try:
                alm = _alm(r2, **kw)
                barrera.wait()
                for paso in ce.PASOS:
                    self.assertEqual(ce.empezar(alm, CAMPANA, t, paso, 1)[0], 0)
                    self.assertTrue(ce.cerrar_paso(alm, CAMPANA, t, paso, 1, {"a": "success"}, ["a"])["sano"])
            except BaseException as exc:  # noqa: BLE001
                errores.append((t, exc))
        hilos = [threading.Thread(target=territorio, args=(t,)) for t in self.terr]
        [h.start() for h in hilos]
        [h.join() for h in hilos]
        return r2, alm0, errores

    def test_quince_territorios_a_la_vez_cierran_la_cadena_con_reintentos(self):
        self.assertEqual(len(self.terr), LOTE)
        r2, alm, errores = self._ensayo()
        self.assertEqual(errores, [])
        self.assertGreaterEqual(r2.n412, LOTE)  # el ensayo sí provocó PreconditionFailed
        rec = ce.recuento(alm, CAMPANA, final=True)
        self.assertFalse(rec["parada"]["activa"])
        self.assertEqual((rec["lanzados"], rec["sanos"], rec["apartados"]), (LOTE, LOTE, 0))
        regs = ce._registros(alm, CAMPANA)
        for t in self.terr:
            for paso in ce.PASOS:
                self.assertEqual(regs[(t, paso)][1]["estado"], "ok", (t, paso))

    def test_sin_el_arreglo_la_cadena_cae_en_el_primer_choque(self):
        _, _, errores = self._ensayo(esperas=())
        self.assertTrue(errores)
        self.assertTrue(any("PreconditionFailed" in str(e) for _, e in errores))


if __name__ == "__main__":
    unittest.main()
