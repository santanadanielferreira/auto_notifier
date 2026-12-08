import { CommonModule } from '@angular/common';
import { Component, OnInit, inject, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { ApiService } from '../../core/api.service';
import { ModuleDescriptor, Watcher } from '../../core/models';

@Component({
  selector: 'app-dashboard',
  standalone: true,
  imports: [CommonModule, RouterLink],
  template: `
    <div class="page-header">
      <div>
        <h1>Monitoramentos</h1>
        <p>Gerencie os sites monitorados, execute checagens manuais e acompanhe o status.</p>
      </div>
      <div class="header-actions">
        <button type="button" class="btn" [disabled]="seeding()" (click)="seedMetro()">
          {{ seeding() ? 'Criando Linhas...' : '+ Linhas Metro SP' }}
        </button>
        <a routerLink="/watchers/new" class="btn btn-primary">+ Novo Watcher</a>
      </div>
    </div>

    @if (error()) {
      <div class="alert alert-error">{{ error() }}</div>
    }
    @if (feedback()) {
      <div class="alert alert-success">{{ feedback() }}</div>
    }

    @if (loading()) {
      <div class="card">Carregando monitoramentos...</div>
    } @else if (watchers().length === 0) {
      <div class="card empty-state">
        <h3>Nenhum monitoramento configurado ainda</h3>
        <p>Configure primeiro um canal de notificacao (WhatsApp) e crie seu primeiro watcher.</p>
        <div class="empty-actions">
          <a routerLink="/channels" class="btn">Configurar Canais</a>
          <a routerLink="/watchers/new" class="btn btn-primary">Criar Primeiro Watcher</a>
        </div>
      </div>
    } @else {
      <div class="grid">
        @for (w of watchers(); track w.id) {
          <div class="card watcher-card">
            <div class="card-top">
              <div>
                <div class="title-row">
                  <h3>{{ w.name }}</h3>
                  <span class="badge" [ngClass]="badgeClass(w.status)">
                    {{ statusLabel(w.status) }}
                  </span>
                </div>
                <span class="module-tag">{{ moduleName(w.module_slug) }}</span>
              </div>
              <label class="toggle">
                <input
                  type="checkbox"
                  [checked]="w.is_active"
                  (change)="toggle(w)"
                />
                <span>{{ w.is_active ? 'Ativo' : 'Pausado' }}</span>
              </label>
            </div>

            <p class="summary">
              {{ w.last_summary || 'Nenhuma execucao realizada ainda.' }}
            </p>

            <div class="meta-grid">
              <div>
                <span class="meta-label">Frequencia</span>
                <strong>{{ scheduleLabel(w) }}</strong>
              </div>
              <div>
                <span class="meta-label">Ultima checagem</span>
                <strong>{{ w.last_run_at ? (w.last_run_at | date: 'dd/MM HH:mm') : 'Nunca' }}</strong>
              </div>
              <div>
                <span class="meta-label">Assinantes</span>
                <strong>{{ w.subscriptions_count }} inscritos</strong>
              </div>
            </div>

            <div class="card-actions">
              <button
                type="button"
                class="btn btn-primary btn-sm"
                [disabled]="runningId() === w.id"
                (click)="runNow(w)"
              >
                {{ runningId() === w.id ? 'Executando...' : 'Executar Agora' }}
              </button>
              @if (w.status === 'ACTION_REQUIRED' || requiresAuth(w.module_slug)) {
                <a [routerLink]="['/session-renew', w.id]" class="btn btn-sm">
                  Sessao ao Vivo
                </a>
              }
              <a [routerLink]="['/watchers', w.id, 'edit']" class="btn btn-sm">Editar</a>
              <a [routerLink]="['/runs']" [queryParams]="{ watcher_id: w.id }" class="btn btn-sm">
                Historico
              </a>
              <button type="button" class="btn btn-danger btn-sm" (click)="remove(w)">
                Excluir
              </button>
            </div>
          </div>
        }
      </div>
    }
  `,
  styles: [
    `
      .header-actions {
        display: flex;
        gap: 0.6rem;
        flex-wrap: wrap;
      }
      .grid {
        display: grid;
        grid-template-columns: repeat(auto-fill, minmax(340px, 1fr));
        gap: 1rem;
      }
      .watcher-card {
        display: flex;
        flex-direction: column;
        gap: 0.9rem;
      }
      .card-top {
        display: flex;
        justify-content: space-between;
        align-items: flex-start;
        gap: 0.75rem;
      }
      .title-row {
        display: flex;
        align-items: center;
        gap: 0.5rem;
        flex-wrap: wrap;
        h3 {
          margin: 0;
          font-size: 1.05rem;
        }
      }
      .module-tag {
        display: inline-block;
        margin-top: 0.2rem;
        font-size: 0.78rem;
        color: var(--text-muted);
      }
      .toggle {
        display: inline-flex;
        align-items: center;
        gap: 0.35rem;
        font-size: 0.8rem;
        cursor: pointer;
        white-space: nowrap;
      }
      .summary {
        margin: 0;
        font-size: 0.88rem;
        color: var(--text);
        background: var(--surface-alt);
        padding: 0.65rem 0.75rem;
        border-radius: 8px;
        border: 1px solid var(--border);
      }
      .meta-grid {
        display: grid;
        grid-template-columns: repeat(3, 1fr);
        gap: 0.5rem;
        font-size: 0.8rem;
      }
      .meta-label {
        display: block;
        color: var(--text-muted);
        font-size: 0.72rem;
      }
      .card-actions {
        display: flex;
        gap: 0.45rem;
        flex-wrap: wrap;
        margin-top: auto;
      }
      .empty-state {
        text-align: center;
        padding: 2.5rem 1.5rem;
        h3 {
          margin-top: 0;
        }
        p {
          color: var(--text-muted);
        }
      }
      .empty-actions {
        display: flex;
        justify-content: center;
        gap: 0.75rem;
        margin-top: 1rem;
      }
    `,
  ],
})
export class DashboardComponent implements OnInit {
  private readonly api = inject(ApiService);

  watchers = signal<Watcher[]>([]);
  modules = signal<Record<string, ModuleDescriptor>>({});
  loading = signal(true);
  seeding = signal(false);
  runningId = signal<number | null>(null);
  error = signal('');
  feedback = signal('');

  ngOnInit(): void {
    this.loadData();
  }

  loadData(): void {
    this.loading.set(true);
    this.api.getModules().subscribe({
      next: (mods) => {
        const map: Record<string, ModuleDescriptor> = {};
        for (const m of mods) map[m.slug] = m;
        this.modules.set(map);
      },
    });
    this.api.getWatchers().subscribe({
      next: (list) => {
        this.watchers.set(list);
        this.loading.set(false);
      },
      error: (err) => {
        this.error.set(err?.error?.detail ?? 'Erro ao carregar monitoramentos.');
        this.loading.set(false);
      },
    });
  }

  moduleName(slug: string): string {
    return this.modules()[slug]?.name ?? slug;
  }

  requiresAuth(slug: string): boolean {
    return this.modules()[slug]?.requires_auth_session ?? false;
  }

  scheduleLabel(w: Watcher): string {
    return w.schedule_type === 'cron' ? `Cron: ${w.schedule_value}` : `A cada ${w.schedule_value} min`;
  }

  statusLabel(status: string): string {
    const labels: Record<string, string> = {
      MATCH_FOUND: 'Oportunidade Encontrada',
      OK: 'Sem Novidades',
      ACTION_REQUIRED: 'Acao Necessaria',
      ERROR: 'Erro',
      IDLE: 'Aguardando',
    };
    return labels[status] ?? status;
  }

  badgeClass(status: string): string {
    switch (status) {
      case 'MATCH_FOUND':
        return 'badge-match';
      case 'OK':
        return 'badge-ok';
      case 'ACTION_REQUIRED':
        return 'badge-action';
      case 'ERROR':
        return 'badge-error';
      default:
        return 'badge-idle';
    }
  }

  seedMetro(): void {
    this.seeding.set(true);
    this.error.set('');
    this.feedback.set('');
    this.api.seedMetroWatchers().subscribe({
      next: (created) => {
        this.seeding.set(false);
        this.feedback.set(
          `${created.length} linhas do Metro SP configuradas e publicadas no Marketplace.`
        );
        this.loadData();
      },
      error: (err) => {
        this.seeding.set(false);
        this.error.set(err?.error?.detail ?? 'Erro ao criar watchers do Metro SP.');
      },
    });
  }

  toggle(w: Watcher): void {
    this.api.toggleWatcher(w.id).subscribe({
      next: (updated) => {
        this.watchers.update((items) => items.map((i) => (i.id === updated.id ? updated : i)));
      },
      error: (err) => this.error.set(err?.error?.detail ?? 'Erro ao alternar status.'),
    });
  }

  runNow(w: Watcher): void {
    this.runningId.set(w.id);
    this.error.set('');
    this.feedback.set('');
    this.api.runWatcherNow(w.id).subscribe({
      next: (run) => {
        this.runningId.set(null);
        this.feedback.set(`Execucao de "${w.name}" concluida: ${run.status} (${run.summary})`);
        this.loadData();
      },
      error: (err) => {
        this.runningId.set(null);
        this.error.set(err?.error?.detail ?? 'Falha ao executar checagem.');
      },
    });
  }

  remove(w: Watcher): void {
    if (!confirm(`Excluir monitoramento "${w.name}"?`)) return;
    this.api.deleteWatcher(w.id).subscribe({
      next: () => {
        this.watchers.update((items) => items.filter((i) => i.id !== w.id));
      },
      error: (err) => this.error.set(err?.error?.detail ?? 'Erro ao excluir watcher.'),
    });
  }
}
