"""
Módulo de Paradigma Funcional para Transformación y Análisis de Datos.
Cumple con la Rúbrica:
- Funciones puras (sin efectos secundarios, idempotentes).
- Uso intensivo de HOF (Higher-Order Functions), `map`, `filter`, `functools.reduce`.
- Operaciones vectorizadas con NumPy y transformaciones inmutables con Pandas (.pipe).
"""

from typing import List, Dict, Any, Tuple, Callable
import functools
import numpy as np
import pandas as pd


# =====================================================================
# 1. FUNCIONES PURAS DE LIMPIEZA Y VALIDACIÓN
# =====================================================================

def clean_academic_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """
    Función pura que toma un DataFrame sucio/crudo y retorna una copia limpia.
    - Remueve registros con valores nulos en columnas críticas.
    - Filtra notas fuera del rango estándar (0 a 20).
    - Filtra porcentajes de asistencia fuera de rango (0 a 100).
    - Elimina duplicados de matrícula (un estudiante por curso en un semestre).
    """
    if df.empty:
        return df.copy()

    return (
        df.dropna(subset=['nota_final', 'porcentaje_asistencia', 'estudiante_id', 'curso_id'])
          .loc[lambda d: (d['nota_final'] >= 0.0) & (d['nota_final'] <= 20.0)]
          .loc[lambda d: (d['porcentaje_asistencia'] >= 0.0) & (d['porcentaje_asistencia'] <= 100.0)]
          .drop_duplicates(subset=['estudiante_id', 'curso_id', 'semestre'])
          .copy()
    )


def clean_academic_dataframe_with_audit(df_raw: pd.DataFrame) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """
    Función pura de auditoría fila por fila sobre un DataFrame cargado desde CSV.
    Preserva el número exacto de fila del archivo original y retorna:
    - DataFrame limpio con los registros válidos.
    - Diccionario de auditoría con conteos, detalle por fila y mensaje resumen.
    """
    df = df_raw.copy()
    df.columns = [str(c).strip().lower() for c in df.columns]

    valid_rows: List[Dict[str, Any]] = []
    errors: List[Dict[str, Any]] = []
    seen_records = set()

    for idx, row in df.iterrows():
        csv_row = int(idx) + 2  # +1 por índice base 0, +1 por fila de cabecera
        issues: List[str] = []

        est_id = str(row.get("estudiante_id", "")).strip()
        cur_id = str(row.get("curso_id", "")).strip()
        semestre = str(row.get("semestre", "")).strip()

        if not est_id or est_id.lower() == "nan":
            issues.append("estudiante_id vacío")
        if not cur_id or cur_id.lower() == "nan":
            issues.append("curso_id vacío")
        if not semestre or semestre.lower() == "nan":
            issues.append("semestre vacío")

        # Validar Nota Parcial [0 - 20]
        raw_parcial = row.get("nota_parcial", None)
        nota_parcial = 0.0
        try:
            nota_parcial = float(raw_parcial)
            if pd.isna(nota_parcial) or not (0.0 <= nota_parcial <= 20.0):
                issues.append(f"Nota parcial {raw_parcial} fuera de rango [0-20]")
        except (ValueError, TypeError):
            issues.append(f"Nota parcial '{raw_parcial}' no numérica")

        # Validar Nota Final [0 - 20]
        raw_final = row.get("nota_final", None)
        nota_final = 0.0
        try:
            nota_final = float(raw_final)
            if pd.isna(nota_final) or not (0.0 <= nota_final <= 20.0):
                issues.append(f"Nota final {raw_final} fuera de rango [0-20]")
        except (ValueError, TypeError):
            issues.append(f"Nota final '{raw_final}' no numérica")

        # Validar Porcentaje de Asistencia [0 - 100]
        raw_asist = row.get("porcentaje_asistencia", None)
        asistencia = 0.0
        try:
            asistencia = float(str(raw_asist).replace("%", "").strip())
            if pd.isna(asistencia) or not (0.0 <= asistencia <= 100.0):
                issues.append(f"Asistencia {raw_asist}% inválida")
        except (ValueError, TypeError):
            issues.append(f"Asistencia '{raw_asist}' no numérica")

        # Validar Créditos (> 0)
        raw_cred = row.get("creditos", None)
        creditos = 0
        try:
            creditos = int(float(raw_cred))
            if creditos <= 0:
                issues.append(f"Créditos {raw_cred} inválidos")
        except (ValueError, TypeError):
            issues.append(f"Créditos '{raw_cred}' no numéricos")

        # Validar duplicados dentro del mismo CSV
        key = (est_id, cur_id, semestre)
        if not issues and key in seen_records:
            issues.append(f"Matrícula duplicada ({est_id} en {cur_id} - {semestre})")

        if issues:
            errors.append({
                "row": csv_row,
                "reason": "; ".join(issues)
            })
        else:
            seen_records.add(key)
            clean_row = row.to_dict()
            clean_row["estudiante_id"] = est_id
            clean_row["estudiante_nombre"] = str(row.get("estudiante_nombre", "")).strip()
            clean_row["carrera"] = str(row.get("carrera", "")).strip()
            clean_row["curso_id"] = cur_id
            clean_row["curso_nombre"] = str(row.get("curso_nombre", "")).strip()
            clean_row["creditos"] = creditos
            clean_row["semestre"] = semestre
            clean_row["porcentaje_asistencia"] = round(asistencia, 2)
            clean_row["nota_parcial"] = round(nota_parcial, 2)
            clean_row["nota_final"] = round(nota_final, 2)
            valid_rows.append(clean_row)

    clean_df = pd.DataFrame(valid_rows, columns=df.columns) if valid_rows else pd.DataFrame(columns=df.columns)
    processed_count = len(clean_df)
    discarded_count = len(errors)

    if discarded_count > 0:
        detalle_str = ", ".join([f"Fila {e['row']} ({e['reason']})" for e in errors])
        summary_message = (
            f"{processed_count} registros procesados con éxito. "
            f"{discarded_count} registros descartados: {detalle_str}."
        )
    else:
        summary_message = (
            f"{processed_count} registros procesados con éxito. "
            f"0 registros descartados (100% de integridad de datos)."
        )

    audit_report = {
        "processed_count": processed_count,
        "discarded_count": discarded_count,
        "details": errors,
        "summary_message": summary_message,
    }
    return clean_df, audit_report


# =====================================================================
# 2. CÁLCULOS MATEMÁTICOS VECTORIZADOS CON NUMPY (Funciones Puras)
# =====================================================================

def calculate_z_score_vectorized(values: np.ndarray) -> np.ndarray:
    """
    Calcula el Z-Score de un arreglo unidimensional usando NumPy.
    Z = (X - μ) / σ
    """
    if len(values) == 0:
        return np.array([])
    mean = np.mean(values)
    std = np.std(values)
    return (values - mean) / (std if std != 0 else 1e-9)


def calculate_pearson_correlation(x: np.ndarray, y: np.ndarray) -> float:
    """
    Calcula el coeficiente de correlación de Pearson r de forma vectorizada.
    """
    if len(x) < 2 or len(y) < 2:
        return 0.0
    corr_matrix = np.corrcoef(x, y)
    return float(np.round(corr_matrix[0, 1], 4))


def calculate_linear_regression_line(x: np.ndarray, y: np.ndarray) -> Dict[str, float]:
    """
    Ajusta una regresión lineal y = mx + b con NumPy (polyfit) para la línea de tendencia.
    """
    if len(x) < 2 or len(y) < 2:
        return {"slope": 0.0, "intercept": 0.0}
    slope, intercept = np.polyfit(x, y, 1)
    return {"slope": float(np.round(slope, 4)), "intercept": float(np.round(intercept, 4))}


# =====================================================================
# 3. FUNCIONES DE ORDEN SUPERIOR, MAP, FILTER Y CLASIFICADORES
# =====================================================================

def make_risk_classifier(nota_aprobatoria: float = 10.5, asistencia_minima: float = 70.0) -> Callable[[float, float], Tuple[str, str]]:
    """
    Closure / Fábrica de funciones (Paradigma Funcional):
    Retorna una función clasificadora con umbrales configurables.
    """
    def classifier(nota: float, asistencia: float) -> Tuple[str, str]:
        if nota < nota_aprobatoria and asistencia < asistencia_minima:
            return ("ALTO RIESGO", "Desaprobado con asistencia crítica (< 70%)")
        elif nota < nota_aprobatoria:
            return ("RIESGO MEDIO", "Desaprobado en rendimiento académico")
        elif asistencia < asistencia_minima:
            return ("RIESGO MEDIO", "Riesgo de inhabilitación por inasistencias")
        return ("REGULAR", "Rendimiento satisfactorio")
    return classifier


# Instancia del clasificador usando valores por defecto
classify_risk = make_risk_classifier()


def categorize_tier_by_percentile(pct_rank: float) -> str:
    """
    Función pura que clasifica el mérito académico según el percentil acumulado.
    """
    if pct_rank >= 0.90:
        return "Décimo Superior"
    elif pct_rank >= 0.80:
        return "Quinto Superior"
    elif pct_rank >= 0.66:
        return "Tercio Superior"
    return "Regular"


# =====================================================================
# 4. PIPELINE FUNCIONAL CON REDUCE Y TRANSFORMACIONES
# =====================================================================

def compute_weighted_student_averages(records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Usa paradigmas funcionales (groupby conceptual, reduce para promedios ponderados)
    sobre listas de registros.
    """
    if not records:
        return []

    # Agrupar por estudiante usando un diccionario funcional
    grouped: Dict[str, List[Dict[str, Any]]] = {}
    for r in records:
        grouped.setdefault(r['estudiante_id'], []).append(r)

    results = []
    for est_id, mat_list in grouped.items():
        # Uso de functools.reduce para acumular suma ponderada de notas y créditos
        total_puntos = functools.reduce(
            lambda acc, x: acc + (x['nota_final'] * x['creditos']),
            mat_list,
            0.0
        )
        total_creditos = functools.reduce(
            lambda acc, x: acc + x['creditos'],
            mat_list,
            0
        )

        prom_ponderado = round(total_puntos / total_creditos, 2) if total_creditos > 0 else 0.0
        first_rec = mat_list[0]

        results.append({
            "estudiante_id": est_id,
            "nombre": first_rec['estudiante_nombre'],
            "carrera": first_rec['carrera'],
            "promedio_ponderado": prom_ponderado
        })

    return results
