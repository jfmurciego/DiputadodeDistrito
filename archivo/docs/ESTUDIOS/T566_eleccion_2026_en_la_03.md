# T-566 · Qué elección lee la 03 la noche del 29-11-2026: A (vigente → 2026) o B (opción aparte)

Estudio de diseño, sin implementación. Decide el propietario. Fecha 2026-11-29. Rama base `origin/main` @ `7514e83`;
la PR #1062 (T-564) aporta el generador de contratos 2026 y la hoja `docs/NOCHE_29-11_HOJA_OPERADOR.md` (§D, §E).

## Qué pasa hoy (con cita)
- P10 solo ofrece `vigente` y `ensayo 2026-11-29` (`.github/workflows/p10-fuentes.yml:105-112`). El ensayo exige el
  contrato Minsait `rehearsal` y sale con `exit 57` con cualquier otro adaptador (`p10-fuentes.yml:787-788`), y no persiste
  (`persist=false`, `p10-fuentes.yml:682-685`). Ningún botón lee los contratos Infoelectoral reales 2026.
- «Vigente» de Congreso = `configuracion/registro_electoral.yaml:23-74` (nac01…nac52, todas `…_2023-07-23`), que leen
  `herramientas/resolver_eleccion_vigente.py:29,120` y la promoción al catálogo (`herramientas/promover_catalogo_operacional.py:101-109,215-217`:
  sin elección registrada igual, la fuente electoral no se registra).
- El catálogo guarda **una** fuente electoral y **un** par por territorio y edición (`promover_catalogo_operacional.py:249-250`;
  `herramientas/consumir_par_fuentes_legislatura.py:205-216`); la 00 consume ese par sin mirar la elección
  (`.github/workflows/ejecucion-completa-proyecto.yml:586-596`) y llama a P10 sin `eleccion` (`ejecucion-completa-proyecto.yml:1186-1194`).
- Ya resuelto y común a A y B: con fecha 2026-11-29 y edición 2025 la 03 aplica sola la tabla 2026→2023
  (`p10-fuentes.yml:911-915`, D-65); el visor y los lectores distinguen elección (`herramientas/registro_publicaciones_visor.py:25-28`,
  T-199/T-201) y por defecto eligen 2023-07-23 (`herramientas/composicion_m06.py:11`, `herramientas/catalogo_procedencia.py:14-15`),
  así que publicar 2026 no pisa lo publicado de 2023.
- Escaños: Cádiz 9→8 y Madrid 37→38 (`configuracion/elecciones_generales_2026.yaml:29,46`); no cambian K ni los distritos
  (el K de DDD vive en los contratos, `elecciones_generales_2026.yaml:8`).

## Requisito previo común
Contratos 2026 fusionados (T-564 `generar --escribir`, hoja §B) y `siglas` con código 0 (hoja §C). Sin ellos, ni A ni B dan resultados.

## Comparación
| | **A · la vigente de las 52 pasa a 2026 (T-92)** | **B · opción «elección 2026-11-29» junto a la vigente** |
|---|---|---|
| Ficheros | `configuracion/registro_electoral.yaml` (52 filas), `configuracion/preparacion_legislatura_vigente.yaml` (52 filas, p. ej. `:291-294`), `configuracion/legislatura_vigente.yaml` regenerado (la CI exige la huella de ambos, `herramientas/legislatura_vigente.py:106-107`); **además** `herramientas/preflight_preparacion_fuente.py:196-205`: con el registro en 2026 la evidencia 2023 lanza `registro electoral obsoleto` y P10 aborta (**probado en local**: nac22 → `rc=2`); debe pasar a «no reutilizable, preparar». Tests que fijan 2023 en nac. Opcional: `legislatura_vigente.py:64,126` sigue citando escaños BOE 2023 | `p10-fuentes.yml` (opción y rama sin Minsait, con persistencia), `ejecucion-completa-proyecto.yml` (entrada `eleccion` hasta P10 y hasta el par), `gestor-campanas.yml` (opción para las 52), `promover_catalogo_operacional.py` (elección fuera del registro y evidencia por elección), `catalogo_preparacion.py` (esquema), `consumir_par_fuentes_legislatura.py` (`resolve_pair` por elección), `resolver_ensayo_electoral.py` o resolver nuevo; tests |
| Workflows | ninguno | tres (P10, 00, Gestor) |
| Qué se publica | M07/M08 2026 de cada provincia sobre los M06 vigentes, junto a 2023 en el visor | lo mismo |
| Qué deja de verse | nada del visor; deja de poder **relanzarse** 2023 por botón (el Gestor «legislatura vigente» pasa a 2026 y el histórico no admite 2023, `herramientas/historico_campana.py:63`); el puntero del catálogo nacNN pasa a 2026 | nada; 2023 y 2026 conviven también en el catálogo |
| Riesgo | bajo-medio: solo configuración + un cambio en `herramientas/`; el camino es el probado en local con Huesca (hoja §E). Punto a fijar con test: la 00 con registro 2026 y evidencia 2023 debe planificar «preparar electoral» y no un `SOURCE_GAP` (`herramientas/resolver_ejecucion_completa.py:512-522,729-731,811`) | alto esta noche: tres workflows y cuatro herramientas compartidas, esquema del catálogo, coordinación de turno |
| Vuelta atrás | `git revert` de la PR **y** de los commits de promoción del bot (el par 2023 sigue versionado en `territorios/nacNN/evidencia/`) | quitar la opción; la vigente no se tocó |
| Lanzamientos | criterio: 1 (00 electoral de una provincia reutilizando M06; dentro, 03 → M07/M08 → puerta 04); las 52: 1 Gestor «legislatura vigente» nacional; ambos bajo **una** frase de ficha D-52; publicar: 1 P40 con **su** frase. Total: 2 frases | igual: 1 + 1 bajo una frase de ficha + 1 P40 con su frase. Total: 2 frases |
| Tiempo de implementación | 1,5–2,5 h + CI (generador de las 104 filas, preflight, tests) | 6–10 h + CI y revisión de workflows |

Descartada (C): el modo «histórico» del Gestor ya hace M07/M08 sobre los M06 vigentes, pero lee otro espejo
(`historico_campana.py:67`, `orchestracion/fuente_nazioenbehatokia.json`) y su puerta exige el CSV del BOE de resultados
(`historico_campana.py:150`), que esta noche no existe.

## Recomendación
**A para esta noche**: no toca workflows, reutiliza el camino ensayado y cabe en el tiempo. B es el diseño correcto a medio
plazo (2023 y 2026 en el catálogo a la vez) y puede seguir después sin bloquear la noche; si se hace B, A no se deshace: basta
con que la vigente vuelva a ser una opción más.

## Criterio de aceptación para la implementación (verificable)
1. Con el ZIP real en el release espejo `fuente-infoelectoral-02202611` y los contratos 2026 fusionados, **un** lanzamiento
   del Operador (00 electoral de una provincia sin cambio de escaños, p. ej. nac22, reutilizando su M06) termina con M07 PASS,
   M08 y puerta 04 verdes; el paquete y el M08 llevan `election_id` `congreso_<prov>_2026-11-29` y `election_date` 2026-11-29.
2. M06 y distritos son los vigentes: el sha256 del M06 consumido es el de `datos_abiertos/INDEX.json` para esa provincia.
3. Nada de 2023 cambia: las entradas 2023 del registro del visor, sus ficheros publicados y `datos_abiertos/INDEX.json`
   quedan byte a byte (diff vacío) tras la ejecución.
4. Contraste: los votos válidos a candidaturas, blancos y nulos de la provincia en M07 igualan **al voto** los totales de la
   circunscripción del propio ZIP de Interior (fichero de totales por circunscripción), y la reconciliación de M07 no deja votos sin asignar
   salvo las secciones partidas, que van enteras al distrito de más población (D-65/D-99).
5. Test previo en local (A): con `registro_electoral.yaml` de nac22 en 2026, `preflight_preparacion_fuente.py --kind electoral`
   devuelve «no reutilizable» con código 0 (hoy `rc=2`) y el plan de la 00 da `run_prepare_electoral=true`.

Objeción (D-216): el «dato oficial» de esta noche es el escrutinio provisional de Interior; el contraste con el BOE solo
será posible cuando se publique, y conviene repetirlo entonces.
