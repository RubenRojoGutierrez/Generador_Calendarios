# ==============================================================================
# ARCHIVO: visualizer.py
# ==============================================================================
# FUNCIONALIDAD:
#   Genera una representación visual anual (12 meses en cuadrícula 6x2) con
#   código de colores por turno (M, T, N, D, V) a partir del DataFrame matriz.
#   Permite mostrar el gráfico dentro de Streamlit y descargarlo como PNG.
#
# ÍNDICE:
#   1. Importaciones y constantes visuales (colores y meses)
#   2. Generación de la figura anual con Matplotlib
#   3. Conversión de la figura a bytes PNG descargables
# ==============================================================================

# ------------------------------------------------------------------------------
# 1. IMPORTACIONES Y CONSTANTES VISUALES
# ------------------------------------------------------------------------------
import io
from typing import List

import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import ListedColormap

COLORES_TURNO = {
    "M": "#FDE047",  # Amarillo - Mañana
    "T": "#FB923C",  # Naranja  - Tarde
    "N": "#60A5FA",  # Azul     - Noche
    "D": "#E5E7EB",  # Gris     - Descanso
    "V": "#86EFAC",  # Verde    - Vacaciones
}

CODIGO_A_NUM = {"M": 0, "T": 1, "N": 2, "D": 3, "V": 4}

MESES_ES = [
    "Enero",
    "Febrero",
    "Marzo",
    "Abril",
    "Mayo",
    "Junio",
    "Julio",
    "Agosto",
    "Septiembre",
    "Octubre",
    "Noviembre",
    "Diciembre",
]


# ------------------------------------------------------------------------------
# 2. GENERACIÓN DE LA FIGURA ANUAL CON MATPLOTLIB
# ------------------------------------------------------------------------------
def generar_figura_calendario(
    df_matriz: pd.DataFrame,
    anio: int,
    equipos: List[str],
) -> plt.Figure:
    """
    Construye una figura Matplotlib de 12 subgráficos (6 filas x 2 columnas)
    mostrando el turno de cada equipo para cada día del año.
    """
    df = df_matriz.copy()
    df["fecha_dt"] = pd.to_datetime(df["fecha"])
    df["mes"] = df["fecha_dt"].dt.month
    df["dia"] = df["fecha_dt"].dt.day

    cmap = ListedColormap(
        [
            COLORES_TURNO["M"],
            COLORES_TURNO["T"],
            COLORES_TURNO["N"],
            COLORES_TURNO["D"],
            COLORES_TURNO["V"],
        ]
    )

    # Ajustamos ligeramente el alto si hay muchos equipos
    alto_por_fila = max(2.8, 0.45 * len(equipos))
    fig, axes = plt.subplots(6, 2, figsize=(16, alto_por_fila * 6), dpi=130)
    fig.suptitle(
        f"Calendario Laboral {anio} — Vista Anual por Equipos (M / T / N / D / V)",
        fontsize=18,
        fontweight="bold",
        y=0.985,
    )

    for mes in range(1, 13):
        ax = axes[(mes - 1) // 2, (mes - 1) % 2]
        sub = df[df["mes"] == mes].sort_values("dia")
        num_dias = len(sub)

        if num_dias == 0:
            ax.axis("off")
            continue

        # Convertimos los códigos de turno a matriz numérica para colorear
        mat = np.zeros((len(equipos), num_dias), dtype=int)
        for r, eq in enumerate(equipos):
            vals = sub[eq].tolist()
            for c, v in enumerate(vals):
                mat[r, c] = CODIGO_A_NUM.get(v, 3)

        ax.imshow(mat, aspect="auto", cmap=cmap, vmin=0, vmax=4, interpolation="nearest")

        # Escribimos la letra del turno dentro de cada celda
        for r, eq in enumerate(equipos):
            vals = sub[eq].tolist()
            for c, v in enumerate(vals):
                ax.text(
                    c,
                    r,
                    v,
                    ha="center",
                    va="center",
                    fontsize=6.5,
                    fontweight="bold",
                    color="#1F2937",
                )

        # Borde sutil para diferenciar fines de semana
        for c, wd in enumerate(sub["dia_semana"].tolist()):
            if wd in ("sábado", "domingo"):
                ax.axvspan(
                    c - 0.5,
                    c + 0.5,
                    color="none",
                    edgecolor="#9CA3AF",
                    linewidth=0.6,
                )

        # Rejilla blanca entre celdas
        ax.set_xticks(np.arange(-0.5, num_dias, 1), minor=True)
        ax.set_yticks(np.arange(-0.5, len(equipos), 1), minor=True)
        ax.grid(which="minor", color="white", linestyle="-", linewidth=1)
        ax.tick_params(which="minor", bottom=False, left=False)

        # Etiquetas de días (número + inicial del día de la semana) y equipos
        ax.set_xticks(range(num_dias))
        etiquetas_dias = [
            f"{d}\n{w[0].upper()}" for d, w in zip(sub["dia"], sub["dia_semana"])
        ]
        ax.set_xticklabels(etiquetas_dias, fontsize=6.5)
        ax.set_yticks(range(len(equipos)))
        ax.set_yticklabels(
            [e.replace("Equipo ", "Eq ") for e in equipos],
            fontsize=8,
            fontweight="bold",
        )
        ax.set_title(f"{MESES_ES[mes - 1]} {anio}", fontsize=11, fontweight="bold", pad=6)

    # Leyenda superior compartida
    leyenda = [
        mpatches.Patch(color=COLORES_TURNO["M"], label="M: Mañana"),
        mpatches.Patch(color=COLORES_TURNO["T"], label="T: Tarde"),
        mpatches.Patch(color=COLORES_TURNO["N"], label="N: Noche"),
        mpatches.Patch(color=COLORES_TURNO["D"], label="D: Descanso"),
        mpatches.Patch(color=COLORES_TURNO["V"], label="V: Vacaciones"),
    ]
    fig.legend(
        handles=leyenda,
        loc="upper center",
        ncol=5,
        bbox_to_anchor=(0.5, 0.962),
        frameon=False,
        fontsize=11,
    )

    plt.tight_layout(rect=[0, 0, 1, 0.948])
    return fig


# ------------------------------------------------------------------------------
# 3. CONVERSIÓN DE LA FIGURA A BYTES PNG DESCARGABLES
# ------------------------------------------------------------------------------
def figura_a_png_bytes(fig: plt.Figure) -> bytes:
    """Exporta una figura Matplotlib a bytes PNG en memoria para Streamlit."""
    buffer = io.BytesIO()
    fig.savefig(buffer, format="png", bbox_inches="tight")
    buffer.seek(0)
    return buffer.getvalue()