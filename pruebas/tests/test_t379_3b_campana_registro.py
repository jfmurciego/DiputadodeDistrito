"""T-379 PR 3b (diseño T-378 §5-§6, D-147; opción A del Planificador, 19-11): registro en ensayo y re-aplicación en el cierre.

Repositorios git temporales (nunca el remoto real) y almacén local (nunca R2). Cada regla con su control negativo:
- `ensayo`: `origin` pasa a un repositorio local con `main` y la rama del run; un push nunca sale a GitHub.
- `capturar`: el cambio que el registro dejó en el ensayo (delta por claves en JSON, ficheros nuevos tal cual, texto
  versionado con su base para la fusión a tres bandas); rutas ⊆ RUTAS_ROBOT + catalogo_preparacion.yaml (D-147).
- `componer`: el cierre re-aplica, en orden, las capturas de los territorios sanos sobre `main`; lo ajeno se conserva y
  un choque de texto falla cerrado (CIERRE_CONFLICTO).
"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "motor/herramientas"))
sys.path.insert(0, str(ROOT))
import campana_estado as ce  # noqa: E402
import campana_registro as cr  # noqa: E402

CATALOGO = "motor/configuracion/catalogo_preparacion.yaml"
SHA = "a" * 40


def huellas_cadena(t):
    """Huellas que la cadena (p00-cadena.yml 1.1.0) deja en R2 al cerrar cada paso; valores literales, no recalculados."""
    ns = f"campaign-900-1--01--{t}"

    def puerta(art, dig):
        return {"decision": "PASS", "artifact_digest": dig, "phase_decision": "PASS", "run_id": "900", "artifact_name": art}
    return {
        "P10": {"plan": {"territory_id": t, "territory_name": f"Territorio {t}", "edition": "2025", "modo": "catalog_source"},
                "puerta_01": puerta(f"ddd-source-package-900-{t}", "sha256:" + "1" * 64)},
        "P20": {"m06": "sha256:" + "2" * 64, "puerta_02": puerta(f"ddd-state-900-M06-{ns}", "sha256:" + "2" * 64),
                "optimizacion": {"requested_algorithm": "Canónico", "effective_algorithm": "Canónico", "fallback": False}},
        "P30": {"puerta_03": puerta(f"ddd-electoral-package-900-{t}", "sha256:" + "3" * 64),
                "puerta_04": puerta(f"ddd-state-900-M08-{ns}", "sha256:" + "4" * 64)},
    }
ARCHIVO = "motor/orchestracion/archivo_r2.json"


def git(cwd, *args):
    return subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", *args], cwd=cwd, check=True,
                          capture_output=True, text=True).stdout.strip()


def escribir(root, rel, texto):
    p = Path(root) / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(texto, encoding="utf-8")


class Base(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.tmp = Path(self._td.name)
        self.alm = ce.AlmacenLocal(self.tmp / "alm")
        self.origen = self.tmp / "origen"
        self.origen.mkdir()
        git(self.origen, "init", "-q", "-b", "main")
        escribir(self.origen, ARCHIVO, json.dumps({"artefactos": {"viejo": {"run_id": "1"}}}, indent=1) + "\n")
        escribir(self.origen, CATALOGO, "territories:\n  aut11:\n    estado: viejo\n\n  nac22:\n    estado: viejo\n")
        git(self.origen, "add", "-A")
        git(self.origen, "commit", "-qm", "base")

    def tearDown(self):
        self._td.cleanup()

    def clon(self, nombre):
        d = self.tmp / nombre
        git(self.tmp, "clone", "-q", "--depth", "1", f"file://{self.origen}", str(d))
        return d

    def registrar_en_ensayo(self, territorio, orden, cambios, nombre="registrar"):
        """Un job de registro: ensayo → la herramienta escribe y empuja a `origin` → captura a R2."""
        w = self.clon(f"w-{territorio}-{orden}")
        base = cr.ensayo(w, self.tmp / f"ensayo-{territorio}-{orden}.git", "main", self.alm, "900", territorio, orden)
        for rel, texto in cambios.items():
            escribir(w, rel, texto)
        git(w, "add", "-A")
        git(w, "commit", "-qm", "registro")
        git(w, "push", "-q", "origin", "HEAD:refs/heads/main")
        return cr.capturar(w, base, "main", self.alm, "900", territorio, orden, nombre, 1)


class Ensayo(Base):
    def test_origin_local_y_el_remoto_real_intacto(self):
        w = self.clon("w")
        cr.ensayo(w, self.tmp / "e.git", "main", self.alm, "900", "aut11", 10)
        self.assertTrue(git(w, "remote", "get-url", "origin").startswith("file://"))
        self.assertNotIn(str(self.origen), git(w, "remote", "get-url", "origin"))
        escribir(w, ARCHIVO, "{}\n")
        git(w, "commit", "-qam", "x")
        git(w, "push", "-q", "origin", "HEAD:refs/heads/main")
        self.assertEqual(git(self.origen, "rev-list", "--count", "main"), "1")  # nada llegó al remoto real

    def test_reaplica_lo_anterior_del_mismo_territorio(self):
        self.registrar_en_ensayo("aut11", 10, {"datos/x.json": '{"a": 1}\n'})
        w = self.clon("w2")
        cr.ensayo(w, self.tmp / "e2.git", "main", self.alm, "900", "aut11", 11)
        self.assertEqual(json.loads((w / "datos/x.json").read_text()), {"a": 1})
        # control negativo: otro territorio no hereda lo de aut11, ni un orden anterior lo posterior
        w3 = self.clon("w3")
        cr.ensayo(w3, self.tmp / "e3.git", "main", self.alm, "900", "nac22", 11)
        self.assertFalse((w3 / "datos/x.json").exists())
        w4 = self.clon("w4")
        cr.ensayo(w4, self.tmp / "e4.git", "main", self.alm, "900", "aut11", 10)
        self.assertFalse((w4 / "datos/x.json").exists())


class Captura(Base):
    def test_tipos(self):
        cap = self.registrar_en_ensayo("aut11", 10, {
            ARCHIVO: json.dumps({"artefactos": {"viejo": {"run_id": "1"}, "nuevo": {"run_id": "900"}}}, indent=1) + "\n",
            "datos/resultados/runs/aut11_900.csv": "a,b\n",
            CATALOGO: "territories:\n  aut11:\n    estado: nuevo\n\n  nac22:\n    estado: viejo\n",
            "motor/orchestracion/catalogo_procedencia.json": "{}\n",
        })
        tipos = {e["ruta"]: e["tipo"] for e in cap["entradas"]}
        self.assertEqual(tipos, {ARCHIVO: "json", "datos/resultados/runs/aut11_900.csv": "nuevo", CATALOGO: "texto"})
        self.assertIsNotNone(self.alm.leer("campanas/900/registro/aut11/10-registrar/1.json"))

    def test_ruta_fuera_de_robot_falla_cerrado(self):
        with self.assertRaises(cr.RegistroError) as e:
            self.registrar_en_ensayo("aut11", 10, {"motor/herramientas/intruso.py": "x\n"})
        self.assertIn("CAPTURA_RUTA_NO_ROBOT", str(e.exception))


class Componer(Base):
    def cierre(self, territorios):
        w = self.clon("cierre")
        return w, cr.componer(w, self.alm, "900", territorios)

    def test_dos_territorios_y_lo_ajeno_se_conserva(self):
        self.registrar_en_ensayo("aut11", 10, {
            ARCHIVO: json.dumps({"artefactos": {"viejo": {"run_id": "1"}, "a11": {"run_id": "900"}}}, indent=1) + "\n",
            CATALOGO: "territories:\n  aut11:\n    estado: nuevo\n\n  nac22:\n    estado: viejo\n"})
        self.registrar_en_ensayo("nac22", 10, {
            ARCHIVO: json.dumps({"artefactos": {"viejo": {"run_id": "1"}, "n22": {"run_id": "900"}}}, indent=1) + "\n",
            CATALOGO: "territories:\n  aut11:\n    estado: viejo\n\n  nac22:\n    estado: nuevo\n"})
        # mientras tanto, otro robot escribió en main
        escribir(self.origen, ARCHIVO, json.dumps({"artefactos": {"viejo": {"run_id": "1"}, "ajeno": {"run_id": "7"}}},
                                                  indent=1) + "\n")
        git(self.origen, "commit", "-qam", "ajeno")
        w, rutas = self.cierre(["aut11", "nac22"])
        self.assertEqual(sorted(rutas), [CATALOGO, ARCHIVO])
        self.assertEqual(set(json.loads((w / ARCHIVO).read_text())["artefactos"]), {"viejo", "ajeno", "a11", "n22"})
        self.assertEqual((w / CATALOGO).read_text(),
                         "territories:\n  aut11:\n    estado: nuevo\n\n  nac22:\n    estado: nuevo\n")

    def test_solo_los_sanos(self):
        self.registrar_en_ensayo("aut11", 10, {"datos/a.json": "{}\n"})
        self.registrar_en_ensayo("nac22", 10, {"datos/n.json": "{}\n"})
        w, rutas = self.cierre(["nac22"])
        self.assertEqual(rutas, ["datos/n.json"])
        self.assertFalse((w / "datos/a.json").exists())

    def test_choque_de_texto_falla_cerrado(self):
        self.registrar_en_ensayo("aut11", 10, {CATALOGO: "territories:\n  aut11:\n    estado: A\n\n  nac22:\n    estado: viejo\n"})
        self.registrar_en_ensayo("nac22", 10, {CATALOGO: "territories:\n  aut11:\n    estado: B\n\n  nac22:\n    estado: viejo\n"})
        with self.assertRaises(cr.RegistroError) as e:
            self.cierre(["aut11", "nac22"])
        self.assertIn("CIERRE_CONFLICTO", str(e.exception))

    def test_ultimo_intento_gana(self):
        w = self.clon("w")
        base = cr.ensayo(w, self.tmp / "e.git", "main", self.alm, "900", "aut11", 10)
        escribir(w, "datos/a.json", '{"v": 1}\n')
        git(w, "add", "-A"); git(w, "commit", "-qm", "1"); git(w, "push", "-q", "origin", "HEAD:refs/heads/main")
        cr.capturar(w, base, "main", self.alm, "900", "aut11", 10, "registrar", 1)
        escribir(w, "datos/a.json", '{"v": 2}\n')
        git(w, "commit", "-qam", "2"); git(w, "push", "-q", "origin", "HEAD:refs/heads/main")
        cr.capturar(w, base, "main", self.alm, "900", "aut11", 10, "registrar", 2)
        w2, _ = self.cierre(["aut11"])
        self.assertEqual(json.loads((w2 / "datos/a.json").read_text()), {"v": 2})


class BaseCierre(Base):
    def setUp(self):
        super().setUp()
        self.remoto = self.tmp / "remoto.git"
        git(self.tmp, "clone", "-q", "--bare", str(self.origen), str(self.remoto))
        self.origen_real = self.origen
        self.origen = self.remoto  # los clones de los registros y del cierre parten del remoto «real»
        ce.guardar_semaforo(self.alm, "900", ce.comprobar("aut11, nac22", "vigente"))

    def sanar(self, t, huellas=True):
        h = huellas_cadena(t) if huellas else {}
        for paso in ce.PASOS:
            ce.empezar(self.alm, "900", t, paso, 1)
            ce.registrar(self.alm, "900", t, paso, 1, "ok", huellas=h.get(paso))

    def cierre(self, ref="refs/heads/main"):
        w = self.tmp / f"cierre-{len(list(self.tmp.iterdir()))}"
        git(self.tmp, "clone", "-q", f"file://{self.remoto}", str(w))
        return cr.cerrar(w, self.alm, "900", ref, "900", SHA, backoff=None)


class Cerrar(BaseCierre):
    """§6: un solo commit con lo de los sanos, idempotente, y el objeto «cierre» solo tras el push."""

    def test_un_commit_solo_con_los_sanos(self):
        self.registrar_en_ensayo("aut11", 10, {"datos/a.json": "{}\n"})
        self.registrar_en_ensayo("nac22", 10, {"datos/n.json": "{}\n"})
        self.sanar("aut11")
        ce.empezar(self.alm, "900", "nac22", "P10", 1)
        ce.registrar(self.alm, "900", "nac22", "P10", 1, "apartado", "CONTRATO_ROTO")
        antes = int(git(self.remoto, "rev-list", "--count", "main"))
        r = self.cierre()
        self.assertEqual((r["rama"], r["sanos"], r["commit"]), ("main", ["aut11"], True))
        self.assertEqual(int(git(self.remoto, "rev-list", "--count", "main")), antes + 1)
        ficheros = git(self.remoto, "show", "--name-only", "--format=", "main").split()
        self.assertEqual(ficheros, ["datos/a.json", "motor/territorios/aut11/evidencia/ejecuciones_completas/900.json"])
        self.assertIsNotNone(self.alm.leer("campanas/900/cierre.json"))
        # idempotente: otro cierre no añade commit
        self.assertEqual(self.cierre()["sha"], r["sha"])
        self.assertEqual(int(git(self.remoto, "rev-list", "--count", "main")), antes + 1)

    def test_validacion_desde_rama_nunca_en_main(self):
        self.registrar_en_ensayo("aut11", 10, {"datos/a.json": "{}\n"})
        self.sanar("aut11")
        git(self.remoto, "branch", "p00-cierre/900", "main")
        antes = git(self.remoto, "rev-parse", "main")
        r = self.cierre("refs/heads/t379-p00")
        self.assertEqual(r["rama"], "p00-cierre/900")
        self.assertEqual(git(self.remoto, "rev-parse", "main"), antes)
        self.assertIn("datos/a.json", git(self.remoto, "show", "--name-only", "--format=", "p00-cierre/900"))

    def test_retira_el_m06_por_territorio_tras_el_push(self):
        """En una campaña todos comparten run: retirar por run borraría el M06 de otro territorio (control negativo: nac22)."""
        def man(*extra):
            arts = {"viejo": {"run_id": "1"}}
            for k, art, t in extra:
                arts[k] = {"run_id": "900", "artefacto": art, "territorio": t}
            return json.dumps({"artefactos": arts}, indent=1) + "\n"
        m06a = ("aut11/900/ddd-minimo-900-M06-x.zip", "ddd-state-900-M06-campaign-900-1--01--aut11", "aut11")
        m08a = ("aut11/900/ddd-minimo-900-M08-x.zip", "ddd-state-900-M08-campaign-900-1--01--aut11", "aut11")
        m06n = ("nac22/900/ddd-minimo-900-M06-y.zip", "ddd-state-900-M06-campaign-900-1--01--nac22", "nac22")
        self.registrar_en_ensayo("aut11", 22, {ARCHIVO: man(m06a)})
        self.registrar_en_ensayo("aut11", 30, {ARCHIVO: man(m06a, m08a)}, nombre="incorporar")
        self.registrar_en_ensayo("nac22", 22, {ARCHIVO: man(m06n)})
        self.sanar("aut11")
        self.sanar("nac22")
        borrados = []
        w = self.tmp / "cierre-ret"
        git(self.tmp, "clone", "-q", f"file://{self.remoto}", str(w))
        r = cr.cerrar(w, self.alm, "900", "refs/heads/main", "900", SHA, backoff=None, borrar_r2=borrados.append)
        self.assertEqual(r["retiradas"], [m06a[0]])
        self.assertEqual(borrados, [m06a[0]])
        final = json.loads(git(self.remoto, "show", f"main:{ARCHIVO}"))["artefactos"]
        self.assertNotIn(m06a[0], final)
        self.assertEqual(final[m08a[0]]["incluye_m06_run"], "900")
        self.assertIn(m06n[0], final)  # nac22 no tiene M08: su M06 se queda

    def test_push_rechazado_deja_el_cierre_pendiente(self):
        self.registrar_en_ensayo("aut11", 10, {"datos/a.json": "{}\n"})
        self.sanar("aut11")
        w = self.tmp / "cierre-roto"
        git(self.tmp, "clone", "-q", f"file://{self.remoto}", str(w))
        git(w, "remote", "set-url", "--push", "origin", str(self.tmp / "no-existe.git"))
        with self.assertRaises(cr.rem.PushRechazado):
            cr.cerrar(w, self.alm, "900", "refs/heads/main", "900", SHA, backoff=None)
        self.assertIsNone(self.alm.leer("campanas/900/cierre.json"))  # §6.5: sin objeto cierre si el push no se confirma


class ManifiestoEnElCierre(BaseCierre):
    """3c-i: el cierre escribe, en el mismo commit, el manifiesto de ejecución completa de cada sano, con el que P40 resuelve."""

    def test_manifiesto_por_territorio_sano(self):
        self.registrar_en_ensayo("aut11", 10, {"datos/a.json": "{}\n"})
        self.sanar("aut11")
        ce.empezar(self.alm, "900", "nac22", "P10", 1)
        ce.registrar(self.alm, "900", "nac22", "P10", 1, "apartado", "CONTRATO_ROTO")
        self.cierre()
        m = json.loads(git(self.remoto, "show", "main:motor/territorios/aut11/evidencia/ejecuciones_completas/900.json"))
        self.assertEqual((m["territory_id"], m["workflow_run_id"], m["source_sha"], m["status"]), ("aut11", 900, SHA, "SUCCESS"))
        self.assertEqual(m["optimization_algorithm_effective"], "Canónico")
        fases = {f["name"][:2]: f for f in m["phases"]}
        self.assertEqual((fases["02"]["artifact"], fases["02"]["validation_decision"]),
                         ("ddd-state-900-M06-campaign-900-1--01--aut11", "VALIDADO"))
        self.assertEqual((fases["04"]["artifact"], fases["04"]["artifact_digest"], fases["04"]["run_id"]),
                         ("ddd-state-900-M08-campaign-900-1--01--aut11", "sha256:" + "4" * 64, 900))
        self.assertFalse(fases["05"]["executed"])  # la publicación es de P40, no de la cadena
        self.assertNotIn("motor/territorios/nac22/", git(self.remoto, "show", "--name-only", "--format=", "main"))
        # El resolutor de P40 lo da por publicable (un solo territorio en el run; varios: 3c-ii).
        import resolver_cadena_publicacion as rcp
        d = self.tmp / "vista"
        git(self.tmp, "clone", "-q", f"file://{self.remoto}", str(d))
        r = rcp.resolver(d, "900")
        self.assertEqual((r["status"], r["m08_artifact"]), ("READY", "ddd-state-900-M08-campaign-900-1--01--aut11"))

    def test_sano_sin_huellas_falla_cerrado(self):
        """Control negativo: sin los datos de las puertas no hay manifiesto ni commit (nunca uno a medias)."""
        self.registrar_en_ensayo("aut11", 10, {"datos/a.json": "{}\n"})
        self.sanar("aut11", huellas=False)
        antes = git(self.remoto, "rev-parse", "main")
        with self.assertRaisesRegex(cr.RegistroError, "CIERRE_MANIFIESTO_INCOMPLETO: aut11 sin .*puerta_04.artifact_name"):
            self.cierre()
        self.assertEqual(git(self.remoto, "rev-parse", "main"), antes)
        self.assertIsNone(self.alm.leer("campanas/900/cierre.json"))

    def test_sin_puerta_04_falla_cerrado(self):
        h = huellas_cadena("aut11")
        del h["P30"]["puerta_04"]
        self.registrar_en_ensayo("aut11", 10, {"datos/a.json": "{}\n"})
        for paso in ce.PASOS:
            ce.empezar(self.alm, "900", "aut11", paso, 1)
            ce.registrar(self.alm, "900", "aut11", paso, 1, "ok", huellas=h[paso])
        with self.assertRaisesRegex(cr.RegistroError, "puerta_04.run_id"):
            self.cierre()

    def test_territorio_de_las_huellas_distinto_falla_cerrado(self):
        """Revisor de #956: la ruta del manifiesto es la del territorio del recuento; unas huellas de otro territorio no
        pueden escribir en la carpeta ajena (control: con las suyas, sí)."""
        h = huellas_cadena("aut11")
        h["P10"]["plan"]["territory_id"] = "nac22"
        self.registrar_en_ensayo("aut11", 10, {"datos/a.json": "{}\n"})
        for paso in ce.PASOS:
            ce.empezar(self.alm, "900", "aut11", paso, 1)
            ce.registrar(self.alm, "900", "aut11", paso, 1, "ok", huellas=h[paso])
        antes = git(self.remoto, "rev-parse", "main")
        with self.assertRaisesRegex(cr.RegistroError, "aut11: las huellas dicen territory_id='nac22'"):
            self.cierre()
        self.assertEqual(git(self.remoto, "rev-parse", "main"), antes)

    def test_desde_rama_solo_empuja_a_p00_cierre_del_run(self):
        """Revisor de #956: el límite de `cierre_rama` lo da el código (plan_cierre), no el permiso: desde otra ref solo
        cambia `p00-cierre/<run_id numérico>`; ninguna otra rama del remoto se toca."""
        self.registrar_en_ensayo("aut11", 10, {"datos/a.json": "{}\n"})
        self.sanar("aut11")
        git(self.remoto, "branch", "p00-cierre/900", "main")
        git(self.remoto, "branch", "otra", "main")
        refs = lambda: dict(l.split(" ", 1)[::-1] for l in git(self.remoto, "show-ref").splitlines())  # noqa: E731
        antes = refs()
        r = self.cierre("refs/heads/t379-p00")
        despues = refs()
        self.assertEqual(r["rama"], "p00-cierre/900")
        self.assertEqual({k for k in despues if despues[k] != antes.get(k)}, {"refs/heads/p00-cierre/900"})
        for ref in ("refs/heads/main", "refs/heads/feature/x", "refs/pull/1/merge"):
            plan = ce.plan_cierre(self.alm, "900", ref, "900", False, ["datos/a.json"])
            self.assertEqual(plan["rama"], "main" if ref == "refs/heads/main" else "p00-cierre/900", ref)
        for malo in ("900; rm", "../main", "", "main"):
            with self.assertRaises(ce.EstadoError):
                ce.plan_cierre(self.alm, "900", "refs/heads/x", malo, False, ["datos/a.json"])

    def test_source_sha_obligatorio(self):
        self.registrar_en_ensayo("aut11", 10, {"datos/a.json": "{}\n"})
        self.sanar("aut11")
        w = self.tmp / "cierre-sha"
        git(self.tmp, "clone", "-q", f"file://{self.remoto}", str(w))
        with self.assertRaisesRegex(cr.RegistroError, "source_sha no válido"):
            cr.cerrar(w, self.alm, "900", "refs/heads/main", "900", "", backoff=None)


class CatalogoEnElCierre(unittest.TestCase):
    """D-147 y §6: el cierre SÍ escribe catalogo_preparacion.yaml (única ruta fuera de RUTAS_ROBOT); cualquier otra, no."""

    def test_excepcion_unica(self):
        with tempfile.TemporaryDirectory() as td:
            alm = ce.AlmacenLocal(Path(td))
            ce.guardar_semaforo(alm, "900", ce.comprobar("nac22", "vigente"))
            plan = ce.plan_cierre(alm, "900", "refs/heads/main", "900", False, [CATALOGO, ARCHIVO])
            self.assertEqual(plan["ficheros"], [CATALOGO, ARCHIVO])
            with self.assertRaises(ce.EstadoError):
                ce.plan_cierre(alm, "900", "refs/heads/main", "900", False, [CATALOGO, "motor/configuracion/otro.yaml"])


if __name__ == "__main__":
    unittest.main()
