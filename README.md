# Pruebas técnicas: ETL y ciencia de datos

Este repositorio reúne dos pruebas técnicas realizadas como parte de un proceso de
selección para una posición de científico de datos. Cada prueba incluye un reporte
formal en PDF y su código reproducible.

## Contenido

```
.
├── etl/                          Prueba de ETL
│   ├── Reporte_ETL.pdf           Reporte formal: diseño, decisiones y resultados
│   ├── PROPUESTA_SOLUCION.md     Propuesta completa en Markdown
│   ├── docs/                     GUIA_RAPIDA.md, referencia condensada del diseño
│   │                             (teoría, arquitectura, modelo de datos, validaciones,
│   │                             big data, checklist y plan de operación)
│   ├── datos_origen/             Los 3 archivos de muestra usados como entrada
│   └── etl_visitas/              Implementación funcional en Python y MySQL
│                                 Ver etl_visitas/README.md para instalar y correr
├── data_science/                 Prueba de ciencia de datos
│   ├── Reporte_DataScience.pdf   Reporte formal: EDA, clustering y clasificación
│   └── technical_test/           Notebooks y paquetes reproducibles
│                                 Ver technical_test/README.md para el detalle
└── DeclaracionUsoIA.md           Declaración de uso de inteligencia artificial
```

## Cómo revisar cada prueba

ETL. El reporte (`etl/Reporte_ETL.pdf`) es la lectura principal, su anexo indica cómo
reproducir todo. En resumen, desde `etl/etl_visitas/`: crear el entorno virtual e
instalar `requirements.txt`, crear el esquema con `sql/ddl.sql`, correr los tests con
`pytest -q` (22 pruebas unitarias, sin necesidad de MySQL) y ejecutar la demo end to
end con `PYTHONPATH=src python -m etl_visitas.main` (procesa `data/muestra/` contra
MySQL). La carpeta `data/reportes/` ya incluye las salidas de una corrida real
(métricas, figuras y `dashboard.html`).

Ciencia de datos. El reporte (`data_science/Reporte_DataScience.pdf`) narra las tres
fases del análisis. Los notebooks de `technical_test/` contienen el análisis ya
ejecutado, con sus salidas embebidas, por lo que no hace falta correr nada para
revisarlos:

- `eda_report.ipynb`: análisis exploratorio completo.
- `clustering_final.ipynb` y `classification_final.ipynb`: las entregas finales de
  clustering y clasificación.
- `clustering_report.ipynb`: la exploración completa de clustering con los cuatro
  algoritmos evaluados, de la cual `clustering_final.ipynb` es el destilado.

Cada fase de modelado tiene además su paquete reproducible en `src/`
(`python -m clustering.run` y `python -m classification.run`, con detalles del
entorno en `technical_test/README.md`).

## Uso de inteligencia artificial

El archivo `DeclaracionUsoIA.md` documenta de forma transparente qué tareas se
apoyaron con herramientas de inteligencia artificial durante el desarrollo, y cuáles
decisiones técnicas y metodológicas corresponden por completo al autor.
