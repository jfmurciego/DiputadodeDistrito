# Traspaso del Operador — 2026-12-01

VERSIÓN: 1.0.0
FECHA: 2026-12-01
ESTADO: activo
CAMBIOS: traspaso nuevo por relevo de rol (D-238): el Coordinador abre un Operador nuevo en el entorno «DDD Operador» (`DDD_ROL=operador`).
MOTIVO: D-160 y D-238. Operador saliente: session_01KQDtFu6q11dDZsn1qikKDd (sucesor del que archivé, session_01KQDtFtZAFmbMHyrYt5nvU2).
ANTERIOR: archivo/docs/TRASPASO_OPERADOR_2026-11-30b.md

> **Aviso (D-52, D-160).** Nada de lo de abajo se hereda: una autorización D-52 nunca pasa por traspaso ni por `send_message`. Para que el Operador nuevo lance, borre o publique, el propietario repite en el chat del sucesor la frase de cada campaña nombrando su ficha (con el gasto semanal D-46 a la vista). Las frases literales de abajo son un registro de lo ocurrido, no una autorización.

## Sesiones vivas
- Planificador nuevo: session_01KQDtFvU3z6LpGYG4HD3b3e («DDD Planificador»); el anterior (…bjHrVwhhgHnNE6nU) está archivado.
- Coordinador: session_01KQDtFsRapKvmmZaWddgWeF.
- Implementadores: T-608 (session_01KQDtFqmekafMoDn2rJPtpb, hecho), T-610 (session_01KQDtFvLvrjuRotp9EAUqv3, hecho), T-612 (session_01KQDtFtRmWpRMm5ukxQzSGZ, en curso: Tarragona, ruta `catalogo_territorios_espana_2025.yaml`).

## Frases del propietario recibidas (literales; hora aproximada en Europe/Madrid)
1. 30-11 ~00:24 (UTC 23:24Z): «Autorizo el borrado de las 12.514 ejecuciones de la ola 1 tal como figura en la ficha 2026-11-30_borrado-ejecuciones-ola1.» Caduca 01-12 23:24Z (24 h; las aclaraciones posteriores no la renuevan). El 01-12 aclaró: «Un error 500 cuenta como transitorio; reintenta el borrado de la ola 1.» y el 01-12 ~15:45 «si, relanza».
2. 01-12 ~07:40: «Autorizo la ficha 2026-11-29_regeneracion-exacto-un-hilo, fase prueba (Tarragona), con un gasto semanal del 35 %.» (agotada con el primer fallo).
3. 01-12 ~09:55: «Autorizo la ficha de regeneración 2.0.0 (documentacion/autorizaciones/2026-11-29_regeneracion-exacto-un-hilo.md), fase prueba: una nueva ejecución de Tarragona, solo mapas, sin publicar, tras el arreglo de las fuentes de 2025.»
4. 01-12 ~10:00: «Autorizo la campaña "cierre de frentes" (D-243) hasta el 08-12: …» (texto íntegro en `documentacion/autorizaciones/2026-12-01_cierre-de-frentes.md`) y poco después «Autorizo la ficha 2026-12-01_cierre-de-frentes». Caduca 08-12 23:59.
5. 01-12 (hora exacta no conservada, entre las ~10:15 y las 11:00 Madrid): «Autorizo borrar las ejecuciones de los workflows retirados de main hasta el 08-12: "P00 Campaña — Elección", "P90 Automático — Fusión automática", "P90 Automático — Revisor de PR", la "P00 Campaña" antigua, "P00 Campaña — Gestor", "P00 Campaña — Legislatura", "P00 Campaña — cadena de un territorio" e "Interno · P40 Puerta de validación". Cada uno solo después de que su fichero haya salido de main. Un reintento ante errores 5xx de GitHub. Fuera: cualquier otro workflow y R2.» Cuidado: «P00 Campaña» tiene dos workflows; la nueva (`p00-campana.yml`) NO se borra; la antigua es `ejecucion-completa-proyecto.yml`.
6. 01-12 (hora exacta no conservada, hacia las 13:30 Madrid): «Autorizo subir a R2 el ZIP del callejero del INE para "Busca tu distrito".» (la nube no tiene claves de R2; la subida la hizo el propietario a mano, 01-12 ~14:30; no verificado, véase abajo).

## En vuelo
- Nada. Sin runs míos vivos ni procesos de borrado. Último P40: 46674808241 (Pages OK; R2 FALLA, ver abajo). Último P00 de Tarragona: 46637207433 (FALLO).

## Borrados de ejecuciones (hechos, 01-12 ~16:45 Europe/Madrid)
- **Ola 1** (ficha `2026-11-30_borrado-ejecuciones-ola1.md`): CONFIRMADO. Inventario de solo lectura repetido a las 14:51Z: los 103 procesos a cero ejecuciones (12.514 borradas).
- **Workflows retirados** (frase 5): ya habían salido de `main` `auto-merge.yml`, `revisor-pr.yml` y `gestor-campanas.yml`; 8.616 ejecuciones completadas borradas (5.652 + 2.030 + 934); comprobado a 0 al terminar. Total de ejecuciones del repositorio: 25.393 → 4.637. Un fallo transitorio («unexpected end of JSON input») reintentado una vez.
- Siguen en `main` (NO se borran aún): `ejecucion-completa-proyecto.yml` (2.524), `preparacion-legislatura-vigente.yml` (375), `p00-cadena.yml`, `_reutilizable-puerta-validacion.yml` (26). «P00 Campaña — Elección» no se encontró con ese nombre. Al salir cada fichero: repetir la comprobación contra `main` y borrar solo ese (un reintento ante 5xx). Nunca `p00-campana.yml` ni `p90-automatico.yml`.

## Campaña «cierre de frentes» (ficha `2026-12-01_cierre-de-frentes.md`)
1. **Tarragona (nac43), regeneración, solo mapas, sin publicar.** Cinco intentos, todos con fallos no transitorios en cadena: paquete 2023 (T-600), import `herramientas` (T-608), paquete 2025 inexistente en R2 (T-610), ruta `motor/configuracion/catalogo_territorios_espana_2025.yaml` fuera de `RUTAS_ROBOT` (run 46637207433, T-612 en curso). Relanzar tras T-612 en `main` con CI en verde: «Solo comprobar» (P00, `territorios=nac43`, `publicar=no`) y luego «Comprobar y lanzar». Esperado: composición `15b3f2286b60…`, competición < 30 min, tope 120 min, sin reintentos. Después Madrid (nac28), Barcelona (nac08) y las olas.
2. **Publicación del sitio** (P40 «Solo el sitio», run 46674808241, 15:04Z, `main` bd0e3eb3): Pages desplegada con la portada T-615 y «Busca tu distrito» encontró el callejero (sin ::warning::; verificado). La subida a R2 FALLA: job «Subir datos y sitio a R2» 142752919823, `RUTA_NO_VALIDA: '_sitio/ficheros.sha256'` → `R2_SUBIDA_FALLIDA`. Pendiente: arreglo de `publicar_sitio_r2.py` con test (lo encarga el Coordinador); después relanzar la P40 «Solo el sitio» dentro de la ficha y comprobar «Subida a R2 completa». R3 ya está (#1140). El propietario aprobó el corte a Cloudflare (D-250); sus pasos los guía el Planificador (session_01KQDtFvU3z6LpGYG4HD3b3e, nuevo).
3. **Prueba P80 (T-598a):** hecha, cumple (PRODUCTO_R2 y RECIBIDO, 0 artefactos); falla por paquete 2023 (T-609 en main).
4. **Borrado de runs retirados:** hecho para P90 Fusión automática, P90 Revisor y Gestor (ver arriba); quedan los que aún estén en `main`.
5. **Cloudflare:** lista de corte 1.1.0 (#1133), ficha `2026-12-01_corte-cloudflare-preparacion.md` en BORRADOR. Falta R3 (`web/visor/v4/mapa/datos.json` vacío), D1-D4 del propietario y una segunda P40 completa. Los dominios están bloqueados desde la nube.

## Gasto semanal (D-46)
Medido 01-12: 1.631,7 min en la comprobación de la P00 (10,9 %) y 5.112 min (34,1 %) en la medición completa de las 00:36Z; usar la mayor hasta aclarar la ventana. Tope de la campaña: 70 % (10.500 min).

## Lecciones
- Tras `create_session`/relevo no se lanza ni se publica hasta que el propietario dé la frase en el chat del nuevo.
- Un proceso en segundo plano se corta a las 2 h; los largos se dividen en tramos y se lanzan con `run_in_background`, no con `&`.
- `p00-campana.yml` lanza la cadena; cada fallo no transitorio se aparta y se encarga al Coordinador con la causa en una línea.
- El log de un job con `gh api repos/<r>/actions/jobs/<id>/logs` funciona desde la nube; filtra `##[error]`.
- Hay una «prueba de humo» automática del P00 por cada PR que toca workflows (run no lanzado por una sesión).
