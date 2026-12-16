# T-760 — Poda de R2: clasificación, orden preparada y regla de ciclo de vida (solo propuesta; no se ha tocado R2)

Fuente: inventario del P74 del 2026-12-12 (run 48911502145, job 150427779948; 5.131 objetos, 35,125 GB), versionado aquí como `inventario_r2_20261212.csv`. No hay acceso a R2 desde esta sesión y no se ha usado: todo sale de ese inventario y de las citas del repositorio. La herramienta es `motor/herramientas/clasificar_r2.py` (solo lectura); resultado completo en `clasificacion_r2_20261212.csv`.

## Resultado: hoy no hay nada que borrar con las reglas vigentes
El 31,2 GB de T-760 es anterior a la ola 2 (ejecutada el 09-12: 155 claves, 8,285 GB, `informes/podado_20261209T133200Z.json`). Con lo que queda, BORRAR = **0 objetos, 0 GB**:

| Grupo | Objetos | GB | Decisión | Motivo |
|---|---:|---:|---|---|
| `arc-e/paquetes-p10` | 142 | 11,106 | CONSERVAR (bloqueado) | citados por contratos; D-198 exige antes las 120 copias por edición (hoy 0 en R2) |
| `ci-productos` de 5 runs citados (47528751282, 47542153579, 47557396352, 47598808416, 47713023418) | 560 | 10,561 | CONSERVAR | citados por MANIFEST, catálogo o `archivo_r2.json` |
| `arc-p/m06` sin copia en Release | 196 | 5,894 | CONSERVAR | única copia |
| `archivo` (`<territorio>/<run>/ddd-*`) | 1.165 | 2,282 | CONSERVAR | en `archivo_r2.json` (1.030) o sin manifiesto (135, 0,004 GB: revisar) |
| `fuentes/`, `interno/`, `mapas/`, `arc-e/fuentes` | 1.537 | 2,298 | CONSERVAR | protegidos (D-188) |
| `versiones-web` (2 versiones) | 4 | 1,888 | CONSERVAR | las dos más recientes |
| `ci-productos` de menos de 14 días | 630 | 0,734 | CONSERVAR | recientes |
| resto (carpetas `nac*`, `aut*`, `congreso*`…) | 897 | 0,364 | CONSERVAR | prefijo no clasificado |

Candidatos futuros, sin borrar hoy: (1) los 5 runs de `ci-productos` (10,56 GB) en cuanto dejen de citarse (un MANIFEST o el catálogo apuntará a un run más nuevo tras la regeneración); (2) P10 si se cumple D-198. Lo que más pesa (P10 y `arc-p/m06` único) es irrecuperable o caro de regenerar: no se propone podarlo.

## Orden preparada (NO ejecutar sin la puerta `irreversible`, D-290)
No hay lista que ejecutar hoy (`--ola-borrar` sale vacía). Cuando haya filas BORRAR:
1. Con un inventario nuevo (P74 Listar, solo lectura): `python3 motor/herramientas/clasificar_r2.py --inventario <inv.csv> --salida clasificacion.csv --ola-borrar ola3_borrar.csv`.
2. Revisar `ola3_borrar.csv` y guardarlo en `archivo/docs/ESTUDIOS/T145_PODA_R2/`. Faltan dos cambios que no hago aquí (ficheros compartidos): que `podar_r2.py` apunte a la lista nueva (hoy `LISTA = ola2_borrar.csv`) y fijar su sha256 en `SHA256_APROBADO.txt` y `p70_resolver.py` (esa fijación es la aprobación).
3. «P70 Archivo» · P73 Podar, con `simular` marcado; si no hay desajustes, frase del propietario en el chat Operador, `simular` desmarcado y las dos puertas de GitHub. `podar_r2.py` verifica tamaño, ETag y citas de cada fila y no borra nada si hay un solo desajuste.

## Regla de ciclo de vida de 14 días (tema 4 del tablero) — propuesta
- **Qué.** Expiración a 14 días del prefijo `ci-productos/territorial/` (el 99,99 % de `ci-productos`: 11,29 GB de 11,29). Más: abortar subidas multiparte incompletas a los 7 días.
- **Aviso que lo condiciona.** R2 filtra por prefijo, no por cita: hoy 10,56 GB de ese prefijo (5 runs de 12-05 a 12-07) están **citados** y tienen más de 14 días; la regla los borraría. Antes de activarla: o se regeneran y se citan runs nuevos, o se copian los citados a un prefijo fuera de la regla (`interno/ci-vivos/`; escritura, necesita permiso). Recomendación: activarla solo cuando ningún run citado tenga más de 10 días.
- **Orden prevista (sin ejecutar).** `aws s3api put-bucket-lifecycle-configuration --bucket ddd-research-archive --endpoint-url https://<cuenta>.r2.cloudflarestorage.com --lifecycle-configuration file://ciclo.json`, con `{"Rules":[{"ID":"ci-productos-14d","Status":"Enabled","Filter":{"Prefix":"ci-productos/territorial/"},"Expiration":{"Days":14}},{"ID":"multiparte-7d","Status":"Enabled","Filter":{"Prefix":""},"AbortIncompleteMultipartUpload":{"DaysAfterInitiation":7}}]}`. Es una acción irreversible sobre datos futuros: lleva la puerta `irreversible`.
- **Coste estimado** (tarifa estándar de R2, 0,015 USD/GB-mes con 10 GB gratis; a verificar con la factura): hoy 35,1 GB = 0,38 USD/mes. Sin regla, una campaña de 71 territorios añade unos 103 GB (medido en el tablero, 1,45 GB por territorio): tras 3 campañas, ≈ 345 GB = 5,0 USD/mes y creciendo. Con la regla, el volumen de `ci-productos` se queda en una campaña viva (≈ 103 GB en el pico, 1,4 USD/mes) y vuelve a ~0 sin actividad. Ahorro a 3 campañas: ≈ 3,6 USD/mes. El motivo real no es el dinero sino que 11 GB de CI sin dueño se acumulan; el coste es bajo en cualquier caso.

## Decisión que necesita el propietario
Aprobar (o no) la regla de 14 días sobre `ci-productos/territorial/`, sabiendo que antes hay que resolver los 10,56 GB citados; y confirmar que no se poda P10 ni `arc-p/m06` único.
