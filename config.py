# ==============================================================================
# ARCHIVO: config.py
# ==============================================================================
# FUNCIONALIDAD:
#   Centraliza las constantes del dominio (tipos de turno, horarios, equipos
#   por defecto, transiciones prohibidas y nombres de días) y define la clase
#   ReglasCuadrante, que agrupa todos los parámetros enviados desde el
#   formulario de app.py hacia el motor matemático (solver.py).
#
# ÍNDICE:
#   1. Importaciones
#   2. Definición de turnos y sus horarios
#   3. Equipos por defecto
#   4. Reglas de descanso (transiciones prohibidas)
#   5. Nombres de los días de la semana en español
#   6. Estructura de datos de configuración (ReglasCuadrante)
# ==============================================================================

# ------------------------------------------------------------------------------
# 1. IMPORTACIONES
# ------------------------------------------------------------------------------
from dataclasses import dataclass, field
from typing import Dict, List, Tuple


# ------------------------------------------------------------------------------
# 2. DEFINICIÓN DE TURNOS Y SUS HORARIOS
# ------------------------------------------------------------------------------
# Códigos válidos en el modelo y en Turnos Local
TURNOS: List[str] = ["M", "T", "N", "D", "V"]

# Metadatos de cada turno para la exportación al CSV maestro
TURNO_INFO: Dict[str, Dict[str, str]] = {
    "M": {"nombre": "Mañana", "inicio": "06:00", "fin": "14:00", "cruza": "no"},
    "T": {"nombre": "Tarde", "inicio": "14:00", "fin": "22:00", "cruza": "no"},
    "N": {"nombre": "Noche", "inicio": "22:00", "fin": "06:00", "cruza": "si"},
    "D": {"nombre": "Descanso", "inicio": "", "fin": "", "cruza": "no"},
    "V": {"nombre": "Vacaciones", "inicio": "", "fin": "", "cruza": "no"},
}


# ------------------------------------------------------------------------------
# 3. EQUIPOS POR DEFECTO
# ------------------------------------------------------------------------------
EQUIPOS_DEFAULT: List[str] = [
    "Equipo 1",
    "Equipo 2",
    "Equipo 3",
    "Equipo 4",
    "Equipo 5",
    "Equipo 6",
]


# ------------------------------------------------------------------------------
# 4. REGLAS DE DESCANSO (TRANSICIONES PROHIBIDAS)
# ------------------------------------------------------------------------------
# Pares (turno_hoy, turno_mañana) que incumplen el descanso mínimo entre jornadas
TRANSICIONES_PROHIBIDAS: List[Tuple[str, str]] = [
    ("N", "M"),
    ("N", "T"),
    ("T", "M"),
]

# Pares (turno_hoy, turno_mañana) prohibidos en modo calendario biológico estricto
# (solo se permite M->M/T, T->T/N, N->N/D/V, D/V->M/D/V)
TRANSICIONES_NO_BIOLOGICAS: List[Tuple[str, str]] = [
    ("M", "N"),
    ("M", "D"),
    ("M", "V"),
    ("T", "M"),
    ("T", "D"),
    ("T", "V"),
    ("N", "M"),
    ("N", "T"),
    ("D", "T"),
    ("D", "N"),
    ("V", "T"),
    ("V", "N"),
]


# ------------------------------------------------------------------------------
# 5. NOMBRES DE LOS DÍAS DE LA SEMANA EN ESPAÑOL
# ------------------------------------------------------------------------------
# Índice 0 = lunes ... índice 6 = domingo (coincide con date.weekday() de Python)
DIAS_SEMANA_ES: List[str] = [
    "lunes",
    "martes",
    "miércoles",
    "jueves",
    "viernes",
    "sábado",
    "domingo",
]


# ------------------------------------------------------------------------------
# 6. ESTRUCTURA DE DATOS DE CONFIGURACIÓN (ReglasCuadrante)
# ------------------------------------------------------------------------------
@dataclass
class ReglasCuadrante:
    """Agrupa las reglas del formulario para pasarlas limpiamente al solver."""

    # Año y lista de equipos a planificar
    anio: int = 2027
    equipos: List[str] = field(default_factory=lambda: list(EQUIPOS_DEFAULT))

    # Límites anuales por equipo (jornadas = M + T + N)
    jornadas_min: int = 213
    jornadas_max: int = 213
    vacaciones_min: int = 21
    vacaciones_max: int = 24

    # Límites de rachas consecutivas (los mínimos se flexibilizan desde el ajuste)
    min_dias_seguidos: int = 3
    max_dias_seguidos: int = 6
    min_descansos_seguidos: int = 2

    # Cobertura diaria requerida en un día normal
    cobertura_m_min: int = 1
    cobertura_m_max: int = 2
    cobertura_t: int = 1
    cobertura_n: int = 1

    # Activa o desactiva la prohibición de transiciones cortas (N->M, N->T, T->M)
    prohibir_descanso_corto: bool = True

    # Modo calendario biológico (M -> T -> N -> D -> M) y fecha de flexibilización
    modo_biologico: bool = True
    dia_ajuste_fin_anio: str = "12-15"  # Formato MM-DD

    # Fechas especiales en formato ISO (AAAA-MM-DD)
    paradas_totales: List[str] = field(
        default_factory=lambda: ["2027-01-01", "2027-12-25"]
    )
    solo_manana: List[str] = field(
        default_factory=lambda: ["2027-12-24", "2027-12-31"]
    )

    # Tiempo máximo permitido al solver para buscar la mejor solución
    tiempo_limite_seg: int = 300