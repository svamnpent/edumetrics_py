"""
Generador de Datos Sintéticos Realistas Multi-Semestre para Pruebas y Sustentación.
Inserta estudiantes, cursos y matrículas en la base de datos SQLite para múltiples periodos:
2024-2, 2025-1 y 2025-2, permitiendo la comparación de cohortes y evolución temporal.
"""

import random
import numpy as np
from sqlalchemy.orm import Session
from app.models import Estudiante, Curso, Matricula

NOMBRES = [
    "Alejandro Morales", "Lucía Fernández", "Mateo Gómez", "Valeria Quispe",
    "Carlos Mendoza", "Camila Flores", "Sebastián Ramos", "Daniela Vargas",
    "Joaquín Castro", "Gabriela Rojas", "Diego Navarro", "Andrea Silva",
    "Nicolás Ortiz", "Mariana Chávez", "Rodrigo Herrera", "Claudia Paredes",
    "Fernando Medina", "Paula Romero", "Emilio Gutiérrez", "Natalia Reyes",
    "Samuel Espinoza", "Sofía Salazar", "Martín Delgado", "Adriana Cruz",
    "Esteban Ruiz", "Isabella Cabrera", "Tomás Huamán", "Flavia Benítez"
]

CARRERAS = [
    "Ingeniería de Sistemas",
    "Ciencia de la Computación",
    "Ingeniería de Software",
    "Ingeniería Industrial"
]

CURSOS_DATA = [
    ("CS101", "Algoritmos y Estructuras de Datos", 4),
    ("MA201", "Cálculo Multivariable", 5),
    ("CS202", "Bases de Datos Relacionales", 4),
    ("CS303", "Inteligencia Artificial", 4),
    ("MA205", "Estadística y Probabilidades", 4),
    ("CS404", "Ingeniería de Software II", 3)
]

PERIODOS_ACADEMICOS = [
    {"semestre": "2024-2", "media_asistencia": 78.0, "factor_dificultad": 1.1}, # Ciclo más exigente
    {"semestre": "2025-1", "media_asistencia": 82.0, "factor_dificultad": 1.0}, # Ciclo estándar
    {"semestre": "2025-2", "media_asistencia": 85.0, "factor_dificultad": 0.9}  # Ciclo con mejor rendimiento
]

def seed_database(db: Session, total_estudiantes: int = 50, force_reset: bool = False) -> dict:
    """
    Pobla la base de datos con datos sintéticos segmentados por periodo académico.
    """
    if force_reset:
        db.query(Matricula).delete()
        db.query(Estudiante).delete()
        db.query(Curso).delete()
        db.commit()
    elif db.query(Estudiante).first() is not None:
        return {"status": "already_seeded", "message": "La base de datos ya contiene información."}

    # 1. Crear Cursos
    cursos_db = []
    for cid, nombre, creditos in CURSOS_DATA:
        curso = Curso(id=cid, nombre=nombre, creditos=creditos)
        db.add(curso)
        cursos_db.append(curso)

    # 2. Crear Estudiantes
    estudiantes_db = []
    for i in range(1, total_estudiantes + 1):
        codigo = f"U2025{i:04d}"
        nombre = NOMBRES[(i - 1) % len(NOMBRES)] if i <= len(NOMBRES) else f"Estudiante {i}"
        carrera = random.choice(CARRERAS)
        est = Estudiante(id=codigo, nombre=nombre, carrera=carrera)
        db.add(est)
        estudiantes_db.append(est)

    db.commit()

    # 3. Crear Matrículas a lo largo de 3 periodos académicos (2024-2, 2025-1, 2025-2)
    matriculas_count = 0
    np.random.seed(42)

    for periodo_info in PERIODOS_ACADEMICOS:
        semestre = periodo_info["semestre"]
        media_asist = periodo_info["media_asistencia"]
        factor_dif = periodo_info["factor_dificultad"]

        # En cada ciclo se matricula una porción o la totalidad de alumnos
        alumnos_activos = random.sample(estudiantes_db, k=int(len(estudiantes_db) * 0.85))

        for est in alumnos_activos:
            # 3 a 5 cursos por semestre
            cursos_semestre = random.sample(cursos_db, random.randint(3, 5))
            perfil_base = np.random.normal(loc=13.0, scale=2.8)

            for curso in cursos_semestre:
                # Asistencia simulada según el semestre
                asistencia = float(np.clip(np.random.normal(loc=media_asist, scale=11.0), 35.0, 100.0))
                
                # Fórmula que relaciona asistencia + perfil + factor de dificultad del semestre
                factor_asistencia = (asistencia / 100.0) * 12.0
                ruido = np.random.normal(loc=0.0, scale=1.8)
                nota_calculada = ((factor_asistencia * 0.65) + (perfil_base * 0.35) + ruido) / factor_dif
                
                nota_final = float(np.clip(np.round(nota_calculada, 1), 0.0, 20.0))
                nota_parcial = float(np.clip(np.round(nota_final + np.random.normal(0, 1.2), 1), 0.0, 20.0))

                mat = Matricula(
                    estudiante_id=est.id,
                    curso_id=curso.id,
                    semestre=semestre,
                    porcentaje_asistencia=round(asistencia, 1),
                    nota_parcial=nota_parcial,
                    nota_final=nota_final
                )
                db.add(mat)
                matriculas_count += 1

    db.commit()

    return {
        "status": "success",
        "estudiantes_creados": len(estudiantes_db),
        "cursos_creados": len(cursos_db),
        "semestres_registrados": [p["semestre"] for p in PERIODOS_ACADEMICOS],
        "matriculas_creadas": matriculas_count
    }
