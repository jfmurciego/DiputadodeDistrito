"""T-599 (P00 1.5.3): deshace en memoria la opción «Ensayo en seco de la época» y sus guardas, para los tests de equivalencia con copias anteriores de P00.

Devuelve `p00-campana.yml` a la 1.5.2: sin la tercera opción de «Qué hacer», sin los dos pasos de evidencia de `historico_prueba`, con el `if` anterior de
subir el producto y del issue, el plan y el `resultado` anteriores. Cada sustitución debe darse exactamente una vez (control negativo: si no, falla).
El detalle de la 1.5.3 lo fija pruebas/tests/test_t599_ensayo_en_seco.py."""
import copy

SECO = "Ensayo en seco de la época"


def _una(texto: str, nuevo: str, viejo: str) -> str:
    assert texto.count(nuevo) == 1, f"debe haber exactamente una aparición de: {nuevo[:70]!r} (hay {texto.count(nuevo)})"
    return texto.replace(nuevo, viejo)


def deshacer_campana(doc: dict) -> dict:
    d = copy.deepcopy(doc)
    modo = d[True]["workflow_dispatch"]["inputs"]["modo"]["options"]
    assert modo[-1] == SECO, "falta la tercera opción de «Qué hacer» (P00 1.5.3)"
    del modo[-1]
    jobs = d["jobs"]
    # comprobar: el issue
    issue = next(s for s in jobs["comprobar"]["steps"] if s.get("id") == "issue")
    issue["if"] = _una(issue["if"], " && inputs.modo != 'Ensayo en seco de la época'", "").split("  # 1.5.3")[0]
    # historico_plan: plan
    plan = next(s for s in jobs["historico_plan"]["steps"] if s.get("id") == "plan")
    r = plan["run"]
    r = _una(r, """if [[ "$MODO" != 'Solo comprobar' && "$GITHUB_REF_NAME" != main ]]; then
  echo "::error::Las campañas y el ensayo en seco de la época sólo se lanzan desde main."; exit 21""", """if [[ "$MODO" == 'Comprobar y lanzar' && "$GITHUB_REF_NAME" != main ]]; then
  echo "::error::Las campañas sólo se lanzan desde main."; exit 21""")
    r = _una(r, """[[ "$MODO" != 'Ensayo en seco de la época' || "$EPOCA" == true ]] || { echo "::error::El ensayo en seco de la época pide ids nacNN_hAAAA_MM (p. ej. nac22_h2019_11)."; exit 22; }
""", "")
    r = _una(r, """[[ "$MODO" == 'Comprobar y lanzar' || "$MODO" == 'Ensayo en seco de la época' ]] ||""", """[[ "$MODO" == 'Comprobar y lanzar' ]] ||""")
    r = _una(r, """[[ "$MODO" != 'Ensayo en seco de la época' ]] || echo '[]' > resto.json  # una sola fila: la comprobación no lanza el resto
""", "")
    plan["run"] = r
    # historico_prueba: pasos de evidencia y el `if` de subir
    pasos = jobs["historico_prueba"]["steps"]
    nombres = [s.get("name", "") for s in pasos]
    for n in ("Distritos de su época (ensayo) - entorno (versiones)", "Distritos de su época (ensayo) - huellas de las fuentes"):
        assert nombres.count(n) == 1, n
        pasos.remove(next(s for s in pasos if s.get("name") == n))
    subir = next(s for s in pasos if s.get("name") == "Distritos de su época (ensayo) - subir el producto a R2")
    subir["if"] = "${{ env.EPOCA == 'true' && github.event_name != 'pull_request' }}"
    # resultado
    paso = next(s for s in jobs["resultado"]["steps"] if s.get("name") == "Resultado de la campaña")
    r = paso["run"]
    r = _una(r, """if [[ "$MODO_BOTON" == 'Ensayo en seco de la época' && "$HISTORICO" != true ]]; then  # 1.5.3: un verde solo puede significar que el ensayo corrió
  echo "::error::El ensayo en seco de la época no corrió: pide una elección histórica (p. ej. «generales 2019-11») y un id nacNN_hAAAA_MM."; exit 1
fi
""", "")
    r = _una(r, """if [[ "$MODO_BOTON" == 'Solo comprobar' ]]; then""", """if [[ "$MODO_BOTON" != 'Comprobar y lanzar' ]]; then""")
    r = _una(r, """  if [[ "$MODO_BOTON" == 'Ensayo en seco de la época' ]]; then echo "Ensayo en seco de la época terminado: pasó entero (fuentes, cadena y producto)."; exit 0; fi
""", "")
    paso["run"] = r
    return d
