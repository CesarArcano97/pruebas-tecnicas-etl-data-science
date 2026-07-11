"""
Análisis de negocio + salud del pipeline sobre los outputs del ETL.

Consulta MySQL directo (las 4 tablas ya cargadas), calcula las métricas una
sola vez, las guarda en `data/reportes/metricas.json` (fuente única de verdad
reutilizada por el dashboard HTML) y genera las gráficas estáticas en PNG.

Paleta y especificaciones de marca siguiendo la skill de dataviz del proyecto
(un solo hue para series únicas, paleta de estado reservada para estados
operativos, nunca colorear por rango).
"""
import json
from datetime import datetime
from pathlib import Path

import matplotlib
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from sqlalchemy import create_engine  # noqa: E402

from etl_visitas.config import cargar_config, Config  # noqa: E402

# --- paleta (references/palette.md de la skill dataviz) -----------------------
AZUL = "#2a78d6"          # hue único para series simples (sequential)
GRIS_MUTED = "#898781"    # ejes/etiquetas
GRIS_GRID = "#e1e0d9"     # gridlines (hairline)
TINTA_PRIMARIA = "#0b0b0b"
TINTA_SECUNDARIA = "#52514e"
SUPERFICIE = "#fcfcfb"

ESTADO_COLOR = {
    "COMPLETADO": "#0ca30c",         # good
    "ALERTA_TASA_ERROR": "#fab219",  # warning
    "RECHAZADO_LAYOUT": "#ec835a",   # serious
    "ERROR_INFRA": "#d03b3b",        # critical
}
CATEGORICO_1 = "#0ca30c"  # válidas -> good
CATEGORICO_2 = "#d03b3b"  # con error -> critical

plt.rcParams.update({
    "figure.facecolor": SUPERFICIE,
    "axes.facecolor": SUPERFICIE,
    "axes.edgecolor": GRIS_GRID,
    "axes.labelcolor": TINTA_SECUNDARIA,
    "axes.grid": True,
    "grid.color": GRIS_GRID,
    "grid.linewidth": 0.8,
    "text.color": TINTA_PRIMARIA,
    "xtick.color": GRIS_MUTED,
    "ytick.color": GRIS_MUTED,
    "font.family": "sans-serif",
    "font.size": 11,
    "axes.spines.top": False,
    "axes.spines.right": False,
})

DIR_REPORTES = Path(__file__).resolve().parents[2] / "data" / "reportes"


def _limpiar_ejes(ax):
    ax.grid(axis="x", visible=False)
    ax.spines["left"].set_color(GRIS_GRID)
    ax.spines["bottom"].set_color(GRIS_GRID)


def _engine(config: Config):
    url = f"mysql+pymysql://{config.db_user}:{config.db_password}@{config.db_host}:{config.db_port}/{config.db_name}"
    return create_engine(url)


def calcular_metricas(conn, config: Config) -> dict:
    total_filas = int(pd.read_sql("SELECT COUNT(*) AS n FROM estadistica", conn)["n"][0])
    opens_reach = int(pd.read_sql("SELECT COUNT(*) AS n FROM estadistica WHERE opens > 0", conn)["n"][0])
    clicks_reach = int(pd.read_sql("SELECT COUNT(*) AS n FROM estadistica WHERE clicks > 0", conn)["n"][0])
    badmail = int(pd.read_sql("SELECT COUNT(*) AS n FROM estadistica WHERE badmail = 'HARD'", conn)["n"][0])
    baja = int(pd.read_sql("SELECT COUNT(*) AS n FROM estadistica WHERE baja = 'SI'", conn)["n"][0])
    visitantes_unicos = int(pd.read_sql("SELECT COUNT(*) AS n FROM visitante", conn)["n"][0])

    control = pd.read_sql(
        "SELECT nombre_archivo, estado, filas_validas, filas_error, tasa_error FROM control_carga", conn
    )
    for col in ["filas_validas", "filas_error", "tasa_error"]:
        control[col] = pd.to_numeric(control[col])

    tasa_error_global = (
        control["filas_error"].sum() / (control["filas_validas"].sum() + control["filas_error"].sum()) * 100
        if len(control) else 0.0
    )

    visitas = pd.read_sql("SELECT visitas_totales FROM visitante", conn)
    dist_visitas = (
        visitas["visitas_totales"].value_counts().sort_index().reset_index()
        if len(visitas) else pd.DataFrame(columns=["visitas_totales", "count"])
    )
    dist_visitas.columns = ["visitas_totales", "conteo"]

    navegadores = pd.read_sql(
        """SELECT navegadores, COUNT(*) AS conteo FROM estadistica
           WHERE navegadores IS NOT NULL AND navegadores <> '-'
           GROUP BY navegadores ORDER BY conteo DESC LIMIT 8""",
        conn,
    )

    estado_pipeline = control["estado"].value_counts().to_dict()

    metricas = {
        "generado_en": datetime.now().isoformat(timespec="seconds"),
        "kpis": {
            "filas_totales": int(total_filas),
            "visitantes_unicos": int(visitantes_unicos),
            "tasa_error_global_pct": round(float(tasa_error_global), 2),
            "tasa_badmail_pct": round(badmail / total_filas * 100, 2) if total_filas else 0.0,
            "tasa_baja_pct": round(baja / total_filas * 100, 2) if total_filas else 0.0,
            "ctr_pct": round(clicks_reach / opens_reach * 100, 2) if opens_reach else 0.0,
            "umbral_tasa_error_pct": round(config.umbral_tasa_error * 100, 2),
        },
        "funnel": {"enviados": int(total_filas), "opens": int(opens_reach), "clicks": int(clicks_reach)},
        "distribucion_visitas": dist_visitas.to_dict(orient="records"),
        "top_navegadores": navegadores.to_dict(orient="records"),
        "archivos": control[["nombre_archivo", "filas_validas", "filas_error", "tasa_error"]]
        .to_dict(orient="records"),
        "estado_pipeline": {k: int(v) for k, v in estado_pipeline.items()},
    }
    return metricas


def _grafica_funnel(m: dict, destino: Path):
    etapas = ["Enviados", "Abrieron (Opens>0)", "Dieron clic (Clicks>0)"]
    valores = [m["funnel"]["enviados"], m["funnel"]["opens"], m["funnel"]["clicks"]]

    fig, ax = plt.subplots(figsize=(7, 3.2))
    barras = ax.barh(etapas, valores, color=AZUL, height=0.55)
    ax.invert_yaxis()
    _limpiar_ejes(ax)
    ax.set_xlabel("Filas en estadística")
    ax.set_title("Funnel de campaña: enviados → abrieron → dieron clic", loc="left", fontsize=12, color=TINTA_PRIMARIA)
    base = valores[0] or 1
    for barra, valor in zip(barras, valores):
        pct = f"{valor / base * 100:.0f}%"
        ax.text(barra.get_width() + base * 0.01, barra.get_y() + barra.get_height() / 2,
                f"{valor:,}  ({pct})", va="center", color=TINTA_SECUNDARIA, fontsize=10)
    fig.tight_layout()
    fig.savefig(destino, dpi=150)
    plt.close(fig)


def _grafica_distribucion_visitas(m: dict, destino: Path):
    datos = m["distribucion_visitas"]
    fig, ax = plt.subplots(figsize=(7, 3.2))
    if datos:
        x = [str(d["visitas_totales"]) for d in datos]
        y = [d["conteo"] for d in datos]
        barras = ax.bar(x, y, color=AZUL, width=0.6)
        for barra, valor in zip(barras, y):
            ax.text(barra.get_x() + barra.get_width() / 2, barra.get_height(), str(valor),
                    ha="center", va="bottom", color=TINTA_SECUNDARIA, fontsize=10)
    _limpiar_ejes(ax)
    ax.grid(axis="y", color=GRIS_GRID)
    ax.set_xlabel("visitas_totales (opens acumulados)")
    ax.set_ylabel("Nº de visitantes")
    ax.set_title("Distribución de visitas por visitante", loc="left", fontsize=12, color=TINTA_PRIMARIA)
    fig.tight_layout()
    fig.savefig(destino, dpi=150)
    plt.close(fig)


def _grafica_top_navegadores(m: dict, destino: Path):
    datos = list(reversed(m["top_navegadores"]))
    fig, ax = plt.subplots(figsize=(7, 3.6))
    if datos:
        etiquetas = [d["navegadores"] for d in datos]
        valores = [d["conteo"] for d in datos]
        barras = ax.barh(etiquetas, valores, color=AZUL, height=0.55)
        for barra, valor in zip(barras, valores):
            ax.text(barra.get_width() + max(valores) * 0.01, barra.get_y() + barra.get_height() / 2,
                    str(valor), va="center", color=TINTA_SECUNDARIA, fontsize=10)
    _limpiar_ejes(ax)
    ax.set_title("Top navegadores (excluye filas sin apertura)", loc="left", fontsize=12, color=TINTA_PRIMARIA)
    fig.tight_layout()
    fig.savefig(destino, dpi=150)
    plt.close(fig)


def _grafica_archivos(m: dict, destino: Path):
    datos = m["archivos"]
    fig, ax = plt.subplots(figsize=(7, 3.2))
    if datos:
        nombres = [d["nombre_archivo"] for d in datos]
        validas = [d["filas_validas"] for d in datos]
        errores = [d["filas_error"] for d in datos]
        ax.barh(nombres, validas, color=CATEGORICO_1, height=0.5, label="Válidas")
        ax.barh(nombres, errores, left=validas, color=CATEGORICO_2, height=0.5, label="Con error")
        ax.legend(frameon=False, loc="lower right")
    _limpiar_ejes(ax)
    ax.set_xlabel("Filas")
    ax.set_title("Filas válidas vs. con error por archivo", loc="left", fontsize=12, color=TINTA_PRIMARIA)
    fig.tight_layout()
    fig.savefig(destino, dpi=150)
    plt.close(fig)


def _grafica_estado_pipeline(m: dict, destino: Path):
    orden = ["COMPLETADO", "ALERTA_TASA_ERROR", "RECHAZADO_LAYOUT", "ERROR_INFRA"]
    valores = [m["estado_pipeline"].get(e, 0) for e in orden]
    colores = [ESTADO_COLOR[e] for e in orden]

    fig, ax = plt.subplots(figsize=(7, 3.2))
    barras = ax.bar(orden, valores, color=colores, width=0.55)
    for barra, valor in zip(barras, valores):
        ax.text(barra.get_x() + barra.get_width() / 2, barra.get_height(), str(valor),
                ha="center", va="bottom", color=TINTA_SECUNDARIA, fontsize=10)
    _limpiar_ejes(ax)
    ax.grid(axis="y", color=GRIS_GRID)
    plt.setp(ax.get_xticklabels(), rotation=15, ha="right")
    ax.set_ylabel("Nº de archivos")
    ax.set_title("Estado de los archivos procesados (control_carga)", loc="left", fontsize=12, color=TINTA_PRIMARIA)
    fig.tight_layout()
    fig.savefig(destino, dpi=150)
    plt.close(fig)


PLANTILLA_DASHBOARD = Path(__file__).resolve().parents[2] / "plantillas" / "dashboard_template.html"
MARCADOR_INICIO = "/*__METRICAS_JSON__*/"
MARCADOR_FIN = "/*__FIN_METRICAS_JSON__*/"


def generar_dashboard_html(metricas: dict, destino: Path) -> None:
    plantilla = PLANTILLA_DASHBOARD.read_text(encoding="utf-8")
    inicio = plantilla.index(MARCADOR_INICIO) + len(MARCADOR_INICIO)
    fin = plantilla.index(MARCADOR_FIN)
    nuevo_html = (
        plantilla[:inicio]
        + json.dumps(metricas, ensure_ascii=False, indent=2)
        + plantilla[fin:]
    )
    destino.write_text(nuevo_html, encoding="utf-8")


def generar_todo() -> dict:
    DIR_REPORTES.mkdir(parents=True, exist_ok=True)
    config = cargar_config()
    engine = _engine(config)
    with engine.connect() as conn:
        metricas = calcular_metricas(conn, config)

    with open(DIR_REPORTES / "metricas.json", "w", encoding="utf-8") as f:
        json.dump(metricas, f, ensure_ascii=False, indent=2)

    _grafica_funnel(metricas, DIR_REPORTES / "01_funnel.png")
    _grafica_distribucion_visitas(metricas, DIR_REPORTES / "02_distribucion_visitas.png")
    _grafica_top_navegadores(metricas, DIR_REPORTES / "03_top_navegadores.png")
    _grafica_archivos(metricas, DIR_REPORTES / "04_archivos.png")
    _grafica_estado_pipeline(metricas, DIR_REPORTES / "05_estado_pipeline.png")
    generar_dashboard_html(metricas, DIR_REPORTES / "dashboard.html")

    return metricas


if __name__ == "__main__":
    m = generar_todo()
    print(json.dumps(m["kpis"], indent=2, ensure_ascii=False))
    print(f"\nGráficas y metricas.json escritos en {DIR_REPORTES}")
