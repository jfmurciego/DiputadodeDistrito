# Territorio: Aragón

**Estado:** validado — implantación de referencia DDD
**Baseline:** GitHub Run #9 `34599224954` / R016

## Resultado vigente

67 distritos; 1.463 secciones; 1.364.621 habitantes; Huesca 11 / Teruel 7 / Zaragoza 49; 0 cruces provinciales; 0 desconectados; 0 infracciones municipales; 0 bajo suelo; 0 sobre techo; `fuera_12=0`; máximo desvío 9,930 %.

## Estructura

- `config/aragon_2025.yaml`: copia canónica territorial de la configuración validada.
- `inputs/`: evidencia congelada del Run #9 (`MANIFEST.sha256`, `rtve_aragon_2026_secciones.json`: mismos bytes que `motor/inputs/`) y el CSV electoral normalizado. Las partes del seccionado y del padrón de 2025 viven solo en `motor/inputs/partes/` (M-A1-09 quitó la copia de 130 MiB que había aquí); el único manifiesto vigente es `motor/inputs/MANIFEST.sha256`.
- `datos/resultados/`: referencia estructural a datos/resultados/preparaciones existentes.
- documentación global de runs: `docs/EJECUCIONES/`.

## Compatibilidad

El workflow GitHub validado todavía usa las rutas históricas de raíz. No borrarlas hasta que un workflow multi-territorio reproduzca Run #9 usando exclusivamente este paquete.

## Próximo trabajo Aragón

R017 queda pendiente: auditoría de calidad territorial fina de los 67 distritos, con atención a compactación, cuellos, tentáculos, agrupaciones administrativas y naturalidad de fronteras. No continuar optimizando población por inercia.
