import { CommonModule } from '@angular/common';
import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { ApiService } from '../../core/api.service';
import { ModuleDescriptor, NotificationChannel, WatcherPayload } from '../../core/models';
import { DynamicSchemaFormComponent } from '../../shared/dynamic-schema-form/dynamic-schema-form.component';

@Component({
  selector: 'app-watcher-form',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink, DynamicSchemaFormComponent],
  template: `
    <div class="page-header">
      <div>
        <h1>{{ isEdit() ? 'Editar Watcher' : 'Novo Watcher' }}</h1>
        <p>Escolha o modulo, preencha os parametros e vincule os canais de alerta.</p>
      </div>
      <a routerLink="/admin" class="btn">Voltar</a>
    </div>

    @if (error()) {
      <div class="alert alert-error">{{ error() }}</div>
    }
    @if (sessionMessage()) {
      <div class="alert alert-success">{{ sessionMessage() }}</div>
    }

    <div class="card form-shell">
      <div class="form-field">
        <label for="watcher-name">Nome do Monitoramento *</label>
        <input
          id="watcher-name"
          type="text"
          [(ngModel)]="name"
          placeholder="Ex: Passaporte PF - Posto Lapa"
        />
      </div>

      <div class="form-field">
        <label for="module-select">Modulo de Checagem *</label>
        <select
          id="module-select"
          [ngModel]="selectedSlug()"
          (ngModelChange)="onModuleChange($event)"
          [disabled]="isEdit()"
        >
          @for (m of modules(); track m.slug) {
            <option [value]="m.slug">{{ m.name }} ({{ m.execution_mode }})</option>
          }
        </select>
        @if (selectedModule(); as mod) {
          <small>{{ mod.description }}</small>
        }
      </div>

      @if (selectedModule(); as mod) {
        <div class="section-box">
          <h3>Configuracao do Modulo</h3>
          <app-dynamic-schema-form
            [schema]="mod.config_schema"
            [initialValue]="initialModuleConfig()"
            (valueChange)="moduleConfig = $event"
            (validChange)="moduleValid = $event"
          />
        </div>
      }

      <div class="row-2">
        <div class="form-field">
          <label for="schedule-type">Tipo de Agendamento</label>
          <select id="schedule-type" [(ngModel)]="scheduleType">
            <option value="interval">Intervalo em minutos</option>
            <option value="cron">Expressao Cron (5 campos)</option>
          </select>
        </div>

        <div class="form-field">
          <label for="schedule-value">
            {{ scheduleType === 'interval' ? 'Intervalo (minutos)' : 'Cron (ex: 0 8 * * *)' }}
          </label>
          <input id="schedule-value" type="text" [(ngModel)]="scheduleValue" />
        </div>
      </div>

      <div class="section-box">
        <h3>Canais de Notificacao</h3>
        @if (channels().length === 0) {
          <p class="muted">
            Nenhum canal cadastrado ainda.
            <a routerLink="/channels" class="inline-link">Cadastre o WhatsApp aqui</a>.
          </p>
        } @else {
          <div class="channels-list">
            @for (ch of channels(); track ch.id) {
              <label class="channel-check">
                <input
                  type="checkbox"
                  [checked]="selectedChannels().has(ch.id)"
                  (change)="toggleChannel(ch.id)"
                />
                <span>{{ ch.name }} ({{ ch.channel_type }})</span>
              </label>
            }
          </div>
        }
      </div>

      @if (isEdit() && selectedModule()?.requires_auth_session) {
        <div class="section-box">
          <h3>Sessao Autenticada (Login ao Vivo ou JSON)</h3>
          <p class="muted">
            Status atual: {{ hasSession() ? 'Sessao salva no servidor' : 'Nenhuma sessao enviada' }}.
            Voce pode fazer login ao vivo no navegador remoto ou colar cookies JSON manualmente.
          </p>
          <div class="session-actions">
            <a [routerLink]="['/session-renew', watcherId]" class="btn btn-primary btn-sm">
              Abrir Sessao ao Vivo (Recomendado)
            </a>
          </div>
          <div class="form-field">
            <textarea
              rows="3"
              [(ngModel)]="sessionJsonInput"
              placeholder='{"cookies": [], "origins": []}'
            ></textarea>
          </div>
          <button type="button" class="btn btn-sm" (click)="uploadSession()">
            Salvar JSON Manualmente
          </button>
        </div>
      }

      <div class="form-field">
        <label class="channel-check">
          <input type="checkbox" [(ngModel)]="allowPublicSignup" />
          <span>Permitir auto-cadastro de assinantes via link publico (/subscribe/:id)</span>
        </label>
      </div>

      <div class="form-actions">
        <label class="channel-check">
          <input type="checkbox" [(ngModel)]="isActive" />
          <span>Ativar agendamento imediatamente</span>
        </label>
        <button
          type="button"
          class="btn btn-primary"
          [disabled]="saving()"
          (click)="save()"
        >
          {{ saving() ? 'Salvando...' : (isEdit() ? 'Salvar Alteracoes' : 'Criar Watcher') }}
        </button>
      </div>
    </div>
  `,
  styles: [
    `
      .form-shell {
        max-width: 780px;
      }
      .section-box {
        border: 1px solid var(--border);
        background: var(--surface-alt);
        border-radius: 8px;
        padding: 1rem;
        margin-bottom: 1rem;
        h3 {
          margin: 0 0 0.75rem;
          font-size: 0.95rem;
        }
      }
      .row-2 {
        display: grid;
        grid-template-columns: 1fr 1fr;
        gap: 1rem;
      }
      .channels-list {
        display: flex;
        flex-wrap: wrap;
        gap: 0.75rem 1.25rem;
      }
      .channel-check {
        display: inline-flex;
        align-items: center;
        gap: 0.45rem;
        font-size: 0.88rem;
        cursor: pointer;
      }
      .form-actions {
        display: flex;
        justify-content: space-between;
        align-items: center;
        margin-top: 1.25rem;
        gap: 1rem;
      }
      .muted {
        color: var(--text-muted);
        font-size: 0.85rem;
        margin: 0 0 0.75rem;
      }
      .inline-link {
        color: var(--primary);
        text-decoration: underline;
      }
      .session-actions {
        margin-bottom: 0.75rem;
      }
      @media (max-width: 640px) {
        .row-2 {
          grid-template-columns: 1fr;
        }
      }
    `,
  ],
})
export class WatcherFormComponent implements OnInit {
  private readonly api = inject(ApiService);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);

  modules = signal<ModuleDescriptor[]>([]);
  channels = signal<NotificationChannel[]>([]);
  selectedSlug = signal('');
  initialModuleConfig = signal<Record<string, unknown>>({});
  selectedChannels = signal<Set<number>>(new Set());
  isEdit = signal(false);
  hasSession = signal(false);
  saving = signal(false);
  error = signal('');
  sessionMessage = signal('');

  watcherId: number | null = null;
  name = '';
  scheduleType: 'interval' | 'cron' = 'interval';
  scheduleValue = '60';
  isActive = true;
  allowPublicSignup = false;
  moduleConfig: Record<string, unknown> = {};
  moduleValid = true;
  sessionJsonInput = '';

  selectedModule = computed(
    () => this.modules().find((m) => m.slug === this.selectedSlug()) ?? null
  );

  ngOnInit(): void {
    const idParam = this.route.snapshot.paramMap.get('id');
    if (idParam) {
      this.watcherId = Number(idParam);
      this.isEdit.set(true);
    }

    this.api.getChannels().subscribe({
      next: (chs) => this.channels.set(chs),
    });

    this.api.getModules().subscribe({
      next: (mods) => {
        this.modules.set(mods);
        if (!this.isEdit() && mods.length > 0) {
          this.selectedSlug.set(mods[0].slug);
          this.scheduleValue = String(mods[0].default_interval_minutes);
        }
        if (this.watcherId !== null) {
          this.loadWatcher(this.watcherId);
        }
      },
      error: () => this.error.set('Nao foi possivel carregar a lista de modulos.'),
    });
  }

  private loadWatcher(id: number): void {
    this.api.getWatcher(id).subscribe({
      next: (w) => {
        this.name = w.name;
        this.selectedSlug.set(w.module_slug);
        this.initialModuleConfig.set(w.config_json);
        this.moduleConfig = w.config_json;
        this.scheduleType = w.schedule_type;
        this.scheduleValue = w.schedule_value;
        this.isActive = w.is_active;
        this.allowPublicSignup = w.allow_public_signup;
        this.hasSession.set(w.has_session_data);
        this.selectedChannels.set(new Set(w.channel_ids));
      },
      error: () => this.error.set('Watcher nao encontrado.'),
    });
  }

  onModuleChange(slug: string): void {
    this.selectedSlug.set(slug);
    this.initialModuleConfig.set({});
    const mod = this.modules().find((m) => m.slug === slug);
    if (mod && !this.isEdit()) {
      this.scheduleValue = String(mod.default_interval_minutes);
    }
  }

  toggleChannel(id: number): void {
    const next = new Set(this.selectedChannels());
    if (next.has(id)) {
      next.delete(id);
    } else {
      next.add(id);
    }
    this.selectedChannels.set(next);
  }

  uploadSession(): void {
    if (!this.watcherId) return;
    this.error.set('');
    this.sessionMessage.set('');
    try {
      const parsed = JSON.parse(this.sessionJsonInput);
      this.api.updateWatcherSession(this.watcherId, parsed).subscribe({
        next: () => {
          this.hasSession.set(true);
          this.sessionMessage.set('Sessao autenticada salva com criptografia.');
          this.sessionJsonInput = '';
        },
        error: (err) => this.error.set(err?.error?.detail ?? 'Erro ao salvar sessao.'),
      });
    } catch {
      this.error.set('JSON de sessao invalido.');
    }
  }

  save(): void {
    if (!this.name.trim()) {
      this.error.set('Informe um nome para o monitoramento.');
      return;
    }
    if (!this.moduleValid) {
      this.error.set('Preencha todos os campos obrigatorios do modulo.');
      return;
    }

    this.saving.set(true);
    this.error.set('');

    const payload: WatcherPayload = {
      name: this.name.trim(),
      config_json: this.moduleConfig,
      schedule_type: this.scheduleType,
      schedule_value: this.scheduleValue.trim(),
      is_active: this.isActive,
      allow_public_signup: this.allowPublicSignup,
      channel_ids: Array.from(this.selectedChannels()),
    };

    const req$ =
      this.isEdit() && this.watcherId !== null
        ? this.api.updateWatcher(this.watcherId, payload)
        : this.api.createWatcher({ ...payload, module_slug: this.selectedSlug() });

    req$.subscribe({
      next: () => {
        this.saving.set(false);
        this.router.navigate(['/admin']);
      },
      error: (err) => {
        this.saving.set(false);
        const detail = err?.error?.detail;
        this.error.set(
          typeof detail === 'string' ? detail : 'Erro de validacao ao salvar watcher.'
        );
      },
    });
  }
}
