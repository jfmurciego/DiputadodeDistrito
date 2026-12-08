# Noche del 29-11-2026 · hoja para el Operador y el propietario (T-564)

Una página, pasos en orden. Nada lanza ni publica por sí solo. «Propietario» = decisión o frase suya; el resto es mecánico.

## A. ZIP de Interior (propietario, desde su Mac)
1. Baja de Infoelectoral el ZIP nacional **por mesa** del Congreso 29-11-2026 cuando Interior lo publique. Anota la URL oficial exacta y el nombre del fichero. Se espera `02202611_MESA.zip` (**supuesto** por el patrón de 2023: si se llama de otro modo, pasa al paso F).
2. Sube el fichero tal cual al release espejo (la sesión cloud no llega a Interior). zsh: `~/.local/bin/gh release create fuente-infoelectoral-02202611 02202611_MESA.zip --repo jfmurciego/DiputadodeDistrito --title "Infoelectoral 02202611 (espejo)" --notes "ZIP de Interior sin modificar"`. Dime al Operador la URL oficial del paso 1 (no se escribe de memoria en ningún sitio).

## B. Contratos 2026 (implementador; ~1 min de ejecución, sin créditos de CI)
En un directorio propio de la sesión cloud (no dentro del repo):
```
gh api repos/jfmurciego/DiputadodeDistrito/releases/tags/fuente-infoelectoral-02202611 --jq '.assets[]|"\(.id) \(.name)"'
gh api repos/jfmurciego/DiputadodeDistrito/releases/assets/<id> -H "Accept: application/octet-stream" > zip/02202611_MESA.zip
python motor/herramientas/generar_contratos_infoelectoral_2026.py generar --zip zip/02202611_MESA.zip --source-url <URL del paso 1>
```
Sale `52 contratos válidos…` (totales y CERA cuadran con el lector de la 03) o para: código 5 = formato (paso F), 1 = totales o URL. Con `--escribir` añade los 52 bloques a `motor/configuracion/contratos_infoelectoral.yaml` (sube a 1.3.0 y copia en `legacy/`). Se abre PR normal (sin `no-automerge`; CI verde en la PR y en `main`).
En la **misma PR**, después de `--escribir`: `python motor/herramientas/vigente_congreso_2026.py --escribir` (quita las 52 marcas `datos_oficiales: PENDIENTES` del registro; con marca y contrato a la vez la CI falla, T-594). Toda la secuencia está ensayada en CI con un ZIP sintético de 52 provincias: `tests/test_ensayo_carga_resultados_2026.py`.

## C. Siglas (implementador)
`python motor/herramientas/generar_contratos_infoelectoral_2026.py siglas --zip zip/02202611_MESA.zip --source-url <URL>`
Código 0 = toda sigla del ZIP tiene regla 2026 o candidatura BOE. Código 4 = lista las siglas sin regla por provincia, con la candidatura BOE más parecida **solo como orientación**. **Decide el propietario** qué homologado les corresponde; el implementador lo vuelca en `interior["202611"]` de `datos/homologacion_siglas/reglas_generales.json` (PR aparte, sube VERSIÓN) y repite. Sin código 0 no se publica ninguna provincia con siglas sin regla.

## D. Qué elección lee la 03 (decisión del propietario, antes de lanzar)
Hoy `eleccion` de P10 solo admite `vigente` (2023) o `ensayo 2026-11-29` (contratos de ensayo): ningún botón lee los contratos reales 2026. Con los contratos fusionados, el propietario decide si la legislatura vigente de las 52 pasa a 2026-11-29 (T-92; el Planificador prepara la PR: `registro_electoral.yaml` y `preparacion_legislatura_vigente.yaml` de nac01…nac52, fuera de T-564). Hasta entonces la 03 sigue con 2023.

## E. Qué se ejecuta y con qué frase (Operador; solo tras A–D)
- **Preparación (paso A de T-92):** P10 Fuentes, tipo electorales, **un territorio por ejecución** (nac01…nac52), `eleccion=vigente` ya en 2026; el paquete lleva la tabla 2026→2023 (D-65/D-99: la sección partida va entera al distrito de más población), después M07/M08 y la puerta 04. Probado en local con Huesca (contrato → conversión → paquete con la tabla → agregación por distrito), sin error.
- **Autorización:** ficha `documentacion/autorizaciones/2026-11-29_noche-generales.md` (la crea el Operador de `PLANTILLA.md`: topes de ejecuciones/minutos, reintentos 1 solo transitorio, gasto semanal D-46). Frase: «Autorizo 2026-11-29_noche-generales tal como figura en la ficha (gasto semanal N %).»
- **Publicación (P40):** frase propia del propietario esa noche (D-99). Registro del visor: convivencia 2023/2026 ya soportada por elección (T-199, T-201).
- Primer fallo no transitorio: parar e informar, sin relanzar (D-52).

## F. Si el formato no encaja (D-118)
El generador sale con `FORMATO_NO_ENCAJA` (nombre de fichero, prefijo de línea o columnas distintos). **No se adivina ni se retoca el ZIP.** Se manda al Coordinador: el mensaje del generador, `unzip -l` y las 3 primeras líneas de cada `.DAT`. Si solo cambia el prefijo, `--prefix <8 dígitos>`. Si cambia la disposición de columnas, el Planificador abre la tarea del adaptador (`fuente_infoelectoral_mesas.py`); mientras tanto esa noche no hay resultados 2026 publicados (la vigente sigue siendo 2023) y, si el feed Minsait provisional encaja, va solo él (D-99/D-118).

## Avisos del ensayo local (T-564)
- `resultados_partidos.py` (P70/P90) busca la composición con el id nuevo (`nac22`) pero `motor/datos/composicion/MANIFEST.json` usa los ids viejos (`congreso_huesca`) y `datos/resultados` no tiene ningún `*_partidos.csv`: `generar` da 0 territorios. No bloquea la 03; sí el CSV de partidos por distrito. Lo recibe el Coordinador como hallazgo aparte.
