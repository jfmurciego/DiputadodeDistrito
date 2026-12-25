## 2026-12-25 — P20 — «P24 Preparar unidades internas» de aut03 y aut11 vuelve a encontrar el zip M01

**Causa.** En la campaña 50839929593, aut03 y aut11 caían en «P24 Preparar unidades internas» con `FileNotFoundError: territorios/aut03/.cache/…/aut03_2025_m01_secciones_poblacion.geojson.zip`. El zip existía (M01, M02 y M03 lo leyeron). El paso lanzaba `preparar_unidades_internas.py` con `-w /app`, pero desde T-754 las rutas del contrato (`territorios/<id>/.cache/…`) son relativas a `motor/`. La rama `physical_components` ya usaba `-w /app/motor`. Por eso las dos medidas de P38 no pudieron hacerse en aut03 y aut11 (ni en control).

**Cambio.** `p20-distritos.yml` 1.1.2: la rama sin `physical_components` usa `-w /app/motor`. Copia anterior en `legacy/`. No toca el motor ni su huella.

**Pendiente.** Repetir la medición de aut03 y aut11 (lanzar es del Operador).
