# Outline de diapositivas (Beamer) — contenido, no código LaTeX completo

> Dos archivos `.tex` separados: `slides_etl.tex` y `slides_ds.tex`. No van
> mezclados en una sola presentación — se proyecta uno, se hace el código en
> vivo, y luego se abre el segundo. Esto refuerza el corte narrativo entre
> las dos pruebas.
>
> Filosofía de diseño: cada slide es un ancla visual para 20-40 segundos de
> habla, no un documento para leer. Nada de párrafos — máximo 4-5 bullets
> cortos o una figura/tabla por slide. El texto denso ya vive en el reporte
> PDF y en `00_narrativa_maestra.md`; estas diapositivas son el mapa, no el
> territorio.

---

## `slides_etl.tex` — 4 slides de contenido + título

### Slide 0 — Título
- Título: "ETL de visitas — Prueba técnica Vinkos"
- Subtítulo: nombre, fecha
- Sin bullets adicionales

### Slide 1 — Objetivo y alcance
- Una frase de objetivo: proceso diario, SFTP → validación en dos niveles →
  MySQL (3 tablas de negocio + control)
- Mini-diagrama de bloques (3-4 cajas): SFTP → landing → validación → MySQL
- Nota al pie pequeña: "22 pruebas unitarias · corrida real contra MySQL"

### Slide 2 — La ambigüedad central
- Título del slide: "¿Qué es una 'visita' en datos de email marketing?"
- Bullet 1: el enunciado no lo define — se consultó con Vinkos
- Bullet 2 (resaltado, es la regla de negocio central): visita = Open
- Bullet 3: período anclado a fecha de ejecución, no a fecha del evento
- Nota pequeña: "Consultado, no asumido" — esta frase es el mensaje clave del
  slide, que quede visualmente destacada

### Slide 3 — Arquitectura: cuatro principios
- Tabla de 2 columnas, 4 filas (principio → una frase de qué garantiza):
  1. Idempotencia → correr dos veces = mismo resultado
  2. landing → staging → target → ningún fallo deja estado imposible
  3. Atomicidad → todo o nada por archivo
  4. Mover antes de borrar → nunca se pierde el origen
- Puede acompañarse del diagrama de flujo del reporte (figura 1) simplificado

### Slide 4 — Resultado
- Tabla pequeña (igual que Cuadro 12 del reporte, resumida): 3 archivos,
  2,001 filas leídas, 2,000 válidas, 1 error genuino
- Bullet: 378 visitantes únicos, 22/22 tests en verde
- Cierre del slide: "de aquí pasamos al código"

---

## `slides_ds.tex` — 5 slides de contenido + título

### Slide 0 — Título
- Título: "Ciencia de Datos — EDA, clustering y clasificación"
- Subtítulo: nombre, fecha

### Slide 1 — Dataset
- Bullet: 2 archivos, mismo id, duplicados exactos → producto cartesiano si
  se une sin depurar
- Bullet: dataset final: 8,143 observaciones únicas, sin nulos
- Bullet: variables v1...v6, c1 binaria (objetivo), desbalance 79/21

### Slide 2 — Tres hallazgos que condicionan todo
- Bullet 1: v1 casi determinista de c1 (mediana 0 → 454) — posible fuga
- Bullet 2: c1 tiene ciclo diurno + persistencia extrema (41 segmentos en
  toda la serie) → obliga a validación temporal
- Bullet 3: dos bloques de variables — {v1,v2,v4} asociado a c1, {v5,v6}
  redundante entre sí
- Puede incluir la figura de PCA 2D coloreada por c1 (figura 5 del reporte)
  como imagen de fondo o al lado

### Slide 3 — Misma estructura, vista tres veces
- Diagrama simple de tres cajas conectadas por flechas curvas hacia un mismo
  punto central ("misma estructura"):
  - EDA → encuentra la estructura sin modelar
  - Clustering (sin ver c1) → 98.8% de acuerdo
  - Clasificación (validación temporal) → PR-AUC 0.82 sin v1
- Este es el slide "tesis" de toda la prueba de DS — dale espacio visual

### Slide 4 — Resultado final
- Tabla pequeña: modelo elegido (regresión logística balanceada), régimen A
  (PR-AUC 0.980) vs régimen B (PR-AUC 0.820)
- Bullet: por qué regresión logística y no XGBoost/MLP (una línea: mismo
  desempeño honesto, más interpretable y estable)
- Cierre del slide: "de aquí pasamos al código"

### Slide 5 (opcional, solo si sobra tiempo) — Limitaciones
- 3 bullets cortos: estatus de v1 sin resolver, ventana temporal corta (5.7
  días), costo de error no definido
- Útil como respaldo si preguntan "¿qué le faltó a este análisis?" — puedes
  saltarlo en la exposición y usarlo solo si surge la pregunta

---

## Convenciones visuales sugeridas (dado que ya conoces Beamer)

- Un tema sobrio (Madrid, Boadilla o similar), sin animaciones de transición
  entre bullets — que aparezcan todos juntos, ya que vas a hablar sobre ellos
  en vivo, no a revelarlos progresivamente.
- Usa el mismo tema/colores en ambos archivos `.tex` para que se sientan una
  sola sesión aunque estén separados.
- Numeración de slide visible (útil si te preguntan "regresa al slide 2").
- Nada de código fuente pegado en las diapositivas — el código se muestra
  solo en VSCode/terminal, en vivo.

## Checklist antes de la entrevista

- [ ] Compilar ambos `.tex` y verificar que las cifras coincidan con las de
      `01_etl_instrucciones_claude.md` y `02_ds_instrucciones_claude.md`
      (por si el código cambió desde que se escribió el PDF)
- [ ] Tener ambos PDFs de diapositivas abiertos y listos para proyectar, más
      VSCode con el repo abierto, en el orden correcto de ventanas/pestañas
- [ ] Probar la transición real: cerrar slide ETL → abrir VSCode → volver a
      abrir slide DS, para no perder tiempo buscando archivos en vivo
