# T-697 — Pasos que ejecutan el motor (M01-M05, motor 2, Deslinde) y dónde corren

Criterio (D-284): el motor corre en la imagen `ddd-production:${{ github.sha }}` (Dockerfile: CPython 3.11.13), la que construye P20.
El test `tests/test_t697_p80_imagen.py` recorre TODOS los `.github/workflows/*.yml`, busca los pasos que llaman al motor
(`modulos/0[1-5]`, `ddd_motor2`, `deslinde`, `procedimiento.sh`, `gerrychain`, `bateria_motor.py` con entradas/motor/competir/huella/indicadores/aceptacion/matriz)
y falla si alguno de P80 corre fuera de la imagen o si aparece uno fuera de la imagen que no está en la tabla B.

## A. P80 Verificación del motor (1.3.0): todo dentro de la imagen

| Job | Paso | Antes (1.2.0) | Ahora (1.3.0) |
|---|---|---|---|
| bateria | Entradas desde R2 (paquete P10) | runner, Python 3.13 | imagen (`p80_en_imagen.sh ejecutar`) |
| bateria | Motor y validación | runner, Python 3.13 | imagen |
| competicion | Entradas (R2, paquete P10) | runner, Python 3.13 | imagen |
| competicion | Dependencias de las cadenas | runner, Python 3.13 | imagen (`p80_cadenas.sh`, root) |
| competicion | Competición del motor 2 | runner, Python 3.13 | imagen |
| competicion | Indicadores frente al vigente (T-212) | runner, Python 3.13 | imagen |
| competicion | Huella real (Soria, Álava y Melilla) | runner, Python 3.13 | imagen |
| aceptacion | Criterio de aceptación (T-194) | runner, Python 3.13 | imagen |
| linea_base | Entradas de la línea base | no existía | imagen (`p80_linea_base.py preparar`) |
| linea_base | M04 y M05 de nac06 y nac36 | no existía | imagen (`p80_linea_base.py formar`) |
| linea_base | Comparar con LINEA_BASE.json | no existía | imagen (`p80_linea_base.py comparar`; para con `P80_HUELLA_DISTINTA_DE_LINEA_BASE`) |

Fuera de la imagen en P80, sin ejecutar el motor: job `plan` (`bateria_motor.py lista`, solo PyYAML: reparte territorios) y `producto_ci_r2.py subir/bajar` (aws, sha256; copia ficheros).

## B. Otros workflows: motor fuera de la imagen (hallazgo, NO tocado en T-697)

| Workflow | Job(s) | Paso | Qué ejecuta | Intérprete |
|---|---|---|---|---|
| p20-distritos | m01…m06 (la ejecución solo actúa con `STAGE == 'M06'` y motor2) | P26 dependencias del motor 2 (las de la batería) | `pip install` del lock y de las cadenas en el runner | setup-python 3.13 |
| p20-distritos | m01…m06 | P26 competición del motor 2 | `python -m ddd_motor2.produccion competir` (P30: elige el plan ganador) | 3.13 |
| p20-distritos | m01…m06 | P26 verificar que el M06 es el plan ganador | `python -m ddd_motor2.produccion verificar` | 3.13 |
| p20-distritos | m01…m06 | Conservar fallo explícito de GerryChain 50 | lee `OPTIMIZATION_EXECUTION.json` (diagnóstico; no calcula) | 3.13 |
| p20-distritos | entrada, resolve | Normalizar la entrada del motor; Validar lanzador común | resuelven parámetros / `bash -n procedimiento.sh` (no calculan) | runner |
| p20-distritos | registrar | Construir y materializar manifiesto M06 durable | manifiesto (no calcula) | 3.13 |

Dentro de la imagen en P20/P30/P90 (sin cambios): «Ejecutar módulo» (M01-M06), «P26 rehacer M06 con el plan ganador», P30 «Agregar resultados electorales a los distritos» y «Generar producto electoral territorial», P90 «Probar runtime GerryChain aislado».

**Hallazgo para el Planificador**: la competición del motor 2 que elige el plan de producción (P26, M06 de P20) corre en el runner con Python 3.13, no en la imagen. Si T-685 (Python cambia nac06 y nac36) aplica a esa competición, el ganador de P20 depende del intérprete del runner. Arreglarlo es tocar P20 (compartido, cubierto por t377): tarea aparte.
