# ==============================================================================
# ARCHIVO: solver.py
# ==============================================================================
# FUNCIONALIDAD:
#   Motor matemático de optimización basado en Google OR-Tools (CP-SAT Solver).
#   Recibe un objeto ReglasCuadrante (desde config.py), traduce todas las
#   reglas laborales y de cobertura a restricciones matemáticas, resuelve el
#   cuadrante anual y devuelve un diccionario con el turno asignado a cada
#   equipo cada día del año (o un mensaje de error si las reglas son imposibles).
#
# ÍNDICE:
#   1. Importaciones y constantes internas
#   2. Generación de la lista de fechas del año
#   3. Definición del modelo y variables de decisión
#   4. Restricciones obligatorias (duras)
#      4.1. Un solo turno por equipo y día
#      4.2. Paradas totales (todos los equipos en Descanso/Vacaciones)
#      4.3. Días de solo Mañana (sin Tarde ni Noche)
#      4.4. Cobertura diaria en días normales (M, T, N)
#      4.5. Jornadas anuales y vacaciones por equipo
#      4.6. Descansos cortos prohibidos (N->M, N->T, T->M)
#      4.7. Racha máxima de días consecutivos trabajando
#      4.8. Racha mínima de días consecutivos trabajando (hasta fecha ajuste)
#      4.9. Racha mínima de descansos consecutivos (hasta fecha ajuste)
#      4.10. Orden biológico estricto M->T->N->D->M (hasta fecha ajuste)
#   5. Objetivos de equidad (blandos)
#   6. Ejecución del solver y extracción de resultados
# ==============================================================================

# ------------------------------------------------------------------------------
# 1. IMPORTACIONES Y CONSTANTES INTERNAS
# ------------------------------------------------------------------------------
import datetime
from typing import Dict, List, Optional, Tuple

from ortools.sat.python import cp_model

from config import (
    ReglasCuadrante,
    TRANSICIONES_NO_BIOLOGICAS,
    TRANSICIONES_PROHIBIDAS,
    TURNOS,
)


# ------------------------------------------------------------------------------
# 2. GENERACIÓN DE LA LISTA DE FECHAS DEL AÑO
# ------------------------------------------------------------------------------
def generar_fechas_anio(anio: int) -> List[str]:
    """Devuelve todas las fechas del año en formato ISO (AAAA-MM-DD)."""
    inicio = datetime.date(anio, 1, 1)
    fin = datetime.date(anio, 12, 31)
    num_dias = (fin - inicio).days + 1
    return [(inicio + datetime.timedelta(days=i)).isoformat() for i in range(num_dias)]


def obtener_indice_ajuste(fechas: List[str], dia_ajuste_mm_dd: str) -> int:
    """Devuelve el índice del día a partir del cual se flexibilizan las reglas."""
    for i, fecha_iso in enumerate(fechas):
        if fecha_iso[5:] >= dia_ajuste_mm_dd:
            return i
    return len(fechas)


# ------------------------------------------------------------------------------
# 3. DEFINICIÓN DEL MODELO Y VARIABLES DE DECISIÓN
# ------------------------------------------------------------------------------
def resolver_cuadrante(
    reglas: ReglasCuadrante,
) -> Tuple[Optional[Dict[str, Dict[str, str]]], str]:
    """
    Construye y resuelve el cuadrante anual según las reglas recibidas.

    Retorna:
      - resultado: diccionario {fecha_iso: {equipo: codigo_turno}} o None si falla.
      - mensaje: texto informativo con el estado de la resolución.
    """
    fechas = generar_fechas_anio(reglas.anio)
    num_dias = len(fechas)
    equipos = reglas.equipos
    num_equipos = len(equipos)

    # Día a partir del cual se permiten pequeños desajustes para cuadrar el año
    idx_ajuste = obtener_indice_ajuste(fechas, reglas.dia_ajuste_fin_anio)

    # Conjuntos rápidos para consultar fechas especiales en O(1)
    paradas_set = set(reglas.paradas_totales)
    solo_manana_set = set(reglas.solo_manana)

    # Creamos el modelo de programación con restricciones (CP-SAT)
    modelo = cp_model.CpModel()

    # Variable booleana (0 o 1) por cada combinación (día, equipo, turno).
    x: Dict[Tuple[int, int, str], cp_model.IntVar] = {}
    # Variable auxiliar: trabaja[(d, e)] == 1 si el equipo hace M, T o N ese día.
    trabaja: Dict[Tuple[int, int], cp_model.IntVar] = {}

    for d in range(num_dias):
        for e in range(num_equipos):
            for t in TURNOS:
                x[(d, e, t)] = modelo.NewBoolVar(f"x_d{d}_e{e}_{t}")

            w = modelo.NewBoolVar(f"trabaja_d{d}_e{e}")
            modelo.Add(w == x[(d, e, "M")] + x[(d, e, "T")] + x[(d, e, "N")])
            trabaja[(d, e)] = w

    # --------------------------------------------------------------------------
    # 4. RESTRICCIONES OBLIGATORIAS (DURAS)
    # --------------------------------------------------------------------------

    # --- 4.1. Un solo turno por equipo y día ---
    for d in range(num_dias):
        for e in range(num_equipos):
            modelo.AddExactlyOne(x[(d, e, t)] for t in TURNOS)

    # --- 4.2, 4.3 y 4.4. Paradas, días de solo Mañana y cobertura diaria ---
    for d, fecha_iso in enumerate(fechas):
        if fecha_iso in paradas_set:
            for e in range(num_equipos):
                modelo.Add(x[(d, e, "M")] == 0)
                modelo.Add(x[(d, e, "T")] == 0)
                modelo.Add(x[(d, e, "N")] == 0)
        elif fecha_iso in solo_manana_set:
            modelo.Add(sum(x[(d, e, "M")] for e in range(num_equipos)) >= 1)
            modelo.Add(
                sum(x[(d, e, "M")] for e in range(num_equipos))
                <= reglas.cobertura_m_max
            )
            modelo.Add(sum(x[(d, e, "T")] for e in range(num_equipos)) == 0)
            modelo.Add(sum(x[(d, e, "N")] for e in range(num_equipos)) == 0)
        else:
            modelo.Add(
                sum(x[(d, e, "M")] for e in range(num_equipos))
                >= reglas.cobertura_m_min
            )
            modelo.Add(
                sum(x[(d, e, "M")] for e in range(num_equipos))
                <= reglas.cobertura_m_max
            )
            modelo.Add(
                sum(x[(d, e, "T")] for e in range(num_equipos)) == reglas.cobertura_t
            )
            modelo.Add(
                sum(x[(d, e, "N")] for e in range(num_equipos)) == reglas.cobertura_n
            )

    # --- 4.5. Jornadas anuales y vacaciones por equipo ---
    for e in range(num_equipos):
        jornadas_equipo = sum(trabaja[(d, e)] for d in range(num_dias))
        modelo.Add(jornadas_equipo >= reglas.jornadas_min)
        modelo.Add(jornadas_equipo <= reglas.jornadas_max)

        vacaciones_equipo = sum(x[(d, e, "V")] for d in range(num_dias))
        modelo.Add(vacaciones_equipo >= reglas.vacaciones_min)
        modelo.Add(vacaciones_equipo <= reglas.vacaciones_max)

    # --- 4.6. Descansos cortos prohibidos (N->M, N->T, T->M) ---
    if reglas.prohibir_descanso_corto:
        for e in range(num_equipos):
            for d in range(num_dias - 1):
                for t_hoy, t_manana in TRANSICIONES_PROHIBIDAS:
                    modelo.Add(x[(d, e, t_hoy)] + x[(d + 1, e, t_manana)] <= 1)

    # --- 4.7. Racha máxima de días consecutivos trabajando ---
    ventana = reglas.max_dias_seguidos + 1
    for e in range(num_equipos):
        for d in range(num_dias - ventana + 1):
            modelo.Add(
                sum(trabaja[(d + k, e)] for k in range(ventana))
                <= reglas.max_dias_seguidos
            )

    # --- 4.8. Racha mínima de días consecutivos trabajando (hasta fecha ajuste) ---
    min_w = reglas.min_dias_seguidos
    if min_w > 1:
        limite_w = min(idx_ajuste, num_dias - min_w + 1)
        for e in range(num_equipos):
            for d in range(1, limite_w):
                for k in range(1, min_w):
                    modelo.Add(
                        trabaja[(d + k, e)] >= trabaja[(d, e)] - trabaja[(d - 1, e)]
                    )

    # --- 4.9. Racha mínima de descansos consecutivos (hasta fecha ajuste) ---
    min_d = reglas.min_descansos_seguidos
    if min_d > 1:
        limite_d = min(idx_ajuste, num_dias - min_d + 1)
        for e in range(num_equipos):
            for d in range(1, limite_d):
                for k in range(1, min_d):
                    modelo.Add(
                        (1 - trabaja[(d + k, e)])
                        >= trabaja[(d - 1, e)] - trabaja[(d, e)]
                    )

    # --- 4.10. Orden biológico estricto M->T->N->D->M (hasta fecha ajuste) ---
    if reglas.modo_biologico:
        limite_bio = min(idx_ajuste, num_dias - 1)
        for e in range(num_equipos):
            for d in range(limite_bio):
                # Permitimos saltar la regla si hoy o mañana es parada o solo mañana
                if (
                    fechas[d] in paradas_set
                    or fechas[d + 1] in paradas_set
                    or fechas[d] in solo_manana_set
                    or fechas[d + 1] in solo_manana_set
                ):
                    continue
                for t_hoy, t_manana in TRANSICIONES_NO_BIOLOGICAS:
                    modelo.Add(x[(d, e, t_hoy)] + x[(d + 1, e, t_manana)] <= 1)

    # --------------------------------------------------------------------------
    # 5. OBJETIVOS DE EQUIDAD (BLANDOS)
    # --------------------------------------------------------------------------
    penalizaciones = []
    for t in ("M", "T", "N"):
        totales_t = [
            sum(x[(d, e, t)] for d in range(num_dias)) for e in range(num_equipos)
        ]
        max_t = modelo.NewIntVar(0, num_dias, f"max_{t}")
        min_t = modelo.NewIntVar(0, num_dias, f"min_{t}")
        modelo.AddMaxEquality(max_t, totales_t)
        modelo.AddMinEquality(min_t, totales_t)
        penalizaciones.append(max_t - min_t)

    modelo.Minimize(sum(penalizaciones))

    # --------------------------------------------------------------------------
    # 6. EJECUCIÓN DEL SOLVER Y EXTRACCIÓN DE RESULTADOS
    # --------------------------------------------------------------------------
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = float(reglas.tiempo_limite_seg)
    solver.parameters.num_search_workers = 4

    estado = solver.Solve(modelo)

    if estado in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        resultado: Dict[str, Dict[str, str]] = {}
        for d, fecha_iso in enumerate(fechas):
            resultado[fecha_iso] = {}
            for e, nombre_eq in enumerate(equipos):
                for t in TURNOS:
                    if solver.Value(x[(d, e, t)]) == 1:
                        resultado[fecha_iso][nombre_eq] = t
                        break

        etiqueta = "óptima" if estado == cp_model.OPTIMAL else "válida (límite de tiempo)"
        return resultado, f"Solución {etiqueta} encontrada en {solver.WallTime():.2f} s."

    if estado == cp_model.INFEASIBLE:
        return (
            None,
            "Las reglas son matemáticamente imposibles de cumplir a la vez. "
            "Prueba a desactivar el modo biológico estricto, adelantar la fecha de ajuste "
            "o relajar los mínimos de rachas / cobertura.",
        )

    return (
        None,
        "No se encontró solución dentro del tiempo límite. "
        "Prueba a aumentar el tiempo o suavizar alguna restricción.",
    )