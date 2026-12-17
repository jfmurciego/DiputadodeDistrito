"""T-531 (P40 1.15.2): quita de la P40 los pasos que empaquetan y validan el paquete de datos abiertos (modifica `d`)."""

LINEAS = ("python motor/herramientas/paquete_datos_abiertos.py empaquetar /tmp/site-candidate/datos",
          "python motor/herramientas/paquete_datos_abiertos.py validar /tmp/site-candidate/datos")


def deshacer_p40(d: dict) -> dict:
    n = 0
    for j in d["jobs"].values():
        for s in j.get("steps", []):
            if "run" in s:
                ls = s["run"].split("\n")
                k = [l for l in ls if l.strip() not in LINEAS]
                n += len(ls) - len(k)
                s["run"] = "\n".join(k)
    assert n == 2, f"faltan las líneas de T-531 en la P40 ({n})"
    return d
