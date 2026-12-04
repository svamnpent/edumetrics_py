import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable, Subject, tap } from 'rxjs';
import {
  KPISummary,
  CorrelacionResponse,
  DesaprobadosPorCurso,
  StudentRankingItem,
  RiskStudentItem,
  SemesterEvolutionItem,
  CsvUploadResponse,
  SeedResponse
} from '../models/analytics.models';

@Injectable({
  providedIn: 'root'
})
export class AnalyticsService {
  private readonly http = inject(HttpClient);
  private readonly baseUrl = 'http://localhost:8000/api/v1';

  // Notificador reactivo para refrescar datos cuando se sube un CSV o se puebla la BD
  private readonly dataUpdated$ = new Subject<void>();

  get onDataUpdated(): Observable<void> {
    return this.dataUpdated$.asObservable();
  }

  notifyUpdate(): void {
    this.dataUpdated$.next();
  }

  private buildParams(semestre?: string): HttpParams {
    let params = new HttpParams();
    if (semestre && semestre !== '' && semestre !== 'TODOS') {
      params = params.set('semestre', semestre);
    }
    return params;
  }

  getSemestres(): Observable<string[]> {
    return this.http.get<string[]>(`${this.baseUrl}/analytics/semestres`);
  }

  getEvolucionSemestral(): Observable<SemesterEvolutionItem[]> {
    return this.http.get<SemesterEvolutionItem[]>(`${this.baseUrl}/analytics/evolucion-semestral`);
  }

  getKpis(semestre?: string): Observable<KPISummary> {
    return this.http.get<KPISummary>(`${this.baseUrl}/analytics/kpis`, {
      params: this.buildParams(semestre)
    });
  }

  getCorrelacion(semestre?: string): Observable<CorrelacionResponse> {
    return this.http.get<CorrelacionResponse>(`${this.baseUrl}/analytics/correlacion`, {
      params: this.buildParams(semestre)
    });
  }

  getDesaprobadosPorCurso(semestre?: string): Observable<DesaprobadosPorCurso[]> {
    return this.http.get<DesaprobadosPorCurso[]>(`${this.baseUrl}/analytics/desaprobados-por-curso`, {
      params: this.buildParams(semestre)
    });
  }

  getRanking(semestre?: string): Observable<StudentRankingItem[]> {
    return this.http.get<StudentRankingItem[]>(`${this.baseUrl}/analytics/ranking`, {
      params: this.buildParams(semestre)
    });
  }

  getEstudiantesRiesgo(semestre?: string): Observable<RiskStudentItem[]> {
    return this.http.get<RiskStudentItem[]>(`${this.baseUrl}/analytics/estudiantes-riesgo`, {
      params: this.buildParams(semestre)
    });
  }

  exportExcelReport(semestre?: string): Observable<Blob> {
    return this.http.get(`${this.baseUrl}/analytics/export/excel`, {
      params: this.buildParams(semestre),
      responseType: 'blob'
    });
  }

  uploadCsv(file: File): Observable<CsvUploadResponse> {
    const formData = new FormData();
    formData.append('file', file, file.name);

    return this.http.post<CsvUploadResponse>(`${this.baseUrl}/matriculas/upload-csv`, formData).pipe(
      tap(() => this.notifyUpdate())
    );
  }

  seedData(forceReset: boolean = true): Observable<SeedResponse> {
    return this.http.post<SeedResponse>(`${this.baseUrl}/matriculas/seed?force_reset=${forceReset}`, {}).pipe(
      tap(() => this.notifyUpdate())
    );
  }
}