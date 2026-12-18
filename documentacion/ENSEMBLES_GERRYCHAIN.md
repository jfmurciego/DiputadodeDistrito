# Ensembles territoriales con GerryChain

**Versión:** 1.2.0 — 2026-12-18
**Anterior:** `archivo/legacy/docs/ENSEMBLES_GERRYCHAIN_v1.1.1_20261218.md`

GerryChain/ReCom es un motor M05 alternativo. M01–M05 producen una partición
inicial válida y M06–M08 siguen consumiendo el campo `district_id`. El motor
canónico continúa siendo el predeterminado.

## Contrato y reproducibilidad

La unión M03–M05 se realiza exclusivamente por `M03.nodes[].id` y
`M05.CUSEC_KEY`. `ddd_unit_id` es una unidad atómica y puede repetirse. Cada
plan deriva semillas explícitas del territorio, la huella SHA-256 de M03/M05 y
la tabla comarcal, el perfil y el ordinal.

Son puertas duras: universo de secciones, K, límites de población, provincia y
reparto provincial, atomicidad, disciplina municipal, distritos urbanos
cerrados, contigüidad del grafo de secciones y continuidad del grafo de
componentes poligonales. Esta última puerta impide que una sección
`MultiPolygon` oculte piezas territoriales separadas. La comarca es un objetivo ponderado y se informa con
fragmentación, retención de población y entropía. La forma se mide sobre la
geometría real con Polsby–Popper; el número de aristas cortadas se conserva
como señal secundaria, no como sustituto geométrico.

Antes de crear la matriz, una puerta independiente vuelve a medir cada arista
en `EPSG:25830`, excluye contactos exclusivamente puntuales y comprueba la
contigüidad del territorio y de todos los distritos. Una segunda disolución
independiente exige además una sola pieza por distrito, salvo excepción
territorial explícita. Aragón exige al menos un metro de frontera compartida.
Una base inválida bloquea el lote completo antes de iniciar sus cinco perfiles.

## Límites del contrato: sin valores por defecto

Suelo, techo y atomicidad municipal (`population_floor_ratio`, `population_cap_ratio`,
`municipality_atomicity_limit_ratio`) los declara el contrato del territorio; el ensemble no tiene
valores por defecto. Si la sección `contract` de la configuración omite alguno, o no es un número
finito, el ejecutor se detiene antes de crear el plan con el código `ENSEMBLE_CONTRACT_LIMITS`. Suelo,
techo y tolerancia se comparan con aritmética exacta (`Fraction`, sin holgura): un distrito justo en
el límite cumple y uno por encima del techo o por debajo del suelo no. Los valores siguen siendo
decisión del propietario.

## Qué se puede afirmar de un ensemble

El informe `analysis/statistical-summary.json` lleva un bloque `interpretation` con, por métrica, el
R-hat dividido entre cadenas, el tamaño efectivo de muestra (ESS) y la autocorrelación (retardos 1, 5
y 10), calculados sobre las observaciones almacenadas de cada cadena. El descarte inicial
(`statistical.mixing.burn_in_steps`, por defecto 0) quita los primeros pasos de cada cadena de las
distribuciones y de los diagnósticos; con 0 el resto del informe no cambia.

Los umbrales (`statistical.mixing.rhat_max`, `ess_min`, `autocorrelation_lag1_max`) son opcionales y
no tienen valor por defecto. Sin ninguno, el informe publica los valores y la frase «sin umbral
declarado»: no afirma ni descarta la mezcla y el percentil de favorabilidad se publica. Con alguno
declarado, una métrica que lo incumple (o que no puede evaluarse) levanta bandera roja y el
percentil de favorabilidad y el percentil crudo pasan a `null`; las métricas constantes no cuentan. Lo no evaluable incluye valores no
finitos (NaN o infinito), una sola cadena, pocas observaciones, cadenas fijas en valores distintos cuando el umbral declarado no puede
calcularse sobre ellas y que no haya ninguna métrica evaluada (sin datos o solo métricas constantes): el informe lo dice con «no
evaluable» o «ninguna métrica evaluada», nunca con «ninguna métrica incumple».

Se puede afirmar:

- los valores de R-hat, ESS y autocorrelación publicados, con el descarte inicial indicado;
- con umbrales declarados y sin bandera roja, que no hay evidencia de falta de mezcla en las
  métricas medidas (no que la haya);
- que el mapa de referencia ocupa una posición (percentil) entre los estados visitados.

No se puede afirmar:

- que las cadenas hayan mezclado: R-hat y ESS solo pueden refutar la mezcla, no demostrarla;
- que la muestra siga una distribución objetivo conocida, por ejemplo uniforme sobre los mapas
  válidos: la cadena no lo verifica;
- que las observaciones sean independientes: están autocorrelacionadas y el ESS es menor que su número;
- que el percentil de favorabilidad sea una probabilidad o una prueba de imparcialidad o de sesgo del
  mapa de referencia;
- que el ESS y la autocorrelación estén en pasos de la cadena cuando hay muestreo por reservorio
  (cadenas más largas que `max_samples`): se miden en observaciones almacenadas, con retardos no
  equiespaciados, y son orientativos.

## Operación

La entrada humana principal es **Operación territorial DDD — M01 a M08**. La
operación **Generar alternativas GerryChain** llama al workflow reutilizable en
tres fases:

1. `synthetic`: pruebas unitarias, integración real de ReCom y lote sintético.
2. `aragon_10`: prepara M01–M05 una sola vez, valida la topología métrica y
   ejecuta dos alternativas por
   cada uno de los cinco perfiles.
3. `aragon_50`: exige además `PROMOVER_ARAGON_50`; esta confirmación declara
   que el piloto de 10 terminó completo y que su coste y publicación fueron
   revisados.

Los resultados no se incorporan al repositorio. Se publican como artefacto y
como release borrador. La página solo se despliega cuando todas las
alternativas cumplen las restricciones. Un lote parcial conserva la matriz de
reintento y puede diagnosticarse sin publicar una galería incompleta.

El entorno se instala desde `operacion/requirements-ensemble.lock`, separado del
`operacion/requirements.lock` canónico para no modificar las dependencias de producción.

## Primera ejecución autorizada

En GitHub Actions, abrir **Operación territorial DDD — M01 a M08** y seleccionar:

- territorio: **Aragón**;
- operación: **Generar alternativas GerryChain**;
- fase: **Piloto Aragón — 10 alternativas**;
- autorización: `EXECUTE_WITH_EXPLICIT_USER_AUTHORIZATION`.

El piloto genera diez candidatos, conserva resultados reanudables en una
release borrador y solo publica la galería si los diez superan todas las puertas.
No usar `aragon_50` hasta revisar duración, memoria, formas y retención comarcal
del piloto.
