import { Component, OnInit, inject, ChangeDetectorRef } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { forkJoin } from 'rxjs';
import { AnalyticsService } from './services/analytics.service';
import {
  KPISummary,
  CorrelacionResponse,
  DesaprobadosPorCurso,
  StudentRankingItem,
  RiskStudentItem,
  SemesterEvolutionItem
} from './models/analytics.models';

import { KpiCardsComponent } from './components/kpi-cards/kpi-cards.component';
import { CorrelationChartComponent } from './components/correlation-chart/correlation-chart.component';
import { CourseFailureChartComponent } from './components/course-failure-chart/course-failure-chart.component';
import { RankingTableComponent } from './components/ranking-table/ranking-table.component';
import { RiskTableComponent } from './components/risk-table/risk-table.component';
import { CsvUploaderComponent } from './components/csv-uploader/csv-uploader.component';

@Component({
  selector: 'app-root',
  standalone: true,
  imports: [
    CommonModule,
    FormsModule,
    KpiCardsComponent,
    CorrelationChartComponent,
    CourseFailureChartComponent,
    RankingTableComponent,
    RiskTableComponent,
    CsvUploaderComponent
  ],
  templateUrl: './app.html',
  styleUrl: './app.css'
})
export class App implements OnInit {
  private readonly analyticsService = inject(AnalyticsService);
  private readonly cdr = inject(ChangeDetectorRef);

  activeTab: 'dashboard' | 'ranking' | 'riesgo' | 'carga' = 'dashboard';
  isLoading = true;
  isExporting = false;
  hasError = false;

  // Segmentación Temporal
  semestres: string[] = [];
  selectedSemestre: string = ''; // '' significa 'Todos los Periodos'
  evolucionSemestral: SemesterEvolutionItem[] = [];

  kpis: KPISummary | null = null;
  correlationData: CorrelacionResponse | null = null;
  coursesData: DesaprobadosPorCurso[] = [];
  rankingData: StudentRankingItem[] = [];
  riskData: RiskStudentItem[] = [];

  ngOnInit(): void {
    this.cargarSemestresYDatos();

    // Escuchar actualizaciones de carga de CSV o seed de datos
    this.analyticsService.onDataUpdated.subscribe(() => {
      this.cargarSemestresYDatos();
    });
  }

  setTab(tab: 'dashboard' | 'ranking' | 'riesgo' | 'carga'): void {
    this.activeTab = tab;
    this.cdr.markForCheck();
  }

  onSemestreChange(nuevoSemestre: string): void {
    this.selectedSemestre = nuevoSemestre;
    this.loadAllData();
  }

  exportToExcel(): void {
    if (this.isExporting) return;
    this.isExporting = true;
    this.cdr.markForCheck();

    const sem = this.selectedSemestre;
    this.analyticsService.exportExcelReport(sem).subscribe({
      next: (blob: Blob) => {
        const url = window.URL.createObjectURL(blob);
        const link = document.createElement('a');
        link.href = url;
        const sufijo = sem ? `_${sem}` : '_Consolidado';
        link.download = `Reporte_Ejecutivo_EduMetrics${sufijo}.xlsx`;
        link.click();
        window.URL.revokeObjectURL(url);
        this.isExporting = false;
        this.cdr.markForCheck();
      },
      error: (err) => {
        console.error('Error exportando reporte Excel:', err);
        this.isExporting = false;
        this.cdr.markForCheck();
      }
    });
  }

  cargarSemestresYDatos(): void {
    this.analyticsService.getSemestres().subscribe({
      next: (lista) => {
        this.semestres = lista;
        this.loadAllData();
      },
      error: () => {
        this.loadAllData();
      }
    });
  }

  loadAllData(): void {
    this.isLoading = true;
    this.hasError = false;
    this.cdr.markForCheck();

    const sem = this.selectedSemestre;

    // Coordinar peticiones HTTP en paralelo con forkJoin
    forkJoin({
      kpis: this.analyticsService.getKpis(sem),
      correlacion: this.analyticsService.getCorrelacion(sem),
      cursos: this.analyticsService.getDesaprobadosPorCurso(sem),
      ranking: this.analyticsService.getRanking(sem),
      riesgo: this.analyticsService.getEstudiantesRiesgo(sem),
      evolucion: this.analyticsService.getEvolucionSemestral()
    }).subscribe({
      next: (data) => {
        this.kpis = data.kpis;
        this.correlationData = data.correlacion;
        this.coursesData = data.cursos;
        this.rankingData = data.ranking;
        this.riskData = data.riesgo;
        this.evolucionSemestral = data.evolucion;
        this.isLoading = false;
        this.hasError = false;
        this.cdr.markForCheck();
      },
      error: () => {
        this.hasError = true;
        this.isLoading = false;
        this.cdr.markForCheck();
      }
    });
  }
}