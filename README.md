# Diputado de Distrito — motor de distritos uninominales

**README rev. 5.0.0-r3** (BORRADOR para el corte 5.0.0; revisión del documento: licencia del código PolyForm Strict 1.0.0, T-557)  
**Anterior:** `legacy/docs/README_v5.0.0-r2.md`

[![DOI de concepto](https://zenodo.org/badge/DOI/10.5281/zenodo.24448721.svg)](https://doi.org/10.5281/zenodo.24448721) Serie de versiones de mapa publicadas en Zenodo; no es la cita del proyecto entero. Cada depósito contiene el código fuente del repositorio en esa versión, no el paquete firmado `.tar.gz`.

## Qué es

Diputado de Distrito (DDD) es un **motor modular y reproducible** que construye, optimiza, valida y audita distritos uninominales a partir de unidades censales oficiales (secciones del INE). El producto es el motor/generador de distritos; los mapas que produce son un ejercicio de investigación y **no tienen valor oficial**.

La geometría de los distritos nunca depende de los resultados electorales: estos se incorporan después, sobre el mapa ya generado.

El estado operativo por territorio no está en este documento: lo genera el sistema en `docs/ESTADO.md` y en el dashboard (`web/dashboard/`).

<!-- DDD:ESTADO:INICIO -->
# Estado operativo del proyecto

**Estado generado automáticamente desde el catálogo y las evidencias durables. No editar manualmente este bloque.**

Actualizado: 2026-12-04T08:13:19.242717+00:00 · País: **ES · España** · Edición: **2025**

## Resumen

| Indicador | Estado | Territorios |
|---|---:|---|
| **Cadena completa validada** | 🟢 **22** | 01 Andalucía · 02 Aragón · 03 Principado de Asturias · 04 Islas Baleares · 05 Canarias · 06 Cantabria · 07 Castilla y León · 08 Castilla-La Mancha · 09 Cataluña · 10 Comunidad Valenciana · 11 Extremadura · 12 Galicia · 13 Comunidad de Madrid · 14 Región de Murcia · 15 Comunidad Foral de Navarra · 16 País Vasco · 17 La Rioja · 18 Ceuta · 19 Melilla · Nacional 350 Madrid · Nacional 350 Soria · Nacional 350 Valladolid |
| **Generación territorial validada** | 🟢 **74** | 01 Andalucía · 02 Aragón · 03 Principado de Asturias · 04 Islas Baleares · 05 Canarias · 06 Cantabria · 07 Castilla y León · 08 Castilla-La Mancha · 09 Cataluña · 10 Comunidad Valenciana · 11 Extremadura · 12 Galicia · 13 Comunidad de Madrid · 14 Región de Murcia · 15 Comunidad Foral de Navarra · 16 País Vasco · 17 La Rioja · 18 Ceuta · 19 Melilla · Nacional Álava · Nacional Albacete · Nacional Alicante · Nacional Almería · Nacional Ávila · Nacional Badajoz · Nacional Baleares · Nacional Barcelona · Nacional Burgos · Nacional Cáceres · Nacional Cádiz · Nacional Castellón · Nacional Ciudad Real · Nacional Córdoba · Nacional La Coruña · Nacional Cuenca · Nacional Gerona · Nacional Granada · Nacional Guadalajara · Nacional Guipúzcoa · Nacional Huelva · Nacional Huesca · Nacional Jaén · Nacional León · Nacional Lérida · Nacional La Rioja · Nacional Lugo · Nacional Madrid · Nacional Málaga · Nacional Murcia · Nacional Navarra · Nacional Orense · Nacional Asturias · Nacional Palencia · Nacional Las Palmas · Nacional Pontevedra · Nacional Salamanca · Nacional Santa Cruz de Tenerife · Nacional Cantabria · Nacional Segovia · Nacional Sevilla · Nacional Soria · Nacional Tarragona · Nacional Teruel · Nacional Toledo · Nacional Valencia · Nacional Valladolid · Nacional Vizcaya · Nacional Zamora · Nacional Zaragoza · Nacional Ceuta · Nacional Melilla · Nacional 350 Madrid · Nacional 350 Soria · Nacional 350 Valladolid |
| **Preparados para continuar** | 🔵 **0** | — |
| **Validación pendiente** | 🟡 **46** | Nacional 350 Álava · Nacional 350 Albacete · Nacional 350 Alicante · Nacional 350 Almería · Nacional 350 Ávila · Nacional 350 Badajoz · Nacional 350 Barcelona · Nacional 350 Burgos · Nacional 350 Cáceres · Nacional 350 Cádiz · Nacional 350 Castellón · Nacional 350 Ciudad Real · Nacional 350 Córdoba · Nacional 350 La Coruña · Nacional 350 Cuenca · Nacional 350 Gerona · Nacional 350 Granada · Nacional 350 Guadalajara · Nacional 350 Guipúzcoa · Nacional 350 Huelva · Nacional 350 Huesca · Nacional 350 Jaén · Nacional 350 León · Nacional 350 Lérida · Nacional 350 La Rioja · Nacional 350 Lugo · Nacional 350 Málaga · Nacional 350 Murcia · Nacional 350 Navarra · Nacional 350 Orense · Nacional 350 Asturias · Nacional 350 Palencia · Nacional 350 Pontevedra · Nacional 350 Salamanca · Nacional 350 Cantabria · Nacional 350 Segovia · Nacional 350 Sevilla · Nacional 350 Tarragona · Nacional 350 Teruel · Nacional 350 Toledo · Nacional 350 Valencia · Nacional 350 Vizcaya · Nacional 350 Zamora · Nacional 350 Zaragoza · Nacional 350 Ceuta · Nacional 350 Melilla |
| **Pendientes o no incorporados** | ⚪/🔴 **0** | — |

## Estado actual por territorio

FT = **fuentes territoriales (01)** · G = **generación territorial (02)** · FE = **fuentes electorales (03)** · RE = **incorporación de resultados electorales (04)** · PUB = **publicación del visor (05)**

| Territorio | FT | G | FE | RE | PUB | Estado | Última ejecución | Parada en | Motivo | Siguiente paso |
|---|:---:|:---:|:---:|:---:|:---:|---|---|---|---|---|
| **01 Andalucía** | 🟢 | 🟢 | 🟢 | 🟢 | ⚪ | Cadena completa validada | 43736363274 · SUCCESS | — | — | — |
| **02 Aragón** | 🟢 | 🟢 | 🟢 | 🟢 | ⚪ | Cadena completa validada | 43742224175 · SUCCESS | — | — | — |
| **03 Principado de Asturias** | 🟢 | 🟢 | 🟢 | 🟢 | ⚪ | Cadena completa validada | 43742340201 · SUCCESS | — | — | — |
| **04 Islas Baleares** | 🟢 | 🟢 | 🟢 | 🟢 | ⚪ | Cadena completa validada | 43734347063 · SUCCESS | — | — | — |
| **05 Canarias** | 🟢 | 🟢 | 🟢 | 🟢 | ⚪ | Cadena completa validada | 43733630946 · SUCCESS | — | — | — |
| **06 Cantabria** | 🟢 | 🟢 | 🟢 | 🟢 | ⚪ | Cadena completa validada | 43745191560 · SUCCESS | — | — | — |
| **07 Castilla y León** | 🟢 | 🟢 | 🟢 | 🟢 | ⚪ | Cadena completa validada | 43744356991 · SUCCESS | — | — | — |
| **08 Castilla-La Mancha** | 🟢 | 🟢 | 🟢 | 🟢 | ⚪ | Cadena completa validada | 43745006294 · SUCCESS | — | — | — |
| **09 Cataluña** | 🟢 | 🟢 | 🟢 | 🟢 | ⚪ | Cadena completa validada | 43748279920 · SUCCESS | — | — | — |
| **10 Comunidad Valenciana** | 🟢 | 🟢 | 🟢 | 🟢 | ⚪ | Cadena completa validada | 43748866318 · SUCCESS | — | — | — |
| **11 Extremadura** | 🟢 | 🟢 | 🟢 | 🟢 | ⚪ | Cadena completa validada | 43746572251 · SUCCESS | — | — | — |
| **12 Galicia** | 🟢 | 🟢 | 🟢 | 🟢 | ⚪ | Cadena completa validada | 43830877204 · SUCCESS | — | — | — |
| **13 Comunidad de Madrid** | 🟢 | 🟢 | 🟢 | 🟢 | ⚪ | Cadena completa validada | 43749008571 · SUCCESS | — | — | — |
| **14 Región de Murcia** | 🟢 | 🟢 | 🟢 | 🟢 | ⚪ | Cadena completa validada | 43752744562 · SUCCESS | — | — | — |
| **15 Comunidad Foral de Navarra** | 🟢 | 🟢 | 🟢 | 🟢 | ⚪ | Cadena completa validada | 43753347645 · SUCCESS | — | — | — |
| **16 País Vasco** | 🟢 | 🟢 | 🟢 | 🟢 | ⚪ | Cadena completa validada | 43752121775 · SUCCESS | — | — | — |
| **17 La Rioja** | 🟢 | 🟢 | 🟢 | 🟢 | ⚪ | Cadena completa validada | 43754082828 · SUCCESS | — | — | — |
| **18 Ceuta** | 🟢 | 🟢 | 🟢 | 🟢 | ⚪ | Cadena completa validada | 43755466122 · SUCCESS | — | — | — |
| **19 Melilla** | 🟢 | 🟢 | 🟢 | 🟢 | ⚪ | Cadena completa validada | 43755885850 · SUCCESS | — | — | — |
| **Nacional Álava** | 🟢 | 🟢 | ⚪ | ⚪ | ⚪ | Generación territorial validada | 46998529785 · SUCCESS | — | — | preparar fuentes electorales |
| **Nacional Albacete** | 🟢 | 🟢 | ⚪ | ⚪ | ⚪ | Generación territorial validada | 46998529785 · SUCCESS | — | — | preparar fuentes electorales |
| **Nacional Alicante** | 🟢 | 🟢 | ⚪ | ⚪ | ⚪ | Generación territorial validada | 46998529785 · SUCCESS | — | — | preparar fuentes electorales |
| **Nacional Almería** | 🟢 | 🟢 | ⚪ | ⚪ | ⚪ | Generación territorial validada | 46998529785 · SUCCESS | — | — | preparar fuentes electorales |
| **Nacional Ávila** | 🟢 | 🟢 | ⚪ | ⚪ | ⚪ | Generación territorial validada | 46998529785 · SUCCESS | — | — | preparar fuentes electorales |
| **Nacional Badajoz** | 🟢 | 🟢 | ⚪ | ⚪ | ⚪ | Generación territorial validada | 46998529785 · SUCCESS | — | — | preparar fuentes electorales |
| **Nacional Baleares** | 🟢 | 🟢 | ⚪ | ⚪ | ⚪ | Generación territorial validada | 46998529785 · SUCCESS | — | — | preparar fuentes electorales |
| **Nacional Barcelona** | 🟢 | 🟢 | ⚪ | ⚪ | ⚪ | Generación territorial validada | 46941228328 · SUCCESS | — | — | preparar fuentes electorales |
| **Nacional Burgos** | 🟢 | 🟢 | ⚪ | ⚪ | ⚪ | Generación territorial validada | 46998529785 · SUCCESS | — | — | preparar fuentes electorales |
| **Nacional Cáceres** | 🟢 | 🟢 | ⚪ | ⚪ | ⚪ | Generación territorial validada | 46998529785 · SUCCESS | — | — | preparar fuentes electorales |
| **Nacional Cádiz** | 🟢 | 🟢 | ⚪ | ⚪ | ⚪ | Generación territorial validada | 46998529785 · SUCCESS | — | — | preparar fuentes electorales |
| **Nacional Castellón** | 🟢 | 🟢 | ⚪ | ⚪ | ⚪ | Generación territorial validada | 47056274691 · SUCCESS | — | — | preparar fuentes electorales |
| **Nacional Ciudad Real** | 🟢 | 🟢 | ⚪ | ⚪ | ⚪ | Generación territorial validada | 46998529785 · SUCCESS | — | — | preparar fuentes electorales |
| **Nacional Córdoba** | 🟢 | 🟢 | ⚪ | ⚪ | ⚪ | Generación territorial validada | 46998529785 · SUCCESS | — | — | preparar fuentes electorales |
| **Nacional La Coruña** | 🟢 | 🟢 | ⚪ | ⚪ | ⚪ | Generación territorial validada | 46998529785 · SUCCESS | — | — | preparar fuentes electorales |
| **Nacional Cuenca** | 🟢 | 🟢 | ⚪ | ⚪ | ⚪ | Generación territorial validada | 46998529785 · SUCCESS | — | — | preparar fuentes electorales |
| **Nacional Gerona** | 🟢 | 🟢 | ⚪ | ⚪ | ⚪ | Generación territorial validada | 47056274691 · SUCCESS | — | — | preparar fuentes electorales |
| **Nacional Granada** | 🟢 | 🟢 | ⚪ | ⚪ | ⚪ | Generación territorial validada | 47056274691 · SUCCESS | — | — | preparar fuentes electorales |
| **Nacional Guadalajara** | 🟢 | 🟢 | ⚪ | ⚪ | ⚪ | Generación territorial validada | 46998529785 · SUCCESS | — | — | preparar fuentes electorales |
| **Nacional Guipúzcoa** | 🟢 | 🟢 | ⚪ | ⚪ | ⚪ | Generación territorial validada | 47056274691 · SUCCESS | — | — | preparar fuentes electorales |
| **Nacional Huelva** | 🟢 | 🟢 | ⚪ | ⚪ | ⚪ | Generación territorial validada | 47056274691 · SUCCESS | — | — | preparar fuentes electorales |
| **Nacional Huesca** | 🟢 | 🟢 | ⚪ | ⚪ | ⚪ | Generación territorial validada | 47056274691 · SUCCESS | — | — | preparar fuentes electorales |
| **Nacional Jaén** | 🟢 | 🟢 | ⚪ | ⚪ | ⚪ | Generación territorial validada | 47056274691 · SUCCESS | — | — | preparar fuentes electorales |
| **Nacional León** | 🟢 | 🟢 | ⚪ | ⚪ | ⚪ | Generación territorial validada | 47056274691 · SUCCESS | — | — | preparar fuentes electorales |
| **Nacional Lérida** | 🟢 | 🟢 | ⚪ | ⚪ | ⚪ | Generación territorial validada | 47233763337 · SUCCESS | — | — | preparar fuentes electorales |
| **Nacional La Rioja** | 🟢 | 🟢 | ⚪ | ⚪ | ⚪ | Generación territorial validada | 47144745368 · SUCCESS | — | — | preparar fuentes electorales |
| **Nacional Lugo** | 🟢 | 🟢 | ⚪ | ⚪ | ⚪ | Generación territorial validada | 47056274691 · SUCCESS | — | — | preparar fuentes electorales |
| **Nacional Madrid** | 🟢 | 🟢 | ⚪ | ⚪ | ⚪ | Generación territorial validada | 47186701552 · SUCCESS | — | — | preparar fuentes electorales |
| **Nacional Málaga** | 🟢 | 🟢 | ⚪ | ⚪ | ⚪ | Generación territorial validada | 47186701552 · SUCCESS | — | — | preparar fuentes electorales |
| **Nacional Murcia** | 🟢 | 🟢 | ⚪ | ⚪ | ⚪ | Generación territorial validada | 47056274691 · SUCCESS | — | — | preparar fuentes electorales |
| **Nacional Navarra** | 🟢 | 🟢 | ⚪ | ⚪ | ⚪ | Generación territorial validada | 47056274691 · SUCCESS | — | — | preparar fuentes electorales |
| **Nacional Orense** | 🟢 | 🟢 | ⚪ | ⚪ | ⚪ | Generación territorial validada | 47056274691 · SUCCESS | — | — | preparar fuentes electorales |
| **Nacional Asturias** | 🟢 | 🟢 | ⚪ | ⚪ | ⚪ | Generación territorial validada | 47056274691 · SUCCESS | — | — | preparar fuentes electorales |
| **Nacional Palencia** | 🟢 | 🟢 | ⚪ | ⚪ | ⚪ | Generación territorial validada | 47096278205 · SUCCESS | — | — | preparar fuentes electorales |
| **Nacional Las Palmas** | 🟢 | 🟢 | ⚪ | ⚪ | ⚪ | Generación territorial validada | 47272988089 · SUCCESS | — | — | preparar fuentes electorales |
| **Nacional Pontevedra** | 🟢 | 🟢 | ⚪ | ⚪ | ⚪ | Generación territorial validada | 47096278205 · SUCCESS | — | — | preparar fuentes electorales |
| **Nacional Salamanca** | 🟢 | 🟢 | ⚪ | ⚪ | ⚪ | Generación territorial validada | 47096278205 · SUCCESS | — | — | preparar fuentes electorales |
| **Nacional Santa Cruz de Tenerife** | 🟢 | 🟢 | ⚪ | ⚪ | ⚪ | Generación territorial validada | 47096278205 · SUCCESS | — | — | preparar fuentes electorales |
| **Nacional Cantabria** | 🟢 | 🟢 | ⚪ | ⚪ | ⚪ | Generación territorial validada | 47096278205 · SUCCESS | — | — | preparar fuentes electorales |
| **Nacional Segovia** | 🟢 | 🟢 | ⚪ | ⚪ | ⚪ | Generación territorial validada | 47096278205 · SUCCESS | — | — | preparar fuentes electorales |
| **Nacional Sevilla** | 🟢 | 🟢 | ⚪ | ⚪ | ⚪ | Generación territorial validada | 47096278205 · SUCCESS | — | — | preparar fuentes electorales |
| **Nacional Soria** | 🟢 | 🟢 | ⚪ | ⚪ | ⚪ | Generación territorial validada | 47096278205 · SUCCESS | — | — | preparar fuentes electorales |
| **Nacional Tarragona** | 🟢 | 🟢 | ⚪ | ⚪ | ⚪ | Generación territorial validada | 47215912597 · SUCCESS | — | — | preparar fuentes electorales |
| **Nacional Teruel** | 🟢 | 🟢 | ⚪ | ⚪ | ⚪ | Generación territorial validada | 47096278205 · SUCCESS | — | — | preparar fuentes electorales |
| **Nacional Toledo** | 🟢 | 🟢 | ⚪ | ⚪ | ⚪ | Generación territorial validada | 47259703909 · SUCCESS | — | — | preparar fuentes electorales |
| **Nacional Valencia** | 🟢 | 🟢 | ⚪ | ⚪ | ⚪ | Generación territorial validada | 47144745368 · SUCCESS | — | — | preparar fuentes electorales |
| **Nacional Valladolid** | 🟢 | 🟢 | ⚪ | ⚪ | ⚪ | Generación territorial validada | 47233763337 · SUCCESS | — | — | preparar fuentes electorales |
| **Nacional Vizcaya** | 🟢 | 🟢 | ⚪ | ⚪ | ⚪ | Generación territorial validada | 47144745368 · SUCCESS | — | — | preparar fuentes electorales |
| **Nacional Zamora** | 🟢 | 🟢 | ⚪ | ⚪ | ⚪ | Generación territorial validada | 47096278205 · SUCCESS | — | — | preparar fuentes electorales |
| **Nacional Zaragoza** | 🟢 | 🟢 | ⚪ | ⚪ | ⚪ | Generación territorial validada | 47096278205 · SUCCESS | — | — | preparar fuentes electorales |
| **Nacional Ceuta** | 🟢 | 🟢 | ⚪ | ⚪ | ⚪ | Generación territorial validada | 47096278205 · SUCCESS | — | — | preparar fuentes electorales |
| **Nacional Melilla** | 🟢 | 🟢 | ⚪ | ⚪ | ⚪ | Generación territorial validada | 47096278205 · SUCCESS | — | — | preparar fuentes electorales |
| **Nacional 350 Álava** | 🟡 | 🟡 | ⚪ | ⚪ | ⚪ | Validación pendiente | — | — | — | preparar fuentes territoriales |
| **Nacional 350 Albacete** | 🟡 | 🟡 | ⚪ | ⚪ | ⚪ | Validación pendiente | — | — | — | preparar fuentes territoriales |
| **Nacional 350 Alicante** | 🟡 | 🟡 | ⚪ | ⚪ | ⚪ | Validación pendiente | — | — | — | preparar fuentes territoriales |
| **Nacional 350 Almería** | 🟡 | 🟡 | ⚪ | ⚪ | ⚪ | Validación pendiente | — | — | — | preparar fuentes territoriales |
| **Nacional 350 Ávila** | 🟡 | 🟡 | ⚪ | ⚪ | ⚪ | Validación pendiente | — | — | — | preparar fuentes territoriales |
| **Nacional 350 Badajoz** | 🟡 | 🟡 | ⚪ | ⚪ | ⚪ | Validación pendiente | — | — | — | preparar fuentes territoriales |
| **Nacional 350 Barcelona** | 🟡 | 🟡 | ⚪ | ⚪ | ⚪ | Validación pendiente | — | — | — | preparar fuentes territoriales |
| **Nacional 350 Burgos** | 🟡 | 🟡 | ⚪ | ⚪ | ⚪ | Validación pendiente | — | — | — | preparar fuentes territoriales |
| **Nacional 350 Cáceres** | 🟡 | 🟡 | ⚪ | ⚪ | ⚪ | Validación pendiente | — | — | — | preparar fuentes territoriales |
| **Nacional 350 Cádiz** | 🟡 | 🟡 | ⚪ | ⚪ | ⚪ | Validación pendiente | — | — | — | preparar fuentes territoriales |
| **Nacional 350 Castellón** | 🟡 | 🟡 | ⚪ | ⚪ | ⚪ | Validación pendiente | — | — | — | preparar fuentes territoriales |
| **Nacional 350 Ciudad Real** | 🟡 | 🟡 | ⚪ | ⚪ | ⚪ | Validación pendiente | — | — | — | preparar fuentes territoriales |
| **Nacional 350 Córdoba** | 🟡 | 🟡 | ⚪ | ⚪ | ⚪ | Validación pendiente | — | — | — | preparar fuentes territoriales |
| **Nacional 350 La Coruña** | 🟡 | 🟡 | ⚪ | ⚪ | ⚪ | Validación pendiente | — | — | — | preparar fuentes territoriales |
| **Nacional 350 Cuenca** | 🟡 | 🟡 | ⚪ | ⚪ | ⚪ | Validación pendiente | — | — | — | preparar fuentes territoriales |
| **Nacional 350 Gerona** | 🟡 | 🟡 | ⚪ | ⚪ | ⚪ | Validación pendiente | — | — | — | preparar fuentes territoriales |
| **Nacional 350 Granada** | 🟡 | 🟡 | ⚪ | ⚪ | ⚪ | Validación pendiente | — | — | — | preparar fuentes territoriales |
| **Nacional 350 Guadalajara** | 🟡 | 🟡 | ⚪ | ⚪ | ⚪ | Validación pendiente | — | — | — | preparar fuentes territoriales |
| **Nacional 350 Guipúzcoa** | 🟡 | 🟡 | ⚪ | ⚪ | ⚪ | Validación pendiente | — | — | — | preparar fuentes territoriales |
| **Nacional 350 Huelva** | 🟡 | 🟡 | ⚪ | ⚪ | ⚪ | Validación pendiente | — | — | — | preparar fuentes territoriales |
| **Nacional 350 Huesca** | 🟡 | 🟡 | ⚪ | ⚪ | ⚪ | Validación pendiente | — | — | — | preparar fuentes territoriales |
| **Nacional 350 Jaén** | 🟡 | 🟡 | ⚪ | ⚪ | ⚪ | Validación pendiente | — | — | — | preparar fuentes territoriales |
| **Nacional 350 León** | 🟡 | 🟡 | ⚪ | ⚪ | ⚪ | Validación pendiente | — | — | — | preparar fuentes territoriales |
| **Nacional 350 Lérida** | 🟡 | 🟡 | ⚪ | ⚪ | ⚪ | Validación pendiente | — | — | — | preparar fuentes territoriales |
| **Nacional 350 La Rioja** | 🟡 | 🟡 | ⚪ | ⚪ | ⚪ | Validación pendiente | — | — | — | preparar fuentes territoriales |
| **Nacional 350 Lugo** | 🟡 | 🟡 | ⚪ | ⚪ | ⚪ | Validación pendiente | — | — | — | preparar fuentes territoriales |
| **Nacional 350 Madrid** | 🟢 | 🟢 | 🟢 | 🟢 | ⚪ | Cadena completa validada | 42599356804 · SUCCESS | — | — | — |
| **Nacional 350 Málaga** | 🟡 | 🟡 | ⚪ | ⚪ | ⚪ | Validación pendiente | — | — | — | preparar fuentes territoriales |
| **Nacional 350 Murcia** | 🟡 | 🟡 | ⚪ | ⚪ | ⚪ | Validación pendiente | — | — | — | preparar fuentes territoriales |
| **Nacional 350 Navarra** | 🟡 | 🟡 | ⚪ | ⚪ | ⚪ | Validación pendiente | — | — | — | preparar fuentes territoriales |
| **Nacional 350 Orense** | 🟡 | 🟡 | ⚪ | ⚪ | ⚪ | Validación pendiente | — | — | — | preparar fuentes territoriales |
| **Nacional 350 Asturias** | 🟡 | 🟡 | ⚪ | ⚪ | ⚪ | Validación pendiente | — | — | — | preparar fuentes territoriales |
| **Nacional 350 Palencia** | 🟡 | 🟡 | ⚪ | ⚪ | ⚪ | Validación pendiente | — | — | — | preparar fuentes territoriales |
| **Nacional 350 Pontevedra** | 🟡 | 🟡 | ⚪ | ⚪ | ⚪ | Validación pendiente | — | — | — | preparar fuentes territoriales |
| **Nacional 350 Salamanca** | 🟡 | 🟡 | ⚪ | ⚪ | ⚪ | Validación pendiente | — | — | — | preparar fuentes territoriales |
| **Nacional 350 Cantabria** | 🟡 | 🟡 | ⚪ | ⚪ | ⚪ | Validación pendiente | — | — | — | preparar fuentes territoriales |
| **Nacional 350 Segovia** | 🟡 | 🟡 | ⚪ | ⚪ | ⚪ | Validación pendiente | — | — | — | preparar fuentes territoriales |
| **Nacional 350 Sevilla** | 🟡 | 🟡 | ⚪ | ⚪ | ⚪ | Validación pendiente | — | — | — | preparar fuentes territoriales |
| **Nacional 350 Soria** | 🟢 | 🟢 | 🟢 | 🟢 | ⚪ | Cadena completa validada | 42612579208 · SUCCESS | — | — | — |
| **Nacional 350 Tarragona** | 🟡 | 🟡 | ⚪ | ⚪ | ⚪ | Validación pendiente | — | — | — | preparar fuentes territoriales |
| **Nacional 350 Teruel** | 🟡 | 🟡 | ⚪ | ⚪ | ⚪ | Validación pendiente | — | — | — | preparar fuentes territoriales |
| **Nacional 350 Toledo** | 🟡 | 🟡 | ⚪ | ⚪ | ⚪ | Validación pendiente | — | — | — | preparar fuentes territoriales |
| **Nacional 350 Valencia** | 🟡 | 🟡 | ⚪ | ⚪ | ⚪ | Validación pendiente | — | — | — | preparar fuentes territoriales |
| **Nacional 350 Valladolid** | 🟢 | 🟢 | 🟢 | 🟢 | ⚪ | Cadena completa validada | 42613899978 · SUCCESS | — | — | — |
| **Nacional 350 Vizcaya** | 🟡 | 🟡 | ⚪ | ⚪ | ⚪ | Validación pendiente | — | — | — | preparar fuentes territoriales |
| **Nacional 350 Zamora** | 🟡 | 🟡 | ⚪ | ⚪ | ⚪ | Validación pendiente | — | — | — | preparar fuentes territoriales |
| **Nacional 350 Zaragoza** | 🟡 | 🟡 | ⚪ | ⚪ | ⚪ | Validación pendiente | — | — | — | preparar fuentes territoriales |
| **Nacional 350 Ceuta** | 🟡 | 🟡 | ⚪ | ⚪ | ⚪ | Validación pendiente | — | — | — | preparar fuentes territoriales |
| **Nacional 350 Melilla** | 🟡 | 🟡 | ⚪ | ⚪ | ⚪ | Validación pendiente | — | — | — | preparar fuentes territoriales |

## Cadena automática

01 Preparación territorial → **Puerta de validación** → 02 Generación territorial → **Puerta de validación** → 03 Preparación electoral → **Puerta de validación** → 04 Incorporación electoral → **Puerta de validación** → 05 Publicación opcional

**Regla estructural:** la geometría de los distritos nunca depende de los resultados electorales.

<!-- DDD:ESTADO:FIN -->

## El motor: Deslinde 1.0

Deslinde 1.0 es la delimitación reproducible de distritos: **trazado canónico + 10 cadenas ReCom + elección D8 + mapa vigente como candidato**. Definición formal, con cita a código: `docs/ARQUITECTURA/DESLINDE_1_0.md`.

- **Trazado canónico**: el M06 que produce la cadena modular (M01–M06) del propio run.
- **10 cadenas ReCom ponderado** de GerryChain (N=10), con semillas públicas derivadas del sha256 del padrón y del seccionado y del código oficial del territorio (`configuracion/notacion_territorial.csv`). No usa semilla fija.
- **Reglas núcleo** (`ddd_motor2/reglas/`): una sola definición ejecutable de «plan válido» (K distritos, suelo y techo de población, contigüidad, provincia única, disciplina municipal, núcleos cerrados), tomada del contrato del territorio. Nunca se publica un plan inválido.
- **Elección D8**: orden lexicográfico entre candidatos (válido, distritos fuera de tolerancia, exceso sobre el 8 % de desvío, partidos judiciales y comarcas agrarias repartidos, frontera cortada, desvío máximo, huella del plan). El tope del 8 % sirve para elegir, no es regla.
- **Mapa vigente como candidato**: `datos/composicion/<territorio>.csv` compite con el resto; si incumple el núcleo, se intenta una reparación mínima y determinista.
- **Implementación**: «motor 2», en `ddd_motor2/`. Los ensembles de planes alternativos están en `ddd_ensemble/` y `docs/ENSEMBLES_GERRYCHAIN.md`.

Límites (ver §7 de `DESLINDE_1_0.md`): el ganador es el mejor de un conjunto finito de candidatos, no un óptimo demostrado; y la reproducibilidad bit a bit exige las mismas entradas, `PYTHONHASHSEED=0` y el mismo entorno.

## Arquitectura y ejecución

Un repositorio, una rama permanente (`main`), un motor común (`ddd_core/`, `modulos/`, `herramientas/`, `ddd_motor2/`) y contratos territoriales declarativos en `territorios/<id>/`. La cadena mantiene separadas la preparación territorial, la preparación electoral, la generación territorial y la incorporación posterior de resultados (módulos M01–M08). Fases P00–P60: `docs/ARQUITECTURA/FRAMEWORK_AGENTES_Y_ESTRUCTURA.md`; visión multiterritorio: `docs/ARQUITECTURA_MULTI_TERRITORIO.md`.

Se ejecuta con flujos de GitHub Actions (`.github/workflows/`):

| Fase | Flujo | Fichero |
|---|---|---|
| P00 | **P00 Campaña**: campaña de uno o varios territorios (cadena por territorio) | `p00-campana.yml` |
| P00 | **P00 Campaña** (nueva): campaña de uno o varios territorios, legislatura vigente o generales históricas (solo comprobar · comprobar y lanzar); el Gestor se retiró en T-591a-2 | `p00-campana.yml` |
| P40 | **P40 Publicación**: despliegue del visor público | `p40-publicacion.yml` |

El visor solo muestra lo registrado en `orchestracion/publicaciones_visor.json`. Guía operativa: `docs/INVENTARIO_OPERATIVO.md`.

## Estructura de carpetas

| Carpeta | Contenido |
|---|---|
| `ddd_core/`, `modulos/` | Núcleo y módulos M01–M08 de la cadena |
| `ddd_motor2/` | Motor 2 (Deslinde 1.0): reglas, candidatos, competición, semilla |
| `ddd_ensemble/` | Ensembles de planes alternativos |
| `herramientas/` | Scripts de operación, auditoría y baterías |
| `territorios/` | Contrato, entradas, resultados y evidencias por territorio |
| `configuracion/`, `pruebas/schemas/` | Política de generación, tablas maestras y esquemas |
| `fuentes/`, `inputs/` | Catálogo de fuentes oficiales y entradas con sha256 |
| `datos/` | Composición del mapa vigente y resultados electorales |
| `datos/datos_abiertos/` | Paquete de datos abiertos (ver abajo) |
| `orchestracion/` | Campañas, catálogo de procedencia, registro de publicaciones |
| `web/visor/`, `web/dashboard/` | Visor público y dashboard |
| `documentacion/documentacion_publica/` | Sitio de documentación |
| `docs/` | Arquitectura, guías, estudios y registro de cambios |
| `tests/`, `pruebas/evals/` | Pruebas y conjunto de oro |
| `legacy/` | Copias anteriores de los ficheros versionados |

## Datos abiertos

`datos/datos_abiertos/` contiene, por territorio, los distritos en GeoJSON, el ganador por distrito de las generales de 2023 en CSV y una ficha estática de cada distrito. `datos/datos_abiertos/INDEX.json` recoge run de origen y sha256 de cada fichero. Detalle y licencia: `datos/datos_abiertos/README.md`.

## Cómo reproducir

1. Las dependencias están fijadas en los ficheros `requirements*.lock` y el entorno en el `Dockerfile`.
2. En local, con Docker: `./operacion/ddd-local.sh comprobar` y `./operacion/ddd-local.sh construir`; el resto de operaciones están en `docs/INSTALACION_LOCAL.md`.
3. La ejecución territorial se lanza con «P00 Campaña» o con el Gestor (arriba). El motor se ejecuta con `PYTHONHASHSEED=0`; sin él, `competir` falla cerrado.
4. Los datos abiertos se verifican con `sha256sum` contra `datos/datos_abiertos/INDEX.json`.
5. Pruebas: `python -m unittest discover tests`.

## Fuentes oficiales y licencias

- **INE**: secciones censales, seccionado y padrón. Sus códigos territoriales están en `fuentes/ine_codigos_territoriales_2026-11-10/` con `SHA256SUMS`.
- **Ministerio del Interior (Infoelectoral)**: resultados electorales.
- **BOE**: escaños y normativa electoral.
- Catálogo de fuentes: `fuentes/catalogo_oficial.yaml`; las entradas de cada territorio llevan su sha256 en el contrato (`generation_state.source_inputs`).
- Otros componentes: GitHub (repositorio y Actions), Cloudflare R2 (archivo de artefactos), GerryChain, MapLibre y OpenStreetMap (visor), Zensical (documentación), Zenodo y ORCID (archivo y citación), Sigstore (firma y atestación).

Las fuentes oficiales conservan sus propias condiciones de reutilización.

- **Código**: [PolyForm Strict 1.0.0](https://polyformproject.org/licenses/strict/1.0.0) (`LICENSE`), desde el 28-11-2026: se puede leer y ejecutar sin fines comerciales (investigación, comprobación); no se puede distribuir ni modificar. Del 14 al 28-11-2026 rigió la licencia propia 1.1.0 (`legacy/licencias/`); lo publicado antes bajo Apache-2.0 conserva esa licencia para quien lo recibió. Material de terceros y demás avisos: `archivo/AVISOS_LICENCIA.md`.
- **Datos** (`datos/datos_abiertos/`): CC BY 4.0, citando «Diputado de Distrito» y el run de procedencia.

## Cómo citar

Jesus Murciego (Independent researcher). *Diputado de Distrito: motor reproducible de distritos uninominales*. Software, versión 4.9.0 (la versión citada sigue a `CITATION.cff`; se actualiza en el corte 5.0.0). <https://github.com/jfmurciego/DiputadodeDistrito>.

Metadatos en `CITATION.cff` y `.zenodo.json`. Serie de versiones de mapa en Zenodo: DOI de concepto (resuelve a la última; no es la cita del proyecto entero) [10.5281/zenodo.24448721](https://doi.org/10.5281/zenodo.24448721). Para citar un mapa concreto, usa su DOI de versión; el depósito de la primera versión (mapa de Huesca) es [10.5281/zenodo.24093968](https://doi.org/10.5281/zenodo.24093968). El depósito contiene el código fuente de esa versión; el paquete firmado y su manifiesto están en la Release de GitHub.
