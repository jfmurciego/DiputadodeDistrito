# Verificar lo publicado (verificador de terceros, fase 1)

**Versión:** 1.0.0
**Fecha:** 2026-12-18
**Estado:** candidato; fase 1 (solo lo que el producto público contiene hoy). Texto a revisar por el propietario.
**Anterior:** ninguna (fichero nuevo)

`motor/herramientas/verificar_publicado.py` comprueba el producto público de **un** territorio (`datos/abiertos/`) con solo la
biblioteca estándar de Python (3.9 o superior): sin red, sin escribir ficheros y sin importar nada del motor. Recalcula lo que puede
con los datos publicados y dice, comprobación por comprobación, `PASS`, `FAIL` o `NO VERIFICABLE`. Lo que hoy no se puede verificar
no se omite: se declara.

## Cómo ejecutarlo

Un directorio limpio y un solo fichero de código:

```bash
python3 verificar_publicado.py PAQUETE --territorio nac01 \
    --composicion REPO/motor/datos/composicion/runs/nac01_<run_id>.csv \
    --manifiesto-composicion REPO/motor/datos/composicion/MANIFEST_RUNS.json \
    --contrato REPO/motor/territorios/nac01/config/nac01_2025.yaml
```

- `PAQUETE`: carpeta con `INDEX.json` y `nac01/` (`distritos.geojson`, `resultados.csv`, fichas `distrito-N.html`, `index.html`). El
  GeoJSON no se versiona en el repositorio: se baja del sitio publicado o se materializa con
  `generar_datos_abiertos.py --materializar DIR`. Con `--sin-geojson` su ausencia es «no verificable» en lugar de FAIL.
- `<run_id>` es el `run_id` del territorio en `INDEX.json`. La composición sección→distrito (`seccion,distrito,poblacion`, distritos
  0..K-1) y su manifiesto están en el repositorio público, no dentro del paquete.
- Opcionales: `--adyacencias` (CSV `seccion_a,seccion_b` o `grafo.json` de M03), `--suelo R --techo R` (sustituyen a `--contrato`),
  `--sha256-indice HEX` (fija el `INDEX.json` que se da por bueno; el hash debe venir de una fuente independiente) y `--json`.
- Salida: una línea `[PASS|FAIL|NO VERIFICABLE]` por comprobación con su detalle y el resultado global. Código de salida:
  `0` PASS, `1` FAIL (algo no coincide), `2` no verificable (nada falla, algo no se puede comprobar con lo publicado), `3` uso incorrecto.
  Falla cerrado: una excepción dentro de una comprobación es FAIL, y sin ninguna comprobación el resultado nunca es PASS.

## Qué comprueba y qué no (verificable hoy)

| Comprobación | Qué se recalcula | Entradas | ¿Verificable hoy? | Qué falta para la fase 2 |
|---|---|---|---|---|
| (i) Ficheros del INDEX | existen y su sha256 coincide (GeoJSON, resultados) y existen las fichas | paquete | **Sí** (el GeoJSON hay que bajarlo) | hash de las fichas y de `INDEX.json` en el propio paquete |
| (i) Composición | sha256 de la composición frente al manifiesto del repositorio para el `run_id` del INDEX | composición + manifiesto | **Sí**, con ficheros del repositorio | publicar la composición en el paquete con su sha256 (clave `composicion` del INDEX; el verificador ya la lee si existe) |
| (ii) K | `n_distritos` = filas del INDEX = filas del CSV = entidades del GeoJSON = distritos de la composición = «distrito N de K» de las fichas = `k_districts` del contrato; distritos 1..K | paquete (+ composición, contrato) | **Sí** | — |
| (ii) Sección en un solo distrito | cada sección aparece una vez y en un distrito; distritos 1..K; secciones y municipios por distrito = INDEX; un distrito, una provincia | composición | **Sí**, con la composición | — |
| (iii) Población | población por distrito = suma de sus secciones = INDEX = CSV = GeoJSON (`district_pop`) = fichas | composición + paquete | **Sí**; sin composición solo se cruzan los ficheros entre sí y queda «no verificable» | — |
| (iii) Suelo y techo | cada distrito entre el suelo y el techo que el producto declara (`population_floor`, `population_cap` del GeoJSON); con `--contrato` se contrastan con las razones y el objetivo recalculado | GeoJSON (+ contrato) | **Sí**. Las exenciones declaradas se listan y dan «no verificable»: su fundamento está en el contrato | exenciones por distrito con su decisión en el INDEX |
| (iv) Contigüidad | cada distrito es un componente conexo de la adyacencia | adyacencias + composición | **No**: «no verificable: adyacencias no publicadas». Con `--adyacencias` sí | publicar adyacencias de secciones (CSV con sha256; clave `adyacencias` del INDEX) |
| (v) Resultados | `resultados.csv`: ganador ≤ votos totales, porcentaje = ganador/total, ganador = INDEX, votos de las fichas = CSV y su suma | paquete | **Sí** (coherencia y suma de lo publicado) | — |
| (v) Votos por partido | suma por distrito = votos totales; suma de distritos = suma de secciones = dato oficial | votos por sección y partido | **No** (solo se publica el ganador) | publicar votos por sección y partido |

Contigüidad con grafos reales: el lector de adyacencias se probó en local con los `grafo.json` de M03 y las composiciones M06 de aut02,
aut07 y aut11 (todos los distritos contiguos, igual que el verificador independiente); no son producto publicado.

Fuera de la fase 1 y sin comprobar (no se juzga): disciplina municipal, tolerancia objetivo (el GeoJSON la declara y el verificador
solo la lista), validez de las geometrías y solapes, que el ZIP M06 sea reproducible bit a bit, y que la composición sea la que
produciría el motor (eso lo cubre la reproducción: `REPRODUCCION_POR_TERCEROS.md`).

## Qué prueba un PASS

Que lo publicado es coherente consigo mismo y con la composición del repositorio: los ficheros no se han alterado desde el INDEX, K y
las poblaciones cuadran, cada sección está en un distrito, los distritos respetan el suelo y el techo que declaran y, si se aportan
las adyacencias, son contiguos. No prueba que el mapa sea el que el motor produciría (para eso, reproducirlo) ni que el INDEX sea el
oficial: fije su sha256 con `--sha256-indice` contra una fuente independiente.

## Ejemplo medido (2026-12-18)

- Álava (`nac01`, K=3), con el GeoJSON público reconstruido del blob M06 (sus tres sha256 coinciden con el INDEX): 9 PASS, 0 FAIL y 1 no
  verificable (contigüidad: adyacencias no publicadas), rc 2.
- Baleares (`nac07`, K=10, 670 secciones), igual: 8 PASS, 0 FAIL y 2 no verificables: contigüidad y suelo (el producto declara
  suelo 0 en los distritos 8, 9 y 10; su exención está en el contrato y la fase 1 no la evalúa).
- Los 52 territorios de `datos/abiertos/` sin GeoJSON (`--sin-geojson`): 0 FAIL en los 52. Siete dan «no verificable» en suelo y techo
  porque su contrato declara exenciones (Baleares, Barcelona, Cádiz, Málaga, Murcia, Las Palmas, Pontevedra).

Pruebas: `pruebas/tests/test_verificar_publicado.py` (producto sintético con la estructura pública, mutantes y territorios reales).
