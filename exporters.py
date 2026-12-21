# ==============================================================================
# ARCHIVO: exporters.py
# ==============================================================================
# FUNCIONALIDAD:
#   Convierte el diccionario de resultados generado por solver.py en:
#     - Un DataFrame maestro (compatible con el formato CSV de Turnos Local).
#     - Un DataFrame de resumen anual por equipo (jornadas, M, T, N, D, V).
#     - Un DataFrame en formato calendario/matriz (días en filas, equipos en columnas).
#     - El texto CSV en UTF-8 listo para descargar desde Streamlit.
#
# ÍNDICE:
#   1. Importaciones
#   2. Generación del DataFrame maestro (formato Turnos Local)
#   3. Generación del DataFrame resumen por equipo
#   4. Generación de la vista matriz (para visualizar en pantalla)
#   5. Conversión a CSV descargable
# ==============================================================================

# ------------------------------------------------------------------------------
# 1. IMPORTACIONES
# ------------------------------------------------------------------------------
import datetime
from typing import Dict, List

import pandas as pd

from config import DIAS_SEMANA_ES, TURNO_INFO


# ------------------------------------------------------------------------------
# 2. GENERACIÓN DEL DATAFRAME MAESTRO (FORMATO TURNOS LOCAL)
# ------------------------------------------------------------------------------
def generar_dataframe_maestro(
    resultado: Dict[str, Dict[str, str]],
    equipos: List[str],
) -> pd.DataFrame:
    """
    Convierte {fecha_iso: {equipo: codigo_turno}} en una tabla con exactamente
    las mismas 12 columnas que importa y exporta la web offline Turnos Local.
    """
    filas = []

    for fecha_iso in sorted(resultado.keys()):
        fecha_dt = datetime.date.fromisoformat(fecha_iso)
        dia_semana = DIAS_SEMANA_ES[fecha_dt.weekday()]
        asignaciones = resultado[fecha_iso]

        for equipo in equipos:
            codigo = asignaciones.get(equipo, "D")
            info = TURNO_INFO[codigo]

            # Si el turno cruza medianoche (ej. Noche 22:00 -> 06:00), termina al día siguiente
            if info["cruza"] == "si":
                fecha_fin = (fecha_dt + datetime.timedelta(days=1)).isoformat()
            else:
                fecha_fin = fecha_iso

            filas.append(
                {
                    "fecha": fecha_iso,
                    "dia_semana": dia_semana,
                    "equipo": equipo,
                    "turno_codigo": codigo,
                    "turno_nombre": info["nombre"],
                    "hora_inicio": info["inicio"],
                    "hora_fin": info["fin"],
                    "fecha_fin": fecha_fin,
                    "cruza_medianoche": info["cruza"],
                    "confirmado_dia": "no",
                    "confirmado_equipo": "Pendiente",
                    "nota_dia": "",
                }
            )

    return pd.DataFrame(filas)


# ------------------------------------------------------------------------------
# 3. GENERACIÓN DEL DATAFRAME RESUMEN POR EQUIPO
# ------------------------------------------------------------------------------
def generar_resumen_equipos(df_maestro: pd.DataFrame) -> pd.DataFrame:
    """
    Calcula el total de jornadas trabajadas (M+T+N) y el desglose de cada tipo
    de turno por equipo para comprobar de un vistazo la equidad del cuadrante.
    """
    if df_maestro.empty:
        return pd.DataFrame()

    resumen = (
        df_maestro.groupby("equipo", sort=False)
        .agg(
            Jornadas=("turno_codigo", lambda s: s.isin(["M", "T", "N"]).sum()),
            Mañana=("turno_codigo", lambda s: (s == "M").sum()),
            Tarde=("turno_codigo", lambda s: (s == "T").sum()),
            Noche=("turno_codigo", lambda s: (s == "N").sum()),
            Descanso=("turno_codigo", lambda s: (s == "D").sum()),
            Vacaciones=("turno_codigo", lambda s: (s == "V").sum()),
            Total_dias=("fecha", "count"),
        )
        .reset_index()
    )
    return resumen


# ------------------------------------------------------------------------------
# 4. GENERACIÓN DE LA VISTA MATRIZ (PARA VISUALIZAR EN PANTALLA)
# ------------------------------------------------------------------------------
def generar_vista_matriz(
    df_maestro: pd.DataFrame,
    equipos: List[str],
) -> pd.DataFrame:
    """
    Pivota los datos para mostrar una fila por fecha y una columna por equipo,
    facilitando la lectura visual del cuadrante dentro de la web.
    """
    if df_maestro.empty:
        return pd.DataFrame()

    matriz = df_maestro.pivot(
        index=["fecha", "dia_semana"],
        columns="equipo",
        values="turno_codigo",
    ).reset_index()

    # Respetamos el orden original de los equipos
    columnas_ordenadas = ["fecha", "dia_semana"] + [
        eq for eq in equipos if eq in matriz.columns
    ]
    return matriz[columnas_ordenadas]


# ------------------------------------------------------------------------------
# 5. CONVERSIÓN A CSV DESCARGABLE
# ------------------------------------------------------------------------------
def dataframe_a_csv_bytes(df: pd.DataFrame) -> bytes:
    """Codifica un DataFrame en CSV UTF-8 listo para el botón de descarga."""
    return df.to_csv(index=False).encode("utf-8")