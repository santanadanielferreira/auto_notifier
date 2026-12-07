import { CommonModule } from '@angular/common';
import { Component, OnInit, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute } from '@angular/router';
import { ApiService } from '../../core/api.service';
import { CheckRun, Watcher } from '../../core/models';

@Component({
  selector: 'app-runs',
  standalone: true,
  imports: [CommonModule, FormsModule],
  template: `
    <div class="page-header">
      <div>
        <h1>Historico de Execucoes</h1>
        <p>Ultimas checagens registradas pelos modulos e status de disparo de notificacao.</p>
      </div>

      <div class="filter-box">
        <select [ngModel]="selectedWatcherId()" (ngModelChange)="onFilterChange($event)">
          <option [ngValue]="null">Todos os Watchers</option>
          @for (w of watchers(); track w.id) {
            <option [ngValue]="w.id">{{ w.name }}</option>
          }
        </select>
        <button type="button" class="btn" (click)="loadRuns()">Atualizar</button>
      </div>
    </div>

    <div class="card table-wrap">
      @if (runs().length === 0) {
        <p>Nenhuma execucao registrada ainda.</p>
      } @else {
        <table>
          <thead>
            <tr>
              <th>Data/Hora</th>
              <th>Watcher</th>
              <th>Status</th>
              <th>Duracao</th>
              <th>Notificado</th>
              <th>Resumo</th>
            </tr>
          </thead>
          <tbody>
            @for (r of runs(); track r.id) {
              <tr>
                <td>{{ r.started_at | date: 'dd/MM HH:mm:ss' }}</td>
                <td>{{ r.watcher_name || ('#' + r.watcher_id) }}</td>
                <td>
                  <span class="badge" [ngClass]="badgeClass(r.status)">{{ r.status }}</span>
                </td>
                <td>{{ r.duration_ms }} ms</td>
                <td>{{ r.notified ? 'Sim' : 'Nao' }}</td>
                <td>
                  <div>{{ r.summary }}</div>
                  @if (r.error_message) {
                    <small class="err-msg">{{ r.error_message }}</small>
                  }
                </td>
              </tr>
            }
          </tbody>
        </table>
      }
    </div>
  `,
  styles: [
    `
      .filter-box {
        display: flex;
        gap: 0.5rem;
        select {
          padding: 0.45rem 0.7rem;
          border: 1px solid var(--border);
          border-radius: 8px;
          background: var(--surface);
        }
      }
      .table-wrap {
        overflow-x: auto;
      }
      table {
        width: 100%;
        border-collapse: collapse;
        font-size: 0.875rem;
      }
      th,
      td {
        text-align: left;
        padding: 0.65rem 0.75rem;
        border-bottom: 1px solid var(--border);
        vertical-align: top;
      }
      th {
        font-size: 0.78rem;
        text-transform: uppercase;
        color: var(--text-muted);
      }
      .err-msg {
        color: var(--danger);
      }
    `,
  ],
})
export class RunsComponent implements OnInit {
  private readonly api = inject(ApiService);
  private readonly route = inject(ActivatedRoute);

  runs = signal<CheckRun[]>([]);
  watchers = signal<Watcher[]>([]);
  selectedWatcherId = signal<number | null>(null);

  ngOnInit(): void {
    const param = this.route.snapshot.queryParamMap.get('watcher_id');
    if (param) {
      this.selectedWatcherId.set(Number(param));
    }
    this.api.getWatchers().subscribe({ next: (list) => this.watchers.set(list) });
    this.loadRuns();
  }

  onFilterChange(id: number | null): void {
    this.selectedWatcherId.set(id);
    this.loadRuns();
  }

  loadRuns(): void {
    const id = this.selectedWatcherId();
    this.api.getRuns(id ?? undefined, 80).subscribe({
      next: (list) => this.runs.set(list),
    });
  }

  badgeClass(status: string): string {
    switch (status) {
      case 'MATCH_FOUND':
        return 'badge-match';
      case 'NO_CHANGE':
        return 'badge-ok';
      case 'ACTION_REQUIRED':
        return 'badge-action';
      case 'ERROR':
        return 'badge-error';
      default:
        return 'badge-idle';
    }
  }
}
