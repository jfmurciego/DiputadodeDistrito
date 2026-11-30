# T-577 · Cadena local de Soria (nac42) y Tarragona (nac43) con el exacto a un hilo y el pulido

VERSIÓN: 1.0.0 · FECHA: 2026-11-30 · ESTADO: informe de medición (solo lectura; nada lanzado ni publicado)

## Qué se probó
Código: rama de la #1068 (`77ba350`, pulido) con `origin/main` (`906d6ba7`, exacto a un hilo #1061) fusionados **en local**
(sin empujar a esa rama). Entorno: `requirements.lock` + cadenas (`gerrychain`, `networkx`, `rustworkx`, `scipy`) y
`requirements-exacto.lock` con `--no-deps`; ningún candidato salió con `ModuleNotFoundError`. 4 núcleos; Soria y Tarragona
solapadas solo los primeros 2 s.

Procedimiento (equivale a lo que hace P20 con `procedimiento.sh` y la etapa M06 de motor 2): fuentes con
`bateria_motor entradas --desde-fuente` (M01-M03), unidades internas, M04, M05, M06, `ddd_motor2.produccion competir`
(P30), M06 rehecho con el plan ganador y `verificar`; después paquete electoral 2023 (release
`fuente-infoelectoral-02202307` → `fuente_infoelectoral_mesas convert` → `adaptador_minsait_csv` →
`validar_paquete_electoral --materialize` → `materializar_contrato_electoral_runtime`) y M07/M08.

## Resultado por territorio (segundos, reloj de pared)
| Etapa | nac42 Soria (K=1) | nac43 Tarragona (K=7) |
|---|---|---|
| Fuentes (adquisición espejo + M01 + M02 + M03) | 8,3 + 1,0 + 1,4 + 0,7 | 11,2 + 1,3 + 2,1 + 0,9 |
| Unidades internas / M04 / M05 / M06 | 0,1 / 1,7 / 1,4 / 0,9 | 0,1 / 4,5 / 2,6 / 1,7 |
| P30 competición | 1,8 (13 candidatos válidos) | **625,8** (14 válidos; exacto 165,6 + pulido 448,1) |
| M06 rehecho + verificar | no hace falta | 1,6 + 0,1 |
| Paquete electoral (`validar`) | READY_PACKAGE | READY_PACKAGE |
| M07 / M08 | PASS (1 distrito) / OK | PASS (7 distritos, 0 votos sin asignar) / OK |

- **nac42:** ganador `canonico` (empate de plan con vigente y todos los demás; huella `1a0051e108d3…`). **El exacto y el
  pulido son `NO_APLICA`: K=1 está fuera de 2..4 (exacto) y no hay pares de distritos (pulido).** Soria (nac42) no ejercita
  el exacto; si se quiere probar el exacto sobre Soria hace falta `congreso350_soria` (K=2), que no se ha medido.
- **nac43:** ganador `pulido` (`P30_GANA_OTRO_PLAN`), 161 secciones cambiadas respecto al M05; huella del resultado
  `2238549c1357…`. **Composición del candidato ganador `15b3f2286b60…` = la de la medición de T-562 (criterio cumplido).**
  Frontera 384,9 km (pulido, 5 mejoras en 39 subproblemas, `OPTIMO_LOCAL`, 184 átomos, 319,6 s deterministas) frente al
  exacto (etapa `partidas` FEASIBLE, `MEJOR_VALIDO`), desvío máximo 0,1410 en ambos, 0 fuera de tolerancia, 0 duras.
  `verificar`: M06 = plan ganador (`igual_al_ganador=true`) y M05 restaurada (`m05_restaurada=true`).
  Nota para quien compare: el sha256 del CSV final de M06 (`0957022c…`) no es el del CSV del candidato (`15b3f2286b60…`):
  M06 renumera las etiquetas de distrito; lo que se compara en la prueba es el campo `composicion_sha256` del candidato
  ganador en `COMPETICION.json`.

## Puertas
Evaluadas en local: reglas de M05/M06 y `verificar` (arriba); paquete electoral `READY_PACKAGE` (identidad con el contrato,
`provenance_hash_matches_contract=true`); M07 `PASS` con reconciliación; M08 sin distritos ausentes.

No evaluables en local (necesitan Actions, artefactos o secretos):
- certificación `certificar_ejecucion` (exige estado de producción, auditoría geométrica del run, manifiesto y
  `workflow_run_id`); `manifest_generacion_territorial`; promoción de catálogo y `registrar_en_main`;
- puerta electoral 03→04 con evidencia durable del run y el paquete P10 archivado (aquí se construyó el paquete a mano
  desde el release, no desde P10);
- construcción de la imagen Docker de M01-M06 y comprobación `pip freeze` antes/después (aquí pandas 2.3.2 y
  geopandas 1.1.1 del lock; el runner usa Python 3.13 de P30);
- archivo en R2 (`archivo_origen`), persistencia de evidencia y publicación (no se tocó nada).

## Avisos y riesgos que aparecerían en el runner
1. **Tiempo de nac43: 625,8 s (10,4 min) frente a 8 min esperados** en la ficha `2026-11-29_regeneracion-exacto-un-hilo`
   (479 s en T-562 con 4 procesos a la vez). Aquí no había competencia de CPU apreciable, así que la diferencia no es de
   carga; el pulido (448 s) es el 72 %. Si la parada del Operador es «tiempo esperado», 8 min **no basta**; con 10 min de
   tope por competición, el margen es de 0,4 min. Conviene fijar la parada de nac43 por encima de 12-15 min o aceptar
   que el runner la pare.
2. Las huellas de las fuentes locales no coinciden con las del contrato (`igual_contrato=false` en `65034.csv.zip` de
   nac43 y en `seccionado_2023.zip` de ambos): en local se usa la copia nacional verificada (sha256 `7a15e700…` el
   seccionado 2023, coincide con `orchestracion/fuentes_r2.json`), no el OGC del INE que usa P10. La composición de
   nac43 es idéntica a la medida por T-562, así que no afecta al mapa, pero la prueba del runner depende de que P10 deje
   el paquete con la huella del contrato.
3. Sin avisos ni errores en los logs de M01-M08 ni de la competición (`avisos: []` en todos los candidatos).
4. El paquete electoral sale de `adaptador_minsait_csv` con `--production-eligible --source-class official`; en el
   runner pasa por P10 y su contrato de fuente: si P10 no tuviera el paquete vigente de 2023 (retención de 30 días,
   `.claude/rules/diagnostico-local.md`), se bloquea antes de M07.

## Lecciones de procedimiento
- `bateria_motor entradas --desde-fuente` pide **todas** las ediciones de seccionado (2023, 2024, 2025) y `65034`; sin
  R2 hay que bajar `seccionado_2023.zip` y `seccionado_2024.zip` de ine.es (verificando el sha256 del índice) a una
  carpeta y apuntar `DDD_ESPEJO_DIR`; el 2025 y el 65034 salen de `inputs/partes`.
- `validar_paquete_electoral` solo escribe `.ddd-electoral-runtime/<t>/<año>/` con `--materialize`; sin él M07 falla con
  «contrato electoral no encontrado».
- Todo lo generado (`inputs/65034.csv.zip`, `inputs/_nacional`, `inputs/seccionado_2023.zip`, `.ddd-electoral-runtime`,
  contratos `*_runtime.yaml`) queda sin ignorar: se borró antes de la PR; no se hizo `git add -A`.
