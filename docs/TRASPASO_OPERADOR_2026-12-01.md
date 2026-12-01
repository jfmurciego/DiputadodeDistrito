# Traspaso del Operador — 2026-12-01

VERSIÓN: 1.0.0
FECHA: 2026-12-01
ESTADO: activo
CAMBIOS: traspaso nuevo por relevo de rol (D-238): el Coordinador abre un Operador nuevo en el entorno «DDD Operador» (`DDD_ROL=operador`).
MOTIVO: D-160 y D-238. Operador saliente: session_01KQDtFu6q11dDZsn1qikKDd (sucesor del que archivé, session_01KQDtFtZAFmbMHyrYt5nvU2).
ANTERIOR: docs/TRASPASO_OPERADOR_2026-11-30b.md

> **Aviso (D-52, D-160).** Nada de lo de abajo se hereda. El sucesor solo acepta las frases anotadas en las fichas si el propietario dice UNA VEZ en su chat: «las frases anotadas en su ficha valen para el Operador sucesor». Sin esa frase, pide repetirlas.

## Sesiones vivas
- Planificador: session_01KQDtFtbjHrVwhhgHnNE6nU figura INACTIVO (los mensajes no se entregan); pasa todo por el Coordinador.
- Coordinador: session_01KQDtFsRapKvmmZaWddgWeF.
- Implementadores: T-608 (session_01KQDtFqmekafMoDn2rJPtpb, hecho), T-610 (session_01KQDtFvLvrjuRotp9EAUqv3, hecho), T-612 (session_01KQDtFtRmWpRMm5ukxQzSGZ, en curso: Tarragona, ruta `catalogo_territorios_espana_2025.yaml`).

## Frases del propietario recibidas (literales; hora aproximada en Europe/Madrid)
1. 30-11 ~00:24 (UTC 23:24Z): «Autorizo el borrado de las 12.514 ejecuciones de la ola 1 tal como figura en la ficha 2026-11-30_borrado-ejecuciones-ola1.» Caduca 01-12 23:24Z (24 h). El 01-12 aclaró: «Un error 500 cuenta como transitorio; reintenta el borrado de la ola 1.» y el 01-12 ~15:45 «si, relanza».
2. 01-12 ~07:40: «Autorizo la ficha 2026-11-29_regeneracion-exacto-un-hilo, fase prueba (Tarragona), con un gasto semanal del 35 %.» (agotada con el primer fallo).
3. 01-12 ~09:55: «Autorizo la ficha de regeneración 2.0.0 (docs/autorizaciones/2026-11-29_regeneracion-exacto-un-hilo.md), fase prueba: una nueva ejecución de Tarragona, solo mapas, sin publicar, tras el arreglo de las fuentes de 2025.»
4. 01-12 ~10:00: «Autorizo la campaña "cierre de frentes" (D-243) hasta el 08-12: …» (texto íntegro en `docs/autorizaciones/2026-12-01_cierre-de-frentes.md`) y poco después «Autorizo la ficha 2026-12-01_cierre-de-frentes». Caduca 08-12 23:59.
5. 01-12 ~10:30: «Autorizo borrar las ejecuciones de los workflows retirados de main hasta el 08-12: "P00 Campaña — Elección", "P90 Automático — Fusión automática", "P90 Automático — Revisor de PR", la "P00 Campaña" antigua, "P00 Campaña — Gestor", "P00 Campaña — Legislatura", "P00 Campaña — cadena de un territorio" e "Interno · P40 Puerta de validación". Cada uno solo después de que su fichero haya salido de main. Un reintento ante errores 5xx de GitHub. Fuera: cualquier otro workflow y R2.» Cuidado: «P00 Campaña» tiene dos workflows; la nueva (`p00-campana.yml`) NO se borra; la antigua es `ejecucion-completa-proyecto.yml`.
6. 01-12 ~12:30: «Autorizo subir a R2 el ZIP del callejero del INE para "Busca tu distrito".» (la nube no tiene claves de R2; la subida la hizo el propietario a mano, 01-12 ~14:30; no verificado, véase abajo).

## En vuelo
- Ningún run mío. Último de Tarragona: 46637207433 (FALLO, ver abajo). Hay procesos locales de borrado de la ola 1 (ver abajo); mueren con este chat.

## Borrado de ejecuciones de la ola 1 (ficha `2026-11-30_borrado-ejecuciones-ola1.md`)
- Inventario: 12.514 ejecuciones de 103 procesos retirados; los ids están en `ids.json` del scratchpad del saliente (se pierde: el sucesor regenera con `herramientas`/`docs/ESTUDIOS/T585_LIMPIEZA_WORKFLOWS/inventario_ola1.py` y borra con `DELETE repos/<r>/actions/runs/{id}`; 404 = ya borrada; reintenta 429, 500, 502, 503, 504 hasta 8 veces).
- Estado al escribir esto (13:58Z): total de ejecuciones del repositorio 16.049 (de 25.393 al empezar; objetivo ≈ 12.879). Tres procesos borrando en paralelo, ~90/min.
- Al terminar: comprobar por API que los 103 procesos están a cero, informar `CONFIRMADO` al Coordinador y anotar frases y resultado en la ficha (PR de docs). Un proceso en segundo plano máximo de 2 h; hay que relanzar por tandas.

## Campaña «cierre de frentes» (ficha `2026-12-01_cierre-de-frentes.md`)
1. **Tarragona (nac43), regeneración, solo mapas, sin publicar.** Cinco intentos, todos con fallos no transitorios en cadena: paquete 2023 (T-600), import `herramientas` (T-608), paquete 2025 inexistente en R2 (T-610), ruta `configuracion/catalogo_territorios_espana_2025.yaml` fuera de `RUTAS_ROBOT` (run 46637207433, T-612 en curso). Relanzar tras T-612 en `main` con CI en verde: «Solo comprobar» (P00, `territorios=nac43`, `publicar=no`) y luego «Comprobar y lanzar». Esperado: composición `15b3f2286b60…`, competición < 30 min, tope 120 min, sin reintentos. Después Madrid (nac28), Barcelona (nac08) y las olas.
2. **Publicar el sitio (P40 «Solo el sitio»)** cuando T-615 (portada) esté en `main`; el Coordinador avisa. Antes comprobar en el log del paso de «Busca tu distrito» el `::warning::` de degradación o su ausencia: el callejero (`arc-e/fuentes/ine/caj_esp_072023_1f17e473ae5b.zip`) lo subió el propietario a mano y NO está verificado. Si falta, el buscador no debe aparecer en el sitio. Al publicar, mandar al Coordinador la URL y la hora.
3. **Prueba P80 (T-598a):** hecha, cumple (PRODUCTO_R2 y RECIBIDO, 0 artefactos); falla por paquete 2023 (T-609 en main).
4. **Borrado de runs retirados:** nada borrable aún; ningún fichero listado ha salido de `main`. Vigilar T-591a (Gestor #1148, Legislatura, P00 antigua), PR del P90 y la cadena; al salir cada fichero, repetir la comprobación contra `main` y borrar solo ese workflow (con su lista de ids en la ficha).
5. **Cloudflare:** lista de corte 1.1.0 (#1133), ficha `2026-12-01_corte-cloudflare-preparacion.md` en BORRADOR. Falta R3 (`visor/v4/mapa/datos.json` vacío), D1-D4 del propietario y una segunda P40 completa. Los dominios están bloqueados desde la nube.

## Gasto semanal (D-46)
Medido 01-12: 1.631,7 min en la comprobación de la P00 (10,9 %) y 5.112 min (34,1 %) en la medición completa de las 00:36Z; usar la mayor hasta aclarar la ventana. Tope de la campaña: 70 % (10.500 min).

## Lecciones
- Tras `create_session`/relevo no se lanza ni se publica hasta que el propietario dé la frase en el chat del nuevo.
- Un proceso en segundo plano se corta a las 2 h; los largos se dividen en tramos y se lanzan con `run_in_background`, no con `&`.
- `p00-campana.yml` lanza la cadena; cada fallo no transitorio se aparta y se encarga al Coordinador con la causa en una línea.
- El log de un job con `gh api repos/<r>/actions/jobs/<id>/logs` funciona desde la nube; filtra `##[error]`.
- Hay una «prueba de humo» automática del P00 por cada PR que toca workflows (run no lanzado por una sesión).
