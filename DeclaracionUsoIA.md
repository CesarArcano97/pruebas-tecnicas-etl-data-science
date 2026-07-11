# Declaración de uso de inteligencia artificial

### Autor: César Aguirre

Este documento describe de forma transparente el uso de herramientas de inteligencia artificial durante el desarrollo de los entregables correspondientes a las pruebas de ETL y ciencia de datos.

El propósito de esta declaración es distinguir entre las tareas realizadas con asistencia de IA y las decisiones técnicas, metodológicas y de negocio asumidas directamente por el autor.

## 1. Herramientas utilizadas

Durante el desarrollo del proyecto utilicé Claude Code, integrado en Visual Studio Code, como herramienta de asistencia para programación, documentación y revisión de redacción.

Claude Code fue la única herramienta de inteligencia artificial utilizada hasta el momento de redactar esta declaración.

La herramienta tuvo acceso al repositorio del proyecto para consultar su estructura, revisar archivos y proponer modificaciones. Las propuestas generadas fueron revisadas antes de incorporarse a los entregables.

## 2. Uso de IA en la prueba de ETL

En la prueba de ETL utilicé inteligencia artificial como apoyo para las siguientes tareas:

* Redactar, corregir y simplificar comentarios y docstrings dentro del código fuente.
* Proponer mejoras de organización y legibilidad en los módulos.
* Apoyar la estructuración del paquete ubicado en el directorio `src/`.
* Proponer una separación de responsabilidades entre configuración, extracción, validación, reglas de negocio, persistencia, análisis, generación de reportes y notificaciones.
* Asistir en la implementación y revisión de fragmentos de código relacionados con el flujo ETL.
* Apoyar la identificación de código redundante, imports no utilizados y posibles inconsistencias.
* Generar y ajustar diagramas en TikZ utilizados para representar la arquitectura, el flujo de datos y las etapas del proceso en `Reporte_ETL.pdf`.
* Apoyar la redacción, corrección y organización de los archivos Markdown de documentación.
* Corregir redacción y mejorar la estructura expositiva del reporte en PDF.

La herramienta también fue utilizada para discutir alternativas de implementación. Sin embargo, las propuestas no se incorporaron automáticamente. Cada cambio fue revisado en relación con los requisitos de la prueba y con el comportamiento esperado del proceso.

## 3. Uso de IA en la prueba de ciencia de datos

En la prueba de ciencia de datos utilicé inteligencia artificial como apoyo para:

* Redactar y corregir comentarios dentro del código fuente.
* Mejorar la claridad y consistencia de las funciones.
* Apoyar la transformación de parte del código desarrollado inicialmente en notebooks hacia una estructura reproducible basada en un paquete dentro de `src/`.
* Proponer formas de separar la carga de datos, configuración, entrenamiento, evaluación y generación de resultados.
* Apoyar la escritura, corrección y organización de celdas Markdown.
* Revisar la claridad de explicaciones relacionadas con el análisis exploratorio, el modelado y la evaluación.
* Apoyar la redacción, estructura y edición del reporte final en PDF.
* Proponer refactorizaciones y mejoras de legibilidad durante el desarrollo de los notebooks y de los módulos asociados.
* Ayudar a detectar posibles repeticiones, inconsistencias o fragmentos de código que podían simplificarse.

Las salidas de la herramienta fueron adaptadas al contexto del proyecto. No se incorporaron de manera automática ni se asumieron como correctas sin revisión.

## 4. Decisiones realizadas por el autor

Las decisiones centrales del proyecto fueron tomadas por el autor.

Entre ellas se encuentran:

* La interpretación de los requerimientos,
* la definición de las reglas de negocio;
* la elección de la arquitectura general de las soluciones y teoría estadística/matemática asociada;
* la selección de variables y transformaciones;
* la estrategia de análisis exploratorio;
* la selección de modelos;
* la definición de métricas de evaluación;
* la interpretación de resultados;
* la selección de umbrales y criterios de comparación;
* la organización final de los entregables;
* la decisión de aceptar, modificar o descartar las propuestas producidas por la IA.

En particular, la inteligencia artificial no sustituyó el criterio técnico utilizado para evaluar la pertinencia de las soluciones.

## 5. Validación del contenido generado con IA

El código y la documentación producidos o modificados con asistencia de IA fueron sometidos a revisión manual.

Dependiendo del componente, la validación incluyó:

* lectura y revisión línea por línea;
* comprobación de imports y dependencias;
* ejecución de pruebas unitarias disponibles;
* comparación de resultados antes y después de los cambios;
* verificación de los valores esperados del proceso ETL;
* revisión de archivos de salida;
* comprobación de que las funciones conservaran sus contratos;
* revisión de las métricas y resultados de los modelos;
* verificación de que las explicaciones escritas coincidieran con el comportamiento real del código;
* eliminación o modificación de propuestas que introducían complejidad innecesaria o no se ajustaban a los requisitos.

La IA puede producir código sintácticamente correcto pero conceptualmente inadecuado. Por esta razón, sus respuestas fueron tratadas como propuestas sujetas a validación y no como resultados definitivos.

## 6. Limitaciones y responsabilidad

El uso de inteligencia artificial pudo influir en la redacción, la estructura y la forma de algunos fragmentos de código y documentación.

No obstante, la responsabilidad sobre:

* la corrección del código;
* la validez metodológica;
* la interpretación de los resultados;
* el cumplimiento de los requisitos;
* la calidad de los entregables;

corresponde completamente al autor.

Cualquier error, omisión o decisión inadecuada presente en el proyecto debe atribuirse al autor y no a la herramienta utilizada.

## 7. Principio de transparencia

La inteligencia artificial fue utilizada como herramienta de apoyo para acelerar tareas de programación, revisión, documentación y comunicación técnica.

Su uso no reemplazó la comprensión del problema, la toma de decisiones ni la validación de los resultados. Todo contenido incorporado al proyecto fue revisado y aceptado bajo responsabilidad del autor.
