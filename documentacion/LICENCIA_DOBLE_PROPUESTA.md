<!--
PROYECTO: Diputado de Distrito
VERSIÓN: 1.0.0
NOMBRE DE VERSIÓN: Licencia doble: borrador de propuesta
FECHA: 2026-12-11
ESTADO: BORRADOR. No cambia ninguna licencia; `LICENSE` sigue en PolyForm Strict hasta el visto bueno del propietario
CAMBIOS: 1.0.0 — fichero nuevo (D-301).
MOTIVO: D-301 (10-12): licencia doble, abierta para investigación y restringida para uso comercial. PolyForm Strict impide JOSS.
ANTERIOR: documentacion/LICENCIA_OPCIONES.md (D-214)
-->
# Licencia doble: borrador de propuesta

No es asesoramiento jurídico. Lo que dice JOSS y Zenodo no se ha podido comprobar desde la sesión (proxy): está marcado
«a verificar».

## 1. Un problema de fondo que hay que decidir primero

**Apache-2.0 permite el uso comercial.** Si la parte abierta es Apache-2.0, cualquiera, empresas incluidas, puede usar,
modificar y vender esa parte sin pagar. Por tanto «abierta para investigación, restringida para uso comercial» solo es
posible si la restricción recae en **otra parte del código**, o si se usa otra licencia abierta. Hay tres formas:

| Opción | Parte abierta | Parte restringida | Pros | Contras |
|---|---|---|---|---|
| **A. Reparto por módulos** (recomendada por el Planificador) | Apache-2.0 para un núcleo de reproducción (reglas, validador, esquemas, kit de reproducción T-472, tests) | PolyForm Strict (hoy) o PolyForm Noncommercial para el resto (motor de optimización, orquestación, visor) | Cumple JOSS con el núcleo; el valor comercial queda en la parte cerrada; Apache-2.0 incluye licencia de patentes | Hay que trazar la frontera: cada fichero con su SPDX; si el núcleo no basta para reproducir, JOSS puede objetar (a verificar) |
| **B. Todo bajo AGPL-3.0 + licencia comercial aparte** | Todo el código, AGPL-3.0 (OSI) | Quien no quiera cumplir AGPL compra licencia comercial | Es la doble licencia clásica; una sola frontera simple; permite modificar y redistribuir con copyleft | AGPL asusta a empresas (es la intención); exige ser único titular de todo el código (contribuciones externas con cesión o CLA) |
| **C. Todo bajo PolyForm Noncommercial + comercial aparte** | Nada abierto en sentido OSI | Todo | Muy simple, sin uso comercial | **No es OSI: no sirve para JOSS** (a verificar). Descartada si JOSS sigue siendo objetivo |

**Recomendación:** A si se quiere mantener cerrado el motor; B si se prefiere una sola regla simple y se acepta que
cualquiera pueda redistribuir bajo AGPL. Esta propuesta desarrolla A por ser la que recomendó el Planificador; B cambia
solo los apartados 2 y 3.

## 2. Parte abierta (investigación): Apache-2.0

- Texto: Apache License 2.0 oficial, sin añadidos, en `LICENSE-APACHE` (y `NOTICE` con el aviso de copyright).
- Alcance (a fijar por el propietario): `motor/paquetes/deslinde/src/deslinde/reglas/`, esquemas y validador, kit de
  reproducción, tests y ejemplos mínimos. Cada fichero lleva `SPDX-License-Identifier: Apache-2.0`.
- Lo ya publicado bajo Apache-2.0 antes del 14-11-2026 sigue siéndolo y no puede retirarse.
- Datos abiertos: siguen en CC BY 4.0, sin cambio.

## 3. Parte restringida y términos comerciales

- Resto del código: se mantiene PolyForm Strict 1.0.0 (`LICENSE-PolyForm`), o se pasa a PolyForm Noncommercial 1.0.0 si se
  quiere permitir modificar y compartir sin fines comerciales (decisión del propietario).
- Uso comercial: solo con licencia escrita del titular. Términos mínimos a redactar (por el propietario o su asesor, no
  por esta sesión): ámbito (interno / servicio / redistribución), plazo, precio o gratuidad para administraciones y
  universidades, sin garantía, atribución, y que los mapas resultantes siguen siendo «de investigación, sin valor oficial».
- Contacto para licencias comerciales: dirección a fijar (no se escribe aquí).
- Un único titular (Jesus Murciego) debe poder otorgar ambas licencias: confirmar que no hay contribuciones externas
  sin cesión.

## 4. Efecto en JOSS (a verificar en joss.theoj.org)

- JOSS pide, hasta donde se recuerda, una licencia **aprobada por la OSI** en el repositorio; PolyForm no lo es. Con A, el
  repositorio contiene código OSI, pero JOSS puede exigir que **el software enviado** sea todo OSI: riesgo de rechazo si el
  motor queda cerrado. Con B no hay riesgo de licencia.
- Los demás obstáculos (historial desde 2026-11-07, impacto, uso de IA) siguen en
  `documentacion/ARTICULO_JOSS/REQUISITOS_Y_PENDIENTES.md` y D-94 («sin JOSS») debe revisarse junto con esta decisión.
- `paper.md` y el envío no cambian hasta la decisión.

## 5. Efecto en Zenodo

- La serie de mapas (10.5281/zenodo.24093967) y sus versiones son «solo mapas, CC BY 4.0»: no cambian.
- Un depósito nuevo de software tendría el campo de licencia de Zenodo en Apache-2.0 (A) o AGPL-3.0 (B); versiones antiguas
  conservan la que tuvieran (comprobar en la web de Zenodo qué licencia muestran, no verificado).
- Zenodo no impide que otras partes del repositorio tengan otra licencia, pero el depósito debe describirlo.

## 6. Cambios previstos al aplicar (tras el visto bueno)

| Fichero | Cambio |
|---|---|
| `LICENSE` | Pasa a ser un índice corto que remite a `LICENSE-APACHE` y `LICENSE-PolyForm` (A), o el texto de AGPL-3.0 (B). Hoy es PolyForm Strict byte a byte con el oficial. |
| `documentacion/AVISOS_LICENCIA.md` | Nueva tabla de qué ruta lleva qué licencia; términos comerciales. |
| `CITATION.cff` | `license: PolyForm-Strict-1.0.0` pasa a una lista (`Apache-2.0` y `PolyForm-Strict-1.0.0`) o a `AGPL-3.0-only`; `license-url` al índice; el `message` aclara que los mapas son CC BY 4.0. |
| `README.md` (apartado «Licencia», línea 89) | Reescribir: parte abierta, parte restringida, contacto comercial, y la frase de que lo anterior al 14-11 sigue en Apache-2.0. |
| Cabeceras de ficheros | SPDX por fichero (herramienta de comprobación en CI para que no queden ficheros sin licencia). |
| `.github/CONTRIBUTING.md` | Las contribuciones al núcleo abierto son Apache-2.0; al resto requieren cesión (CLA). |
| `motor/paquetes/deslinde/README.md`, `pyproject.toml` | Sustituir «sin licencia de uso» por la licencia de la parte que corresponda. |
| Web (pie «Todos los derechos reservados») | Cambiar a la redacción nueva. |

## 7. Qué necesita decidir el propietario

1. A o B (recomendación: A si el motor debe seguir cerrado; B si JOSS es prioritario).
2. Frontera exacta de la parte abierta (lista de rutas).
3. Restringida: PolyForm Strict o Noncommercial.
4. Términos y contacto comerciales; si se firma con asesor.

Tras eso, una PR aparte cambia `LICENSE` y los ficheros de la tabla del apartado 6.
