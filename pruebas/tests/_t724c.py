"""T-724c (P90 1.7.6): quita en memoria los jobs `espejo_macos` y `espejo_windows`, la salida `espejo_so` y su clasificación en el paso
«Decidir qué puertas por rutas corresponden», para comparar con las copias congeladas (`test_t366`, `test_t379_2a`, `test_t556`).
Lo aplica `pruebas/tests/_t583.deshacer` antes que nada (es lo más reciente). Si lo añadido no está exactamente, falla."""
import copy

AÑADIDO = '          # T-724c: guiones del espejo en macOS y Windows (antes espejo-guiones-so.yml): solo en PR y solo si el diff toca sus rutas o este fichero.\n          if [[ "$EVENTO" == "pull_request" ]]; then marca espejo_so \'^(archivo/docs/ESTUDIOS/(.+/)?espejo_mac\\.sh|archivo/docs/ESTUDIOS/(.+/)?espejo_windows\\.ps1|motor/herramientas/espejo_unico\\.py|pruebas/tests/test_t683e_guiones_so\\.py|pruebas/tests/test_t711_espejo_unico\\.py)$\'; else echo "espejo_so=false" >> "$GITHUB_OUTPUT"; fi\n'


def deshacer(p90):
    p = copy.deepcopy(p90)
    for j in ("espejo_macos", "espejo_windows"):
        assert p["jobs"].pop(j), f"falta el job {j} (T-724c)"
    c = p["jobs"]["cambios"]
    assert c["outputs"].pop("espejo_so") == "${{ steps.f.outputs.espejo_so }}", "falta la salida espejo_so"
    paso = next(s for s in c["steps"] if s.get("id") == "f")
    añadido = "\n".join(l[10:] for l in AÑADIDO.splitlines()) + "\n"  # el `run` del YAML va sin la sangría del bloque
    assert paso["run"].count(añadido) == 1, "la clasificación de T-724c no está exactamente"
    paso["run"] = paso["run"].replace(añadido, "")
    return p
