# T-666 · Deslinde, siguiente versión: lo que falta de D-266 (página para el propietario)

Fecha: 2026-12-02. Ya aprobado (D-267): el núcleo exacto. Es decir, la entrada condicional, la prueba local, el
modelo por municipios, la realización por secciones, el certificado y el presupuesto determinista. Esta página
propone el resto. Se programa después en la misma versión. Todo se trata por clases, nunca por territorio.

## 1. Validación de entradas antes del motor
Cada clase de defecto tiene un código. O se repara con una regla declarada una sola vez, o se para con ese código:
- **Población que falta** (`ENTRADA_POBLACION_FALTA`): para siempre, porque no se inventa población.
- **Sección sin geometría** (`ENTRADA_SIN_GEOMETRIA`): para.
- **Municipio con trozos separados** (`ENTRADA_MUNICIPIO_NO_CONEXO`): se repara con los enlaces declarados (P30, clase b). Si no hay enlace declarado, para.
- **Hueco cartográfico** (`ENTRADA_HUECO`, P31): se repara en la normalización geométrica, con una única tolerancia en metros para todas. Ya no va en cada contrato.
- **Código que cambia entre ediciones** (`ENTRADA_CODIGO_CAMBIADO`): se repara con la tabla oficial de equivalencias, con fuente y sha256. Si no está en la tabla, para.

## 2. Componentes físicos y reparto exacto por componente (islas como regla general)
- Componentes = grafo terrestre más los enlaces declarados (puentes, islas agrupadas por mar si el propietario las declara).
- Para cada componente con población P, los distritos posibles van de ⌈P/techo⌉ a ⌊P/suelo⌋.
- El reparto de K entre componentes es un pequeño problema entero exacto: suma K y desviación mínima. Hamilton con mínimo factible queda como desempate.
- Un componente con el intervalo vacío no es un error. Es una clase con su certificado aritmético:
  - **«isla menor que un distrito»**: 1 distrito exento de suelo (Menorca, Formentera, islas pequeñas de Canarias).
  - **«isla indivisible mayor que el techo»**: 1 distrito exento de techo (Lanzarote con La Graciosa).
- Con esto, las exenciones insulares (P11-P20) salen solas, con la prueba al lado. Desaparecen las exenciones escritas a mano.

## 3. Escalera genérica de relajaciones (se aprueba una vez; nunca por territorio)
Solo se sube un peldaño cuando hay certificado. Cada peldaño afecta únicamente a las unidades del núcleo del certificado:
1. **Enclave bajo el suelo**: un municipio indivisible bajo el suelo que no puede completar un distrito sin pasar del techo. Su distrito queda exento de suelo (Fuengirola, D-6; Águilas).
2. **Unidad indivisible sobre el techo**: queda exenta de techo.
3. **Atomicidad**: se permite partir el municipio indivisible más pequeño del núcleo.
4. **Segundo distrito mixto** en el municipio del núcleo (hoy el canal D-66, que no se usa).

Los umbrales nunca se cambian por territorio. Cada exención resultante lleva su certificado, y la CI lo exige (P47).

## 4. Escala por descomposición
- El modelo por municipios es pequeño siempre (Madrid tiene 179 municipios) y es el que certifica.
- La realización por secciones se hace por zonas: primero los municipios partidos y sus vecinos.
- El resto de la provincia se forma con el método rápido de hoy, sin cambiar reglas.
- Si la zona no cierra, se amplía hasta la provincia entera o se agota el presupuesto. Agotar el presupuesto no es certificado y se informa como tal.

## 5. Calidad sembrada con la solución exacta
- Segunda pasada del modelo, partiendo de la solución factible, con la clave de calidad de hoy (D8), por este orden: fuera de tolerancia, exceso sobre el 8 %, municipios y comarcas partidos, frontera cortada y desvío máximo.
- Después siguen la optimización y la competición de siempre.
- Cuando el resolutor da cota, se publica la distancia al óptimo.

## 6. Determinismo
- Semilla derivada del código oficial del territorio (D-90).
- Resolutor con 1 hilo, semilla 0 y tope en tiempo determinista: misma entrada, mismo mapa, en cualquier máquina.

## 7. Resiliencia probada
- Un generador de casos sintéticos por clase: isla bajo el suelo, isla indivisible sobre el techo, municipio enorme, enclave encerrado, municipio con trozos, población que falta y código cambiado.
- Una perturbación de ±2 % de la población en las 52 y las 19, con semilla del código oficial.
- Aceptación: en el 100 % de los casos hay mapa válido o certificado. Nunca un fallo sin explicar ni un cuelgue. Se mide el tiempo por provincia.

## 8. Comparación con el estado del arte
- Por provincia, un ensemble ReCom (GerryChain, 10⁴ pasos por cadena; ver lecciones de T-465) como referencia.
- Tabla: desviación de población, compacidad (frontera cortada y Polsby-Popper) y municipios partidos. Se da el percentil del mapa de Deslinde dentro del ensemble.

## Orden propuesto
1. El núcleo (aprobado).
2. Validación de entradas y componentes.
3. Escalera.
4. Calidad sembrada.
5. Batería de resiliencia y tabla ReCom.

Cada paso, en su PR, con la tabla «parche → parte de la versión → test».

Objeción (D-216): la escalera es una relajación aprobada por adelantado. Si el propietario prefiere decidir cada certificado, basta con no aprobar los peldaños 3 y 4.
