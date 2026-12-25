<!--
PROYECTO: Diputado de Distrito
VERSIÓN: 1.1.1
NOMBRE DE VERSIÓN: Guion del motor P21-P32
FECHA: 2026-12-18
ESTADO: vigente (solo lectura del código de main)
CAMBIOS: 1.1.1 — discrepancias 2 y 5 de la tabla del §4 marcadas como corregidas en M08 (M-A5-10; M01 y M02, M-A2-02). 1.1.0 — notación P (FRAMEWORK §fases) en lugar de M01-M08. 1.0.0 — fichero nuevo (T-776).
MOTIVO: T-776: un guion único del motor con esquema, orquestación y lista de discrepancias entre código y documentos. 1.1.1: el documento de M08 ya es genérico y declara su versión.
ANTERIOR: archivo/legacy/docs/GUION_MOTOR_v1.1.0_20261218.md
ANTERIOR (1.1.0): archivo/legacy/docs/GUION_MOTOR_v1.0.0_20261211.md
-->
# Guion del motor (P21-P26, P31-P32 y Deslinde)

**Tarea:** T-776 (solo lectura; no toca motor, huellas ni workflows)
**Verdad:** el código de `main` (aff6ac29). Contrastado con `documentacion/MODULOS/` y `documentacion/ARQUITECTURA/`.

## 1. Esquema visual

```
 PREPARACIÓN (P21-P23; reutilizable por clave de preparación)
 ┌────────────┐   ┌────────────────┐   ┌──────────────┐
 │ P21 7.3.1  │──▶│ P22 7.5.0      │──▶│ P23 7.6.0    │
 │ secciones  │   │ aristas        │   │ grafo        │
 │ + población│   │ (touches,      │   │ nodos+aristas│
 │ + geometría│   │  shared_border)│   │ + validación │
 └────────────┘   └────────────────┘   └──────┬───────┘
                                              │
 CANDIDATO CANÓNICO (P24-P25)                 ▼
 ┌─────────────────────┐   ┌────────────────────────────┐
 │ P24 7.8.0 (motor    │──▶│ P25 7.8.9                   │
 │ 7.6.8): formación   │   │ reparación + pulido        │
 │ por provincia,      │   │ (escalera D-268, exenciones│
 │ Deslinde, escalera  │   │ de suelo y techo)          │
 └─────────────────────┘   └─────────────┬──────────────┘
                                         ▼
 CONSOLIDACIÓN Y COMPETICIÓN (P26, job P26 de P20)
 ┌──────────────────────────────────────────────────────┐
 │ P26 7.2.5: catálogo, composición, GeoJSON de distritos│
 │ + `motor/ddd_motor2` (Deslinde): canónico +   │
 │ N cadenas ReCom «ponderado» + mapa vigente; gana D8;  │
 │ si gana otro plan, reescribe district_id y vuelve a   │
 │ consolidar. Escribe P30.json y COMPETICION.{json,md}  │
 └─────────────────────────┬────────────────────────────┘
                           ▼
 AUDITORÍA (P27)  ──▶  ELECTORAL (P30; P31-P33)
                       ┌────────────────┐   ┌────────────────┐
                       │ P31 7.4.0      │──▶│ P32 7.3.0      │
                       │ votos→distritos│   │ unión por      │
                       │ (contrato de   │   │ district_id    │
                       │ elección)      │   │ → producto     │
                       └────────────────┘   └────────────────┘
```

## 2. Qué hace cada módulo (según el código)

| Módulo | Código | Entrada | Salida | Para (`SystemExit`) si |
|---|---|---|---|---|
| P21 | 7.3.1 | seccionado, población, contrato (tabla de equivalencias, comarcas opcional) | secciones con población y geometría | seccionado sin campo de sección; código cambiado sin fila 1:1 de la tabla oficial; población sin geometría |
| P22 | 7.5.0 | GeoJSON de P21 | `adyacencias.jsonl` (`u`, `v`, `edge_type`, `shared_border_m`); huecos y puentes del contrato | sin CRS; no reproyecta; predicado no soportado; puentes sin acreditación |
| P23 | 7.6.0 | P21 + P22 | `grafo.json` (nodes, edges) | sin nodos; nodos sin aristas; faltan `id_field` o `pop_field`; componentes administrativos incoherentes |
| P24 | 7.8.0 (motor 7.6.8) | grafo, geometría, K, apportionment, semilla, contrato | semillas por sección con `ddd_unit_id`, informe, certificado de la escalera | `ddd_unit_id` no escalar, distrito desconectado, política de pasarela desconocida |
| P25 | 7.8.9 (base 7.4.x) | salida de P24, grafo | asignación optimizada, informe poblacional | unidad multivaluada o nula, población ausente en el grafo, motor base no cargable |
| P26 | 7.2.5 | salida de P25 (o del plan ganador) | resumen, catálogo, composición, GeoJSON de secciones y de distritos | ZIP sin GeoJSON, columna ausente, id duplicado, `distritos != expected_districts` (estricto por defecto) |
| P31 | 7.4.0 | secciones P26 + `election_contract` | votos y escaños por partido y distrito, informe | checksum, territorio o adaptador incorrectos; partido desconocido; sección no declarada; votos distintos de los declarados |
| P32 | 7.3.0 | distritos P26 + resumen P31 | GeoJSON final de distritos con resultados | distrito sin resultado no declarado; geometría distinta de P26 |

Reglas que cruzan módulos: P25 y P26 no cambian el número de distritos; P26 no corrige población ni contigüidad (si pudiera, se perdería la trazabilidad); la elección no interviene en las fronteras; los límites (K, suelo, techo, tolerancia) salen de `ddd_core.config.hard_limits`, no de constantes.

## 3. Orquestación

Correspondencia (D-165, `PLAN.md`): `01`→P21, `02`→P22, `03`→P23, `04`→P24, `05`→P25, `06`→P26, `07`→P31, `08`→P32; P27 es la auditoría y P33 la puerta. Los ficheros de `motor/modulos/` conservan su nombre numérico.

1. **P20** (`p20-distritos.yml`), jobs en orden: interfaz → resolver contrato y tramo → entrada → verificar datos (P21) → `m01` (P21) → `m02` (P22) → `m03` (P23) → unidades internas (P24) → evidencia previa → `m04` (P24) → `m05` (P25) → `m06` (P26, incluye la competición de Deslinde con `motor: motor2`, que es el valor por defecto) → `auditoria` (P27). Cada tramo se puede reanudar desde un punto de control; la clave de preparación y las huellas (`huellas.md`) deciden qué se reutiliza.
2. **P30** (`p30-resultados-electorales.yml`): P31 y P32 con el contrato de elección; no cambia fronteras.
3. **Competición de Deslinde** (`motor/ddd_motor2/produccion.py`, `competir.py`): canónico (P24+P25) + cadenas «ponderado» + mapa vigente; gana la clave lexicográfica D8 (`naturalidad_clave.py`: fuera de tolerancia, exceso del desvío sobre 8 %, partidos judiciales, comarcas, frontera cortada, desvío máximo, huella). Falla cerrada sin `PYTHONHASHSEED=0`.
4. **P80** (`p80-verificacion-motor.yml`): motor vigente (D8 y 10 cadenas), motor anterior (batería 7.4.4), comparar con el publicado (`comparar_particion_p30.py`) y huellas del motor (`comparar_huellas_motor.py`).

## 4. Discrepancias encontradas

Ordenadas por importancia. Ninguna se corrige en esta PR.

| # | Dónde | Documentación dice | El código hace | Efecto |
|---|---|---|---|---|
| 1 | `MODULOS/M04` («Propósito», «R012», «Validaciones duras») | exactamente K=67, 11/7/49 de Huesca, Teruel y Zaragoza | K y reparto salen del contrato y de `hard_limits`; el código no contiene 67 | El documento describe el piloto de Aragón como si fuera la regla general |
| 2 | `MODULOS/M04` (corregidos: M01 y M02, M-A2-02; M08, M-A5-10) | 1.463 secciones, ficheros `aragon_2025_*` | multi-territorio; los nombres y recuentos salen del contrato | Igual que el anterior: ejemplos de Aragón presentados como contrato |
| 3 | `MODULOS/README.md` («Regla de geometrías») | las geometrías pesadas se conservan «como artefactos M01–M08 de la ejecución de Actions» | los artefactos de Actions se sustituyeron por R2 (T-598a, D-233/D-242) | Un lector buscaría los productos en el sitio equivocado |
| 4 | `MODULOS/README.md` («Regla de preparación reutilizada») | preparación vigente `a9d5cbb1…` de «GitHub Run #3» | la clave de preparación se calcula por territorio (`calcular_clave_preparacion.py`) | Dato histórico de Aragón presentado como vigente |
| 5 | `MODULOS/M08_PRODUCTO_FINAL.md` | corregida (M-A5-10): declara versión 1.1.0 y el código M08 7.3.1 | código 7.3.1 | Antes: sin cabecera de versión mientras M01-M07 sí la declaran (R015 exige que los documentos la declaren) |
| 6 | `MODULOS/README.md` («Deslinde 1.0») frente a P20 | la ruta `motor=m05` está retirada | P20 aún acepta la entrada `motor` (`m05` o `motor2`, por defecto `motor2`) | Entrada viva de una ruta retirada; conviene confirmar que `m05` falla o se ignora (no lo he ejecutado) |
| 7 | Nombres | los documentos de `MODULOS/` y los ficheros `motor/modulos/01_…08_…` conservan los nombres M01-M08 | la notación vigente es la P (D-165) | No es un error de código; los documentos de `MODULOS/` aún no usan la notación P |
| 8 | `ARQUITECTURA/FRAMEWORK_AGENTES_Y_ESTRUCTURA.md` (tabla de fases) | M07 y M08 son P40 (workflow 04) | D-165 los renombra P31 y P32 (puerta P33) | El FRAMEWORK no refleja D-165; la tabla de fases está desfasada |

No encontrado: ningún módulo contradice a su documento en la versión (P21 7.3.1, P22 7.5.0, P23 7.6.0, P25 7.8.9, P26 7.2.5, P31 7.4.0 coinciden; P24 documenta hasta la escalera y el plan con escalera de T-687).

## 5. Lo que no he comprobado

- No he ejecutado ningún módulo ni test; todo sale de leer el código y los workflows.
- No he leído línea a línea P25, P31 y el motor de P24 (4.093 líneas de módulos más `ddd_core`): las validaciones de la tabla son las que paran con `SystemExit` en los puntos de entrada.
- Del «informe de normalidad»: hay `motor/ddd_motor2/naturalidad*.py` (informe y mapas de naturalidad). Puede ser lo más cercano que existe; no lo he evaluado.
