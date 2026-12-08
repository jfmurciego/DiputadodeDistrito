"""T-637 (P90 1.7.4): quita en memoria RUTAS_ROBOT_CON_PRUEBAS y su comprobación del paso «Decidir qué puertas por rutas
corresponden», para comparar con las copias congeladas (`test_t366`, `test_t379_2a`, `test_t556`). Lo aplica `pruebas/tests/_t583.deshacer`
antes que nada (es lo más reciente). Si el texto añadido no está exactamente, falla."""
import copy

AÑADIDO = '''            # T-637: un contrato territorial o una declaración de fuentes (p. ej. el cierre de una campaña) cambian lo que leen los
            # tests: aunque estén en RUTAS_ROBOT (D-249, para la captura), el push corre la batería completa (como D-147).
            con_pruebas="$(grep -E "$RUTAS_ROBOT_CON_PRUEBAS" <<<"$files" || true)"
            if [[ "$robot" == true && -n "$con_pruebas" ]]; then robot=false; echo "::notice::Push de robot con contrato o declaración de fuentes: suite completa. Rutas: $con_pruebas"; fi
'''


def deshacer(p90):
    p = copy.deepcopy(p90)
    pasos = [s for j in p["jobs"].values() for s in j.get("steps", [])
             if s.get("id") == "f" and "RUTAS_ROBOT_CON_PRUEBAS" in (s.get("env") or {})]
    assert len(pasos) == 1, "falta RUTAS_ROBOT_CON_PRUEBAS (T-637)"
    paso = pasos[0]
    del paso["env"]["RUTAS_ROBOT_CON_PRUEBAS"]
    añadido = "\n".join(l[10:] for l in AÑADIDO.splitlines()) + "\n"  # el `run` del YAML va sin la sangría del bloque
    assert paso["run"].count(añadido) == 1, "la comprobación de T-637 no está exactamente"
    paso["run"] = paso["run"].replace(añadido, "")
    return p
