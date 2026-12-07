# Autorización de campaña 2026-12-01_cierre-de-frentes

VERSIÓN: 1.0.1
FECHA: 2026-12-01
ESTADO: VIGENTE hasta 2026-12-08 23:59 (frase del propietario en el chat del Operador; no se hereda)
CAMBIOS: 1.0.1 — pasa de BORRADOR a VIGENTE y anota las frases literales del propietario con su hora aproximada. 1.0.0 — ficha nueva (borrador).
MOTIVO: D-243 (el propietario quiere los frentes abiertos en verde sin más preguntas) y su frase en el chat del Operador del 01-12.
ANTERIOR: legacy/docs/autorizaciones/2026-12-01_cierre-de-frentes_v1.0.0.md

- Decisión: D-52 (autorización por campaña) y D-243. Chat del Operador: session_01KQDtFu6q11dDZsn1qikKDd.
- Frase literal del propietario (01-12, antes de que existiera la ficha): «Autorizo la campaña "cierre de frentes" (D-243) hasta el 08-12: regeneración completa de los mapas de 2026 (Tarragona, Madrid, Barcelona y todas las olas, solo mapas), ejecuciones de prueba de workflows y R2, borrado de ejecuciones de lo retirado, publicación de la web y paso a Cloudflare. Tope: 70 % del gasto semanal; un reintento por paso ante fallos transitorios, incluidos los errores 5xx de GitHub. Fuera: borrar datos de R2 y cambiar ajustes del repositorio. Ante un fallo no transitorio, parar ese paso, encargar el arreglo y seguir con el resto sin preguntarme.»
- Frase para dar por vigente esta ficha (01-12, ~10:15 Europe/Madrid, chat del Operador): «Autorizo la ficha 2026-12-01_cierre-de-frentes».
- Frase adicional (01-12; la hora exacta no se conserva, entre las ~10:15 y las 11:00 Europe/Madrid): «Autorizo borrar las ejecuciones de los workflows retirados de main hasta el 08-12: "P00 Campaña — Elección", "P90 Automático — Fusión automática", "P90 Automático — Revisor de PR", la "P00 Campaña" antigua, "P00 Campaña — Gestor", "P00 Campaña — Legislatura", "P00 Campaña — cadena de un territorio" e "Interno · P40 Puerta de validación". Cada uno solo después de que su fichero haya salido de main. Un reintento ante errores 5xx de GitHub. Fuera: cualquier otro workflow y R2.» (la «P00 Campaña» antigua es `ejecucion-completa-proyecto.yml`; la nueva, `p00-campana.yml`, no se borra).
- Frase adicional (01-12; la hora exacta no se conserva, hacia las 13:30 Europe/Madrid): «Autorizo subir a R2 el ZIP del callejero del INE para "Busca tu distrito".» (la subida la hizo el propietario a mano).
- Fecha y hora de la frase (Europe/Madrid): 01-12 ~10:15 (las horas son aproximadas).
- Caducidad: 2026-12-08 23:59 (Europe/Madrid).
- Gasto semanal al autorizar: se mide con `metricas_proceso.py` al dar la frase y se anota aquí. Tope de la campaña: **70 % de 15.000 min = 10.500 min/semana acumulados** (contando lo ya gastado); al llegar, parar y avisar. Medida del 01-12: 1.632 min (10,9 %) en la comprobación de la P00 y 5.112 min (34,1 %) en la medición completa del 00:36Z; el Operador toma la mayor de las dos mientras no se aclare la diferencia (ventana de la semana).

## Qué se hace (frentes, en este orden; cada uno es un paso independiente)
| # | Frente | Cómo | Parada propia |
|---|---|---|---|
| 1 | Regeneración de los mapas de 2026, solo mapas, sin publicar | `p00-campana.yml`: «Solo comprobar» y luego «Comprobar y lanzar», `inicio` = «Regenerar desde la fuente acreditada», `publicar` = no. Orden: Tarragona (nac43), Madrid (nac28), Barcelona (nac08) como pilotos de uno en uno; después las olas del plan, con un solo P00 vivo a la vez | Un territorio que falla de forma no transitoria se aparta; los demás siguen |
| 2 | Pruebas de workflows y R2 | Solo ejecuciones de prueba sin efectos públicos que el plan asigne al Operador (p. ej. «Solo comprobar», P40 «Solo el sitio» de la ficha `2026-12-01_corte-cloudflare-preparacion`) | Primer fallo no transitorio del paso |
| 3 | Borrado de ejecuciones de lo retirado | Solo las de procesos retirados del inventario de T-585 (olas 2 y 3), con su lista por proceso añadida a la ficha de la ola antes de borrar. La ola 1 (12.514) sigue amparada por su ficha y su frase del 30-11 | Un proceso vivo o una cifra mayor que la del inventario: parar |
| 4 | Publicación de la web | Una P40 «Solo el sitio» por paso de la lista de corte (R4 y la segunda de D4), no publicación de mapas | R2_SUBIDA_FALLIDA o R2_SIN_BUCKET: parar |
| 5 | Paso a Cloudflare | Solo lo que la lista de corte asigna al Operador (`O`). Los pasos `P` (DNS, dominios, reglas) son del propietario a mano. Condiciones: R3 fusionado, D1-D4 contestadas por el propietario, `main` en verde | Cualquier incidencia de D4: parar y volver atrás según C5 |

## Topes
- Gasto: 70 % semanal acumulado (10.500 min). Al 70 %, parar todo y avisar.
- Reintentos: **uno por paso** ante fallo transitorio (429, fallo de red, 5xx de GitHub). Un segundo fallo del mismo paso lo convierte en no transitorio.
- Un solo P00 vivo (`CAMPANA_EN_CURSO`); antes de cada lanzamiento, «Solo comprobar» y `main` en verde.

## FUERA
Borrar datos de R2; cambiar ajustes del repositorio, de entornos, secretos o variables; el clic del entorno `produccion`; fusionar PR `no-automerge`; cambiar DNS, Pages o dominios desde la nube; publicar mapas o el visor (la publicación de la web es la P40 del sitio); cualquier borrado distinto del frente 3; relevo de motor y poda del archivo ARC.

## Nota sobre «FUERA siempre» (README)
Borrar ejecuciones y publicar figuran ahí. Esta ficha los recoge solo porque la frase del propietario los nombra de forma expresa; la lista siguen sin poder recortarla las fichas. Si el propietario prefiere que cada borrado o publicación lleve su frase propia, basta con decirlo y se quitan de los frentes 3 y 4.

## Parada y encargo
Ante un fallo no transitorio: parar **ese paso**, no relanzarlo, escribir la causa en una línea al Coordinador («territorio · run · resultado · causa · siguiente») y encargar el arreglo; seguir con los demás pasos independientes sin preguntar. No cuenta como independiente un paso que depende del fallido (p. ej. las olas tras un piloto fallido de su familia).

## Ejecutado
| Hora | Frente | Workflow y modo | Run | Resultado | Min acumulados | Reintento (n/1) |
|---|---|---|---|---|---|---|

## Cierre
Estado: `EN_CURSO` | `COMPLETADA` | `PARADA` (causa y run) | `CADUCADA`. Último uso: —.
Una línea al Coordinador por run y al cierre; el fichero se actualiza en una PR de documentación del Operador (sin código).
