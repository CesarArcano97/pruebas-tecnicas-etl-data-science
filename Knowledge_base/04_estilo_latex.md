# Guía de estilo Beamer — replicar el look de "Seminario de Tesis"

> Este documento se pasa a Claude en VSCode junto con `03_diapositivas_outline.md`
> al momento de generar `slides_etl.tex` y `slides_ds.tex`. Contiene el estilo
> visual exacto extraído de tu presentación de seminario (`Seminario.tex`), para
> que las diapositivas de la entrevista se vean consistentes con ese trabajo.
>
> **Instrucción para Claude:** usa exactamente esta paleta, tema y macros. No
> inventes colores nuevos ni cambies el esquema. Si necesitas un elemento que
> no está aquí definido (por ejemplo, una tabla de 3 columnas para métricas),
> constrúyelo combinando los macros existentes (`\thead`, `\highlightbox`,
> `\goldrule`) en vez de crear un estilo nuevo.

---

## Configuración base del documento

```latex
\documentclass[aspectratio=169, 12pt]{beamer}

\usepackage[utf8]{inputenc}
\usepackage[T1]{fontenc}
\usepackage[provide=*,spanish]{babel}
\usepackage{microtype}
\usepackage{booktabs}
\usepackage{tabularx}
\usepackage{colortbl}
\usepackage{xcolor}
\usepackage{graphicx}
\usepackage{tikz}
\usetikzlibrary{positioning, shapes.geometric, arrows.meta, decorations.pathreplacing, fit, backgrounds}
\usepackage{pgfplots}
\pgfplotsset{compat=1.18}
\usepackage{amsmath}
\usepackage{array}
\usepackage{multirow}
```

Símbolos sin depender de `fontawesome5` (útiles para checklists de estado,
p.ej. tests en verde, validaciones pasadas):

```latex
\newcommand{\faCheckCircle}{{\color{green!60!black}\checkmark}}
\newcommand{\faTimesCircle}{{\color{red!70!black}$\times$}}
\newcommand{\faExclamationTriangle}{{\color{orange!80!black}!}}
```

---

## Paleta de colores (usar exactamente estos hex)

```latex
\definecolor{bgcream}{HTML}{F5F4F1}      % fondo crema — color base de todo slide
\definecolor{darkslate}{HTML}{253338}    % negro-verdoso — texto principal, headers, footer
\definecolor{midgray}{HTML}{7C898B}      % gris medio — barra inferior, notas secundarias
\definecolor{lightgray}{HTML}{CDD0CF}    % gris claro — uso ocasional de fondo/bordes
\definecolor{sandgold}{HTML}{C8A87A}     % dorado/arena — encabezados de tabla, acentos, separadores
\definecolor{sandfill}{HTML}{EDD9BE}     % relleno suave de tabla
\definecolor{accentbox}{HTML}{DDD0B8}    % fondo de cajas destacadas (highlightbox)
\definecolor{okgreen}{HTML}{4F8A4A}      % verde — estado OK / correcto
\definecolor{warnorange}{HTML}{C77E2A}   % naranja — advertencia
\definecolor{failred}{HTML}{B23A3A}      % rojo — fallo / error
\definecolor{cautionyellow}{HTML}{D4A800} % amarillo — precaución
```

**Mapeo semántico para esta entrevista** (para que Claude sepa cuándo usar cada
color de estado):
- `okgreen` → tests en verde, validaciones exitosas, decisiones confirmadas con Vinkos
- `warnorange` / `cautionyellow` → ambigüedades resueltas por supuesto propio, la fuga de v1
- `failred` → NO usar salvo que se quiera resaltar un error real encontrado (ej. el único error genuino en `report_9.txt`)

---

## Tema Beamer (custom, no usar temas predefinidos como Madrid/Boadilla)

```latex
\usetheme{default}
\usecolortheme{default}
\setbeamertemplate{navigation symbols}{}
\setbeamertemplate{frametitle}{}

\setbeamercolor{background canvas}{bg=bgcream}
\setbeamercolor{normal text}{fg=darkslate}
\usebeamercolor[fg]{normal text}

\usefonttheme{professionalfonts}
\renewcommand{\familydefault}{\sfdefault}
```

El `frametitle` estándar se anula porque el título de cada slide se maneja con
el macro `\slideheader` (barra superior oscura), no con `\frametitle{}`.

---

## Macros a reutilizar tal cual

### Barra superior con título de slide
```latex
\newcommand{\slideheader}[1]{%
  \begin{tikzpicture}[remember picture, overlay]
    \fill[darkslate] (current page.north west)
      rectangle ([yshift=-1.1cm]current page.north east);
    \node[anchor=west, text=bgcream, font=\large\bfseries]
      at ([xshift=0.6cm, yshift=-0.55cm]current page.north west) {#1};
  \end{tikzpicture}%
  \vspace{0.3cm}
}
```
Uso: `\slideheader{Contexto y motivación}` al inicio de cada frame de contenido.

### Barra inferior (footer con numeración)
```latex
\setbeamertemplate{footline}{%
  \begin{tikzpicture}[remember picture, overlay]
    \fill[midgray] (current page.south west)
      rectangle ([yshift=0.45cm]current page.south east);
    \node[anchor=west, text=bgcream, font=\tiny]
      at ([xshift=0.5cm, yshift=0.22cm]current page.south west)
      {ENTREVISTA VINKOS · César Aguirre · Julio 2026};
    \node[anchor=east, text=bgcream, font=\tiny]
      at ([xshift=-0.5cm, yshift=0.22cm]current page.south east)
      {\insertframenumber};
  \end{tikzpicture}
}
```
**Cambiar el texto del footer** en cada archivo: `"ETL · Vinkos · César Aguirre"`
en `slides_etl.tex`, `"Ciencia de Datos · Vinkos · César Aguirre"` en `slides_ds.tex`.

### Separador dorado
```latex
\newcommand{\goldrule}{{\color{sandgold}\rule{\linewidth}{1.2pt}}}
```

### Caja destacada (para el mensaje clave de cada slide)
```latex
\newcommand{\highlightbox}[1]{%
  \begin{tikzpicture}
    \node[fill=accentbox, draw=sandgold, line width=0.9pt,
          rounded corners=3pt, inner sep=5pt,
          text width=0.92\linewidth] {#1};
  \end{tikzpicture}
}
```
Uso recomendado: la frase-tesis de cada slide del outline (ej. "Consultado, no
asumido" en el slide de la ambigüedad de "visita", o "misma estructura, vista
tres veces" en DS).

### Encabezado de tabla
```latex
\newcommand{\thead}[1]{\cellcolor{sandgold}\color{darkslate}\textbf{#1}}
```

### Separador de sección a página completa
```latex
\newcommand{\sectiondivider}[3]{%
  \begin{tikzpicture}[remember picture, overlay]
    \fill[darkslate] (current page.south west)
      rectangle (current page.north east);
    \node[anchor=center, text=sandgold, font=\Large\bfseries]
      at ([yshift=1.4cm]current page.center) {\S\,#1};
    \node[anchor=center, text=bgcream]
      at ([yshift=0.2cm]current page.center)
      {\fontsize{34}{40}\selectfont\bfseries #2};
    \node[anchor=center, text=sandgold, font=\normalsize\itshape]
      at ([yshift=-1.0cm]current page.center) {#3};
    \draw[sandgold, line width=1.2pt]
      ([xshift=-2cm, yshift=-0.4cm]current page.center)
      -- ([xshift=2cm, yshift=-0.4cm]current page.center);
  \end{tikzpicture}%
}
```
Uso: `\begin{frame}[plain] \sectiondivider{1}{ETL de visitas}{Del SFTP a MySQL} \end{frame}`
— útil como separador entre el bloque ETL y el bloque DS si decides ponerlos
en el mismo archivo, o como slide de apertura de cada uno por separado.

### Badges circulares de estado (del scorecard original — reutilizables para
métricas de tests/validación)
```latex
badgeOK/.style={circle, fill=okgreen, text=white, inner sep=0pt, font=\scriptsize\bfseries, minimum size=5.5mm},
badgeWarn/.style={circle, fill=warnorange, text=white, inner sep=0pt, font=\scriptsize\bfseries, minimum size=5.5mm},
badgeFail/.style={circle, fill=failred, text=white, inner sep=0pt, font=\scriptsize\bfseries, minimum size=5.5mm},
badgeCaution/.style={circle, fill=cautionyellow, text=darkslate, inner sep=0pt, font=\scriptsize\bfseries, minimum size=5.5mm}
```
Estos vivían dentro de un `tikzpicture` de scorecard (cards en grid). Son
perfectos para el slide de "Resultado" del ETL (22/22 tests, badge OK) y para
el slide de "Resultado" de DS (badge por cada métrica clave).

---

## Portada

La portada original es una imagen completa (`Portada.pdf`) insertada a
`\paperwidth`/`\paperheight`. Para la entrevista **no hace falta rehacer una
portada con imagen ilustrativa tipo galaxia** — es más apropiado un frame
`[plain]` simple con el mismo estilo de franjas de color lateral y la barra
`darkslate`, pero con texto (título, tu nombre, "Vinkos", fecha) en vez de
imagen. Si quieres, puedo ayudarte a diseñar esa versión "texto-only" de
portada después, reusando la paleta.

---

## Qué SÍ trasladar a las diapositivas de la entrevista

- Toda la paleta de colores, sin modificar
- `\slideheader`, `\goldrule`, `\highlightbox`, `\thead`, `\sectiondivider`
- El footer con numeración (adaptando el texto)
- Estilo de tablas con `\toprule`/`\midrule`/`\bottomrule` (booktabs) +
  encabezado `\thead`
- Los badges circulares de estado para resultados/métricas

## Qué NO trasladar (específico del seminario de tesis, no aplica aquí)

- La imagen de portada de galaxia y la imagen de cierre (Andrómeda) — son
  temáticas de astronomía, no de la prueba técnica
- El cronograma tipo Gantt de semanas (slide 14) — no aplica al formato de
  entrevista de 90 min
- Referencias a CIMAT/UNAM/asesores — reemplazar por datos de la entrevista
  (tu nombre, "Vinkos", fecha)

---

## Instrucción final para Claude al generar los .tex

> "Genera `slides_etl.tex` y `slides_ds.tex` como documentos Beamer
> independientes y completos, usando exactamente el preámbulo, paleta y
> macros de este documento. El contenido de cada slide viene de
> `03_diapositivas_outline.md`. Usa `\slideheader` para cada frame de
> contenido (no `\frametitle`), `\highlightbox` para la frase-tesis de cada
> slide, y `\sectiondivider` como frame de apertura de cada archivo. Mantén
> el conteo de slides definido en el outline — no agregues slides extra."
