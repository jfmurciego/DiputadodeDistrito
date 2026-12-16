"""T-379 PR 2a (D-147, opción a; D-162, opción A; diseño T-378 §10 y §16.3): los secretos de la app de registro (`DDD_REGISTRO_APP_ID`/`KEY`)
viven solo en entornos limitados a `main`: `registro` (sin revisores), `github-pages` y `produccion`. Todo job que usa la app declara uno de
ellos; desde una rama o una PR no recibe los secretos (un job con entorno desde una ref no permitida falla). Los jobs que ya tenían entorno
(P40 `publicar`, P70 `podar`) NO se parten (D-162: despliegue/borrado y registro siguen en el mismo job y el mismo grupo de concurrencia).

Equivalencia: `pruebas/tests/_t379_2a.deshacer(actual)` es IGUAL a la versión anterior congelada en `pruebas/tests/fixtures/t379_2a_workflows/` (sha256
abajo; si falta o cambia, el test falla). Cada comprobación lleva su control negativo.
"""
import copy
import hashlib
import unittest
from pathlib import Path

import yaml

from tests._t379_2a import APP, P40_PREPARAR, REGISTRO_PR, deshacer, es_registro
from tests._t379_3b import deshacer as sin_3b, sin_p00_en_p40
from tests import _t430d, _t583, _t596, _t706b, _t713  # T-596 (PAUT 1.7.0): se deshace solo la fusión de los automáticos
from tests._t379_2b import sin_t449
from tests._uses_sin_version import cargar

ROOT = Path(__file__).resolve().parents[2]
WF = ROOT / ".github" / "workflows"
FIX = ROOT / "pruebas/tests" / "fixtures" / "t379_2a_workflows"
HUELLAS = {
    "auto-merge": ("1.3.2", "f66df88a5e2baf9578e64413b693affbd35a72872b14af9dcdc3aa33a107ff24"),
    "p10-fuentes": ("1.0.1", "e6f55988b09bb728b5f85b6d0349bff4777b163935d2e19acd9a6abdab32dd1f"),
    "p20-distritos": ("1.0.1", "2f4a631a878889823c3e024ae5b9a62129c283262f9e16c4a2bcef0c67b904f8"),
    "p30-resultados-electorales": ("1.0.3", "8c9e5030d742744d637fd96c49b6d80473ada539d9fe242f3c5be44419d7c624"),
    "p40-publicacion": ("1.5.0", "f3d1322e3bcb9581c3fe0e4bfed19fcf1311b661c88db345426cd4906d38c540"),
    "p70-archivo": ("1.1.5", "233586775497647d012d2227387a32097edabae0505089b1549b9ad29e60f144"),
    "p90-automatico": ("1.4.0", "09d32918cb5f725893890fc471417a04fd78efba8e254c88c0c9d5a5b8e77aca"),
}
# Inventario de §10 (25 usos), rehecho sobre main el 23-11 (mismo conjunto que en e7747ea).
INVENTARIO = {
    ("p90-automatico.yml", "fusionar"),  # T-596: la fusión, dentro de PAUT (repository_dispatch)
    ("p10-fuentes.yml", "p11_registrar"), ("p10-fuentes.yml", "p12_registrar"),
    ("p20-distritos.yml", "pre_m04_evidence"), ("p20-distritos.yml", "pre_m04_diagnostic"), ("p20-distritos.yml", "registrar"),
    ("p30-resultados-electorales.yml", "incorporar"),
    ("p40-publicacion.yml", "preparar"), ("p40-publicacion.yml", "publicar"),
    *(("p70-archivo.yml", j) for j in ("archivar_r2", "resolver_producto", "acreditar", "registrar", "acreditar_registro", "extraer_m06", "podar", "reagregar_votos_aut")),
    *(("p90-automatico.yml", j) for j in ("catalogo", "resultados", "numeracion", "metricas")),
    ("p50-publicacion-academica.yml", "registrar_doi"),  # T-678: solo sandbox; añade la fila del DOI de la versión al registro
    ("p00-campana.yml", "cierre_main"),  # T-379 3b: el cierre escribe en main con la app (un solo commit)
}
# Entornos con los secretos que no son `registro` (D-162). Cada uno: (fichero, job) -> entorno exacto.
OTROS_ENTORNOS = {
    ("p40-publicacion.yml", "preparar"): P40_PREPARAR,  # personas: produccion (T-41); robots: registro
    ("p40-publicacion.yml", "publicar"): {"name": "github-pages", "url": "${{ steps.deployment.outputs.page_url }}"},
    # en simulación no hay entorno ni secretos: la credencial cae en github.token y `podar` no registra (`!inputs.simular`)
    ("p70-archivo.yml", "podar"): "${{ !inputs.simular && 'produccion' || '' }}",
}
# Jobs con la app en workflows con `pull_request` cuyo `if` no nombra el evento: no corren en PR porque dependen de un job que lo excluye.
SIN_PR_POR_DEPENDENCIA = {}  # T-591a-3c: el único caso era el «Actualizar estado» de la 00, retirada


def usos_app(docs):
    return {(f, j) for f, d in docs.items() for j, job in (d.get("jobs") or {}).items() if APP in yaml.safe_dump(job)}


def sin_entorno(docs):
    return sorted((f, j) for f, j in usos_app(docs)
                  if not es_registro(docs[f]["jobs"][j].get("environment"))
                  and ((f, j) not in OTROS_ENTORNOS or _sin_3b(docs[f]["jobs"][j].get("environment")) != OTROS_ENTORNOS[(f, j)]))


def _sin_3b(env):
    """T-379 3b (G4): la puerta de P40 `preparar` también pide `produccion` desde P00 Campaña nueva."""
    return sin_p00_en_p40(env) if isinstance(env, str) else env


def on(d):
    return d.get("on") or d.get(True)


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.docs = {p.name: yaml.safe_load(p.read_text(encoding="utf-8")) for p in sorted(WF.glob("*.yml"))}


class Huellas(Base):
    def test_copias_congeladas_con_su_huella(self):
        for n, (v, sha) in HUELLAS.items():
            f = FIX / f"{n}_{v}.yml"
            self.assertTrue(f.is_file(), f)
            self.assertEqual(hashlib.sha256(f.read_bytes()).hexdigest(), sha, f)

    def test_deshacer_la_2a_da_la_version_anterior(self):
        for n, (v, _) in HUELLAS.items():
            with self.subTest(workflow=n):
                antes = cargar((FIX / f"{n}_{v}.yml").read_text(encoding="utf-8"))
                texto = (WF / f"{n}.yml" if n != "auto-merge" else WF.parents[1] / "archivo/legacy" / "workflows" / "auto-merge_v1.3.5_20261201.yml").read_text(encoding="utf-8")  # T-596: retirado
                if n == "auto-merge":  # T-754: la copia de archivo/legacy/ es de antes de la mudanza; la congelada está refijada con motor/
                    from tests import _t754
                    texto = _t754.a_motor_texto(texto, ".github/workflows/auto-merge.yml")
                if n == "p30-resultados-electorales":  # T-460 (P30 1.0.5), posterior a la 2a: se deshace solo la tabla de bloques nacional
                    texto = texto.replace("bloques_partidos_2*.csv", "bloques_partidos_*.csv")
                if n == "p40-publicacion":  # T-709 (P40 1.12.0), posterior a T-695: respaldo de R2 de la descarga completa
                    from tests import _t709
                    texto = _t709.texto(texto)
                if n in ("p40-publicacion", "p70-archivo"):  # T-695 (P40 1.11.1, P70 1.3.1), posterior a la 2a: listados por nombre
                    from tests import _t695
                    texto = _t695.texto(texto)
                ahora = cargar(texto)
                if n == "p90-automatico":  # T-430 3c (P90 1.5.0), posterior a la 2a: se deshace solo eso
                    from tests import _t556  # T-556 (1.5.6): sin el entorno publicacion de los jobs de R2 de la web
                    ahora = _t430d.deshacer_3c(_t430d.deshacer_medicion(_t430d.deshacer_nombre_ia(_t556.deshacer(_t596.deshacer(_t583.deshacer(_t713.deshacer(_t706b.deshacer(ahora))))))))  # T-583 (1.6.0) primero; T-450 §4 (1.5.2), T-457 (1.5.3)
                if n == "p10-fuentes":  # T-449 (P10 1.0.3), posterior a la 2a: se deshace solo el espejo
                    ahora = sin_t449(ahora)
                if n == "p70-archivo":  # T-443 (p70 1.1.7), posterior a la 2a: se deshace solo eso
                    from tests import _t443
                    from tests import _t670, _t747a, _t79ref  # T-670 (p70 1.3.0): sin la acción P76; T-747a (1.6.0): sin la P77
                    ahora = _t443.deshacer(_t670.deshacer(_t747a.deshacer(_t79ref.deshacer_con_p78(ahora))))
                if n == "p40-publicacion":  # T-531 (P40 1.15.2): paquete de datos abiertos, lo último
                    from tests import _t531
                    ahora = _t531.deshacer_p40(ahora)
                if n == "p40-publicacion":  # T-582 (P40 1.9.0): comprobación y vuelta atrás, lo último: se deshace primero
                    from tests import _t582, _t677_p40  # T-677 (P40 1.12.1): permisos por job, aún antes
                    ahora = _t582.deshacer_p40(_t677_p40.deshacer_p40(ahora))
                if n == "p40-publicacion":  # T-443 (P40 1.6.0), posterior a la 2a: se deshace solo el paso de promover
                    from tests import _t443
                    from tests import _t454
                    from tests import _t510  # T-510 (P40 1.8.0): subir_r2 vuelve a publicar
                    ahora = _t443.deshacer_p40(_t454.deshacer_p40(_t510.deshacer_p40(ahora)))
                if n == "p40-publicacion":  # T-379 3c-ii (P40 1.8.2): campaña de P00 en P40
                    from tests import _t379_3c
                    ahora = _t379_3c.deshacer_p40(ahora)
                ahora = sin_3b(n, ahora)  # T-379 3b (registro en ensayo con campaña; G4 en P40), posterior a la 2a
                from tests import _t505
                ahora = _t505.deshacer(n, ahora)  # T-505 (auto-merge 1.3.4, P90 1.5.4), posterior a la 2a
                from tests import _t553
                ahora = _t553.deshacer(n, ahora)  # T-553 (auto-merge 1.3.5, P90 1.5.5): permisos por job
                from tests import _t573
                ahora = _t573.deshacer(n, ahora)  # T-573 PR-2 (P00 1.12.0): job de copia durable del producto territorial
                from tests import _t614
                ahora = _t614.deshacer(n, ahora)  # T-614 (P00 1.12.2, Legislatura 1.0.14): nombre visible de retirada
                self.assertEqual(deshacer(n, ahora), antes)

    def test_control_negativo_equivalencia(self):
        casos = {
            "p40-publicacion": lambda d: d["jobs"]["preparar"].__setitem__("environment", P40_PREPARAR.replace("'registro'", "'otro'")),
            "p70-archivo": lambda d: d["jobs"]["podar"]["steps"][0].__setitem__("with", {"ref": "otra"}),
            "p10-fuentes": lambda d: d["jobs"]["p11_registrar"].__setitem__("environment", "produccion"),
            "auto-merge": lambda d: d["jobs"]["fusionar"].__setitem__("runs-on", "ubuntu-latest"),
        }
        for n, mutar in casos.items():
            with self.subTest(workflow=n):
                v = HUELLAS[n][0]
                antes = cargar((FIX / f"{n}_{v}.yml").read_text(encoding="utf-8"))
                ahora = cargar((WF / f"{n}.yml" if n != "auto-merge" else WF.parents[1] / "archivo/legacy" / "workflows" / "auto-merge_v1.3.5_20261201.yml").read_text(encoding="utf-8"))  # T-596: retirado
                mutar(ahora)
                self.assertNotEqual(deshacer(n, ahora), antes)


class Entorno(Base):
    def test_todo_job_con_la_app_declara_registro(self):
        self.assertEqual(sin_entorno(self.docs), [])

    def test_control_negativo_job_sin_entorno(self):
        docs = copy.deepcopy(self.docs)
        docs["p20-distritos.yml"]["jobs"]["registrar"].pop("environment")
        docs["p40-publicacion.yml"]["jobs"]["publicar"]["environment"] = "produccion"
        docs["p70-archivo.yml"]["jobs"]["podar"]["environment"] = "produccion"
        self.assertEqual(sin_entorno(docs), [("p20-distritos.yml", "registrar"), ("p40-publicacion.yml", "publicar"), ("p70-archivo.yml", "podar")])

    def test_inventario_de_usos(self):
        self.assertEqual(usos_app(self.docs), INVENTARIO)
        self.assertEqual(len(INVENTARIO), 23)  # T-591a-3c: 26 menos los 4 usos de la 00 y la Legislatura; T-747a: +1 (P77); T-673: -1 (p11_generation_pending se fundió en p11_registrar)

    def test_en_las_pr_ningun_job_con_entorno_registro(self):
        """En workflows con `pull_request`, un job con la app o lleva el entorno condicional, o su `if` excluye el evento, o depende de un job
        que lo excluye. Si no, el humo de cada PR fallaría con el despliegue rechazado."""
        def malos(docs):
            out = []
            for f, j in sorted(usos_app(docs)):
                d = docs[f]
                if "pull_request" not in on(d):
                    continue
                job = d["jobs"][j]
                cond = str(job.get("if", ""))
                if job.get("environment") == REGISTRO_PR or "github.event_name == 'push'" in cond or "github.event_name == 'schedule'" in cond \
                        or "github.event_name != 'pull_request'" in cond or "github.event_name == 'repository_dispatch'" in cond:
                    continue
                previo = SIN_PR_POR_DEPENDENCIA.get((f, j))
                if previo and f"needs.{previo}.result == 'success'" in cond and "github.event_name != 'pull_request'" in str(d["jobs"][previo]["if"]):
                    continue
                out.append((f, j))
            return out
        self.assertEqual(malos(self.docs), [])
        docs = copy.deepcopy(self.docs)
        # T-591a-3c: el control negativo pasa de la 00 (retirada) al cierre de la P00, que escribe con la app.
        docs["p00-campana.yml"]["jobs"]["cierre_main"]["if"] = "${{ always() }}"
        self.assertEqual(malos(docs), [("p00-campana.yml", "cierre_main")])

    def test_reutilizables_con_la_app_no_corren_en_las_pr(self):
        """Revisor de #888: un workflow con `pull_request` que llama con `secrets: inherit` a un reutilizable con la app (P10, P20, P30, P70…)
        no puede ejecutar esa llamada en el humo de la PR (dentro, `github.event_name` es el del llamador y el entorno `registro` rechazaría
        la ref de la PR). Cada llamada lo excluye en su `if`, o exige el éxito de un job que lo excluye (transitivo)."""
        def con_app(nombre, vistos=()):
            d = self.docs.get(nombre) or {}
            if any(APP in yaml.safe_dump(job) and job.get("environment") != REGISTRO_PR for job in (d.get("jobs") or {}).values()):
                return True
            return any(con_app(job["uses"].rsplit("/", 1)[-1], vistos + (nombre,)) for job in (d.get("jobs") or {}).values()
                       if str(job.get("uses", "")).startswith("./") and job["uses"].rsplit("/", 1)[-1] not in vistos + (nombre,))

        def excluidos(jobs):
            ex = ("github.event_name != 'pull_request'", "github.event_name == 'workflow_dispatch'", "github.event_name == 'push'",
                  "github.event_name == 'schedule'")
            fuera = {j for j, job in jobs.items() if any(e in str(job.get("if", "")) for e in ex)}
            cambio = True
            while cambio:
                cambio = False
                for j, job in jobs.items():
                    if j not in fuera and any(f"needs.{n}.result == 'success'" in str(job.get("if", "")) for n in fuera):
                        fuera.add(j)
                        cambio = True
            return fuera

        def malos(docs):
            out = []
            for f, d in sorted(docs.items()):
                if "pull_request" not in on(d):
                    continue
                fuera = excluidos(d["jobs"])
                for j, job in d["jobs"].items():
                    u = str(job.get("uses", ""))
                    if u.startswith("./") and con_app(u.rsplit("/", 1)[-1]) and j not in fuera:
                        out.append((f, j))
            return sorted(out)

        llamadas = [(f, j) for f, d in self.docs.items() if "pull_request" in on(d)
                    for j, job in d["jobs"].items() if str(job.get("uses", "")).startswith("./") and con_app(job["uses"].rsplit("/", 1)[-1])]
        self.assertGreaterEqual(len(llamadas), 3, llamadas)  # no vacuo (T-591a-3c): la P00 llama a la cadena (P10-P30), a P70 y a P40
        self.assertEqual(malos(self.docs), [])
        # control negativo: la llamada a P20 sin depender de la puerta 01 correría en la PR
        docs = copy.deepcopy(self.docs)
        docs["p00-campana.yml"]["jobs"]["cadena"]["if"] = "${{ always() }}"  # T-591a-3c: antes, la llamada de la 00 a P20
        self.docs, guardado = docs, self.docs
        try:
            self.assertIn(("p00-campana.yml", "cadena"), malos(docs))
        finally:
            self.docs = guardado

    def test_entorno_condicional_solo_donde_hay_pr(self):
        for f, d in self.docs.items():
            for j, job in d["jobs"].items():
                if job.get("environment") == REGISTRO_PR:
                    self.assertIn("pull_request", on(d), (f, j))


class SinPartir(Base):
    """D-162: P40 `publicar` y P70 `podar` siguen en un solo job con su grupo (despliegue/borrado y registro juntos)."""

    def test_p40_y_p70_sin_jobs_nuevos(self):
        antes = {n: yaml.safe_load((FIX / f"{n}_{HUELLAS[n][0]}.yml").read_text(encoding="utf-8")) for n in ("p40-publicacion", "p70-archivo")}
        nuevos = {"p40-publicacion": {"subir_r2"}, "p70-archivo": {"subir_fuentes_r2", "confirmar_poda", "reagregar_votos_aut", "copiar_p10_por_edicion", "publicar_paquete_referencia"}}  # T-747a (P70 1.6.0): P77 registra votos con la app  # T-554: `confirmar`/`confirmar_poda` son puertas vacías (sin app ni push); T-510 (P40 1.8.0): solo la subida a R2 de la web, sin app ni push; T-670 (P70 1.3.0): P76 sube fuentes a R2, sin app ni push
        for n, d in antes.items():
            self.assertEqual(set(self.docs[f"{n}.yml"]["jobs"]), set(d["jobs"]) | nuevos[n], n)
        j = self.docs["p40-publicacion.yml"]["jobs"]
        self.assertNotIn(APP, yaml.safe_dump(j["subir_r2"]))  # no registra: el despliegue y el registro siguen juntos en `publicar`
        self.assertNotIn("git push", yaml.safe_dump(j["subir_r2"]))
        self.assertEqual(j["publicar"]["concurrency"]["group"], "ddd-pages-prod")
        self.assertIn("git push origin HEAD:main", yaml.safe_dump(j["publicar"]))
        self.assertEqual(self.docs["p70-archivo.yml"]["jobs"]["podar"]["concurrency"]["group"], "archivar-artefactos-r2")

    def test_puerta_humana_de_preparar_intacta(self):
        antes = yaml.safe_load((FIX / f"p40-publicacion_{HUELLAS['p40-publicacion'][0]}.yml").read_text(encoding="utf-8"))["jobs"]["preparar"]["environment"]
        self.assertEqual(_sin_3b(self.docs["p40-publicacion.yml"]["jobs"]["preparar"]["environment"]), antes.replace("|| ''", "|| 'registro'"))


if __name__ == "__main__":
    unittest.main()
