# Plan de medición de los parches restantes del motor de mapas

Fecha: 2026-12-11. Base: `origin/main` tras #1510 (P43 retirado). Solo documentación: no cambia código, contratos ni política.
Fuente: `archivo/docs/ESTUDIOS/T667_INVENTARIO_PARCHES/INVENTARIO.md` (ids y evidencia) e `archivo/docs/ESTUDIOS/TA_RETIRADA_PARCHES/INVENTARIO.md` (inventario del 05-12).
Alcance: P01-P07, P21-P29, P33-P42, P44-P46 y P60. (P43 retirado en #1510; P08, P20 y P58-P59 retirados antes.)
La decisión de retirar cada parche es del propietario; este plan solo dice qué cambia y cómo medirlo.

## 1. Método común

- **Referencia:** el mapa de 2026 publicado de cada provincia (`motor/datos/composicion/runs`, sha256 del MANIFEST) y su `huella_resultado`.
- **Variante:** una rama `medicion/<lote>` con el parche apagado (clave de contrato o política a su valor general, o la rama del código desactivada). Nunca en `main`.
- **Ejecución:** P00 «Solo el mapa» sobre la rama, solo los territorios del parche (columna «Dónde»), con la semilla y la imagen fijas. Si el contrato cambia de sha256, `DURABLE_LINEAGE_INCOMPATIBLE` obliga a «Generar desde fuente territorial acreditada».
- **Comparación (solo lectura):** P80 «comparar con el publicado» (`comparar_particion_p30.py`, sin etiqueta de distrito): ¿misma partición? Si no, secciones y distritos que cambian y población de cada lado; además `veredicto` de la puerta (suelo, techo, mixtos). P80 «huellas del motor» (`comparar_huellas_motor.py`) para comprobar que solo cambia la huella esperada.
- **Resultado por parche:** (A) misma partición y misma huella de resultado: se puede retirar sin tocar mapas; (B) cambia el mapa pero la puerta sigue en verde: criterio del propietario; (C) la puerta se pone en rojo: el parche es regla real (pasa a clase b con la prueba).
- **Coste:** los parches de código genérico (P33-P42) tocan `motor/ddd_core` o `motor/modulos`, que cambian la huella M05 de todos los territorios. Se miden juntos en una sola rama (un solo coste de 52) y solo se separan por parche si el conjunto da B o C.
- **Criterio de parada por parche:** una sola pasada; si falla la infraestructura, reintentos de la ficha vigente. Un cambio de mapa no es fallo: se informa.

## 2. Lote 0 · solo lectura, sin generar (primero)

| id | Qué criterio o huella cambia | Cómo medirlo | Dónde |
|---|---|---|---|
| P44 copia de la exención de techo en Deslinde (`deslinde/exenciones.py`) | Ninguna regla. Cambia la huella de código de la fase 5 (`ddd_core`) | Test que ya vigila la igualdad con `population_cap_exemptions.py`; sin generación. Se retira junto a P33-P41 para pagar la invalidación M05 una sola vez | — |
| P45 opciones de criterio y perfil de compatibilidad (`reglas/modelo.py`, `adaptadores.py`) | Veredicto del validador y de Deslinde donde hoy se usa la opción no por defecto | Pasar `validar_ejecucion.py` sobre los 52 mapas publicados con la regla única y comparar veredictos con los guardados | 52 nac |
| P46 «primera» partición frente a «todas» (`validar_ejecucion.py:68-70`, `modelo.py:165`) | Veredicto de suelo en territorios con particiones exentas distintas | Igual que P45; solo importan los territorios con exención de partición (nac07, nac35, nac38 y aut04, aut05) | 5 |

Si ningún veredicto cambia, P44-P46 se retiran sin medir más. Si alguno cambia, pasa a B y decide el propietario.

## 3. Lote 1 · exenciones de suelo por municipio (solo contratos)

Cambia el sha256 del contrato (regeneración desde fuente). Los criterios no cambian en el motor: solo se quita la exención, y el motor general debe hallar mapa sin ella.
Cautela: P23, P24 y P26 dependen de que la escalera de Deslinde (D-268, T-687) cubra el caso; sin ella se espera C.

| id | Qué cambia | Cómo medirlo | Dónde |
|---|---|---|---|
| P21 Alcalá de los Gazules, Alcalá del Valle, Algodonales, Aguadulce | Suelo por distrito de esos cuatro | Quitar `population_floor_exempt` de los cuatro; P00 en aut01; ¿hay distrito bajo el suelo? | aut01 |
| P22 Beniel | Suelo del distrito de Beniel (enclave de Murcia) | Igual, aut14 | aut14 |
| P23 Fuengirola | Suelo; D-6 dice que es estructural | Igual, y comprobar el certificado de Deslinde | nac29, congreso350_malaga |
| P24 Águilas | Suelo; argumento aritmético 152.095 > 137.265 | Igual | nac30, congreso350_murcia |
| P25 Cornellà de Llobregat | Suelo | Igual | nac08, congreso350_barcelona |
| P26 San Fernando | Suelo | Igual | nac11, congreso350_cadiz |
| P27 Cangas | Suelo | Igual | nac36, congreso350_pontevedra |
| P28 Mogán | Suelo (con P08 ya retirado) | Igual | nac35 |
| P29 copias en los gemelos | Se mide con su original | Las mismas ejecuciones | los cinco `congreso350_*` |

## 4. Lote 2 · umbrales y preferencias por territorio (política y contrato)

Cambia el sha256 de la política o del contrato del territorio. Comprobar con «huellas del motor» que solo cambian los territorios esperados.

| id | Qué cambia | Cómo medirlo | Dónde |
|---|---|---|---|
| P01 atomicidad 1,25 → 1,75 | Qué municipios se pueden partir; huella del mapa | Variante con el valor general; P00 y comparar | aut01 |
| P02 igual | igual | igual | aut09 |
| P03 igual | igual | igual | aut16 |
| P04 atomicidad 1,5 → 1,75 | igual (Torrevieja, Pilar de la Horadada) | igual | aut10 |
| P05 suelo y tolerancia 0,50 → 0,80 | Suelo; hay 44 secciones indivisibles, se espera C | Variante; si es C, anotar el suelo mínimo que sí cierra (barrido 0,50-0,80) | aut19 |
| P06 techo 1,16 → 1,15 | Techo; distrito de dos municipios a 1,159 | Variante; ¿cierra con otra agrupación? | nac11, congreso350_cadiz |
| P07 techo 1,28 → general | Techo en Mallorca (se pasa por 391 hab.) | Variante | nac07 |
| P60 recargo por comarca 0,3 → sin clave | Mapas candidatos y ganador del ensemble de Aragón | `barrer_comarca_surcharge_aragon.py` con 0,0 frente a 0,3; comparar la partición del ganador | aut02 |

P05, P06 y P07 coinciden con exenciones y techos que decide el propietario (criterio): el resultado B o C se le presenta con la cifra.

## 5. Lote 3 · heurísticas del motor (código, una rama común)

Rama `medicion/heuristicas` con las ramas de código P33-P41 desactivadas por interruptor (sin cambiar valores por defecto en `main`). Primero un paso 0 sin coste: en los logs de los runs vigentes, ¿se activa cada heurística en ese territorio? Si no se activa en ningún territorio, es A por construcción (solo cambia la huella de código).

| id | Qué cambia | Cómo medirlo | Dónde (origen y contrato) |
|---|---|---|---|
| P33 alivio de residuos | Partición de la parte sobrante de un municipio dividido | Rama común; comparar | nac30 (Murcia), aut14 |
| P34 alivio en dos saltos | igual, Benalmádena y Torremolinos | igual | nac29 |
| P35 reintento con núcleo cerrado extra | Elche + Santa Pola | igual | nac03 |
| P36 unidad flexible `:F` | Fase 4/5 en Vitoria | igual | nac01 y aut16 |
| P37 reparación de núcleos y cadena de reintentos | Siembra de todos los territorios que reintentan | igual, los 52 (es genérico) | 52 nac |
| P38 movimiento que reduce violación | Búsqueda local de Madrid | igual | nac28, congreso350_madrid |
| P39 disciplina municipal por movimiento | Máximo de mixtos; si se apaga, hay riesgo de reabrir mixtos | igual; vigilar el veredicto de mixtos (esperado C) | nac05 (Ávila) y los 52 |
| P40 reparación de población por contrato (19 territorios) | Reparación de población en esos contratos; cambia el sha256 de los contratos | Quitar el bloque `repair`/`private_annealing` de cada uno; P00 | aut01, 04, 05, 07, 09, 10, 12-17; nac03, 07, 08, 11, 28, 29, 36 |
| P41 anclas de municipios exentos | Aplicación de la exención al distrito correcto (Cádiz) | Rama común; solo importa mientras haya exenciones (lote 1) | nac11 y territorios con exención |
| P56 suelo por distrito, P57 troceo de Asturias y Extremadura | Fuera del encargo salvo petición; P57 cambia la preparación de aut03 y aut11 | Si se pide: aut03 y aut11 con los valores generales | aut03, aut11 |
| P42 resolutor exacto sin exenciones, varias circunscripciones ni K grande | Alcance del resolutor exacto de Deslinde | No se retira: es una limitación. Se mide cuántos de los 52 quedan fuera tras los lotes 1 y 2 | 52 nac |

Orden: paso 0 (gratis) → rama común en los territorios de origen (unos 15) → los 52 solo si P37 o P39 dan A en el origen.

## 6. Lo que debe lanzar el Operador (tras fusionar este plan)

1. **Ahora, sin generar:** P80 «huellas del motor» sobre `main` (línea base) y, cuando existan las ramas, sobre cada una.
2. **Lote 0:** validador sobre los 52 publicados (lo hago yo en local; no hace falta lanzar nada).
3. **Lotes 1 y 2:** una rama `medicion/lote1` y otra `medicion/lote2` (las preparo yo); P00 «Solo el mapa» con «Generar desde fuente territorial acreditada» en los territorios de las tablas (lote 1: 11 territorios con gemelos; lote 2: 7), luego P80 «comparar con el publicado» (`territorio:run`).
4. **Lote 3:** rama `medicion/heuristicas`; P00 en unos 15 territorios de origen y después, si procede, en los 52.
5. Todo en ramas y sin publicar. Coste estimado: lotes 1 y 2 unos 18 territorios, lote 3 unos 15 (hasta 52). Dentro del tope semanal de la ficha.
6. **Autorización:** la ficha `2026-12-12_semana-autonoma-2` deja FUERA «cambiar los criterios del motor». Medir en una rama sin fusionar no los cambia, pero el Operador debe confirmarlo con el propietario antes de lanzar.

## 7. Decisión del propietario

Por cada parche, tras la medición: A retirar; B retirar con el cambio de mapa visto; C quedarse como regla declarada (clase b) con la prueba. Nada se retira sin esa decisión.
