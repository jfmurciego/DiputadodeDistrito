## 2026-12-03 — T-716 — «Resolver territorio, edición y recorrido» de P20 lee el catálogo de la campaña

**Causa.** Ensayo de cadena de T-715: en la ruta «generar» de `p20-distritos.yml`, el paso «Resolver territorio, edición y
recorrido necesario» hacía `resolve --mode generation` sobre el catálogo de main (exige generación habilitada o producto
previo). Un territorio sin producto previo y no habilitado en main (pendiente o sin preparar) paraba con «No existe opción
generation única» antes de la puerta de T-698, que ya lee el estado de la campaña. No se vio en la campaña real porque todas
las provincias tenían producto; podía afectar a Toledo (nac45) y Las Palmas (nac35) en la ronda final.

**Cambio.** `p20-distritos.yml` 1.0.13 (copia 1.0.12 en `legacy/workflows`): en campaña el paso construye la vista de T-698
(`campana_registro.py vista`, orden <21) y resuelve con `--catalog` sobre `ruta_en_vista` del catálogo y del contrato; el id
del territorio (llega como nombre) sale de `lookup` (identidad, no estado). Sin campaña, igual que la 1.0.12; en campaña sin
capturas del territorio, 26 `P20_VISTA_CAMPANA_VACIA`. Sin lógica nueva: mismas funciones que la puerta.

**Pruebas.** `tests/test_t716_resolver_catalogo_campana.py` (~66 s): cadena real P11 → P11 PENDING → P24 y el paso real; el
paso de la 1.0.12 cae en pendiente y sin preparar (rojo) y el nuevo pasa y llega a la puerta de T-698 (verde); las 52
provincias en una P00; sin campaña idéntico a la 1.0.12; vista vacía. Peso 70 s en `tiempos_ci.json`.

**Regla 2, pendiente.** `_reutilizable-puerta-validacion` (lee `contract_path` de main): pendiente: T-655, después de las 52
(Toledo y Las Palmas tienen contrato en main). Decisión del Planificador.

**Revisión.** Captura que toque el contrato sin el catálogo: no se da (P11, P11 PENDING y P24 capturan ambos); la prueba lo exige.

**Riesgos.** En campaña el `validate` del catálogo de main sigue igual (el de la vista no se valida: sus ficheros no están
completos en la carpeta de la vista). Cambia el YAML de P20, no la huella de implementación. Choca en versión con #1305
(T-704A) y T-715: se fusiona `origin/main` y se sube la siguiente versión cuando entre alguno.
