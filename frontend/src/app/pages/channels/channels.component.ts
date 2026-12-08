import { CommonModule } from '@angular/common';
import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ApiService } from '../../core/api.service';
import { NotificationChannel, NotifierDescriptor } from '../../core/models';
import { DynamicSchemaFormComponent } from '../../shared/dynamic-schema-form/dynamic-schema-form.component';

@Component({
  selector: 'app-channels',
  standalone: true,
  imports: [CommonModule, FormsModule, DynamicSchemaFormComponent],
  template: `
    <div class="page-header">
      <div>
        <h1>Canais de Notificacao</h1>
        <p>Configure o WhatsApp e outros canais plugaveis para receber alertas instantaneos.</p>
      </div>
    </div>

    @if (error()) {
      <div class="alert alert-error">{{ error() }}</div>
    }
    @if (feedback()) {
      <div class="alert alert-success">{{ feedback() }}</div>
    }

    <div class="card qr-card">
      <div class="qr-header">
        <div>
          <h3>Conectar WhatsApp Local (QR Code)</h3>
          <p class="qr-sub">
            1. Gere o QR Code abaixo e leia pelo seu WhatsApp (Aparelhos conectados).
            2. Depois cadastre o canal abaixo informando apenas o Numero Destino (Basic Auth ja e preenchido automaticamente pelo servidor).
          </p>
        </div>
        <span class="badge" [ngClass]="bridgeConnected() ? 'badge-match' : 'badge-action'">
          {{ bridgeConnected() ? 'Conectado' : 'Aguardando pareamento' }}
        </span>
      </div>

      <div class="qr-actions">
        <button
          type="button"
          class="btn btn-primary btn-sm"
          [disabled]="loadingQr()"
          (click)="generateQr()"
        >
          {{ loadingQr() ? 'Gerando QR...' : 'Gerar QR Code' }}
        </button>
        <button type="button" class="btn btn-sm" (click)="checkBridgeStatus()">
          Atualizar Status
        </button>
      </div>

      @if (qrDataUrl()) {
        <div class="qr-preview">
          <img [src]="qrDataUrl()" alt="QR Code WhatsApp" class="qr-img" />
          <small>Validade aproximada: {{ qrDuration() }}s. Clique em "Atualizar Status" apos escanear.</small>
        </div>
      }
    </div>

    <div class="layout">
      <div class="card">
        <h3>{{ editingId() ? 'Editar Canal' : 'Novo Canal' }}</h3>

        <div class="form-field">
          <label for="ch-name">Nome de Identificacao *</label>
          <input id="ch-name" type="text" [(ngModel)]="name" placeholder="Ex: Meu WhatsApp Pessoal" />
        </div>

        <div class="form-field">
          <label for="ch-type">Tipo de Canal *</label>
          <select
            id="ch-type"
            [ngModel]="selectedType()"
            (ngModelChange)="onTypeChange($event)"
            [disabled]="editingId() !== null"
          >
            @for (n of notifiers(); track n.channel_type) {
              <option [value]="n.channel_type">{{ n.name }}</option>
            }
          </select>
          @if (selectedNotifier(); as notif) {
            <small>{{ notif.description }}</small>
          }
        </div>

        @if (selectedNotifier(); as notif) {
          <app-dynamic-schema-form
            [schema]="notif.config_schema"
            [initialValue]="initialConfig()"
            (valueChange)="channelConfig = $event"
            (validChange)="configValid = $event"
          />
        }

        <div class="actions">
          @if (editingId()) {
            <button type="button" class="btn" (click)="resetForm()">Cancelar</button>
          }
          <button type="button" class="btn btn-primary" [disabled]="saving()" (click)="save()">
            {{ saving() ? 'Salvando...' : (editingId() ? 'Atualizar Canal' : 'Salvar Canal') }}
          </button>
        </div>
      </div>

      <div class="list-col">
        @if (channels().length === 0) {
          <div class="card">Nenhum canal cadastrado ainda.</div>
        } @else {
          @for (ch of channels(); track ch.id) {
            <div class="card channel-item">
              <div class="ch-head">
                <div>
                  <strong>{{ ch.name }}</strong>
                  <span class="badge badge-ok">{{ ch.channel_type }}</span>
                </div>
                <span class="badge" [ngClass]="ch.is_active ? 'badge-match' : 'badge-idle'">
                  {{ ch.is_active ? 'Ativo' : 'Inativo' }}
                </span>
              </div>

              <div class="ch-actions">
                <button
                  type="button"
                  class="btn btn-primary btn-sm"
                  [disabled]="testingId() === ch.id"
                  (click)="sendTest(ch)"
                >
                  {{ testingId() === ch.id ? 'Enviando...' : 'Enviar Teste' }}
                </button>
                <button type="button" class="btn btn-sm" (click)="edit(ch)">Editar</button>
                <button type="button" class="btn btn-danger btn-sm" (click)="remove(ch)">Excluir</button>
              </div>
            </div>
          }
        }
      </div>
    </div>
  `,
  styles: [
    `
      .layout {
        display: grid;
        grid-template-columns: 1.1fr 0.9fr;
        gap: 1.25rem;
        align-items: start;
      }
      .list-col {
        display: flex;
        flex-direction: column;
        gap: 0.9rem;
      }
      .channel-item {
        display: flex;
        flex-direction: column;
        gap: 0.8rem;
      }
      .ch-head {
        display: flex;
        justify-content: space-between;
        align-items: center;
        gap: 0.5rem;
        div {
          display: flex;
          align-items: center;
          gap: 0.5rem;
        }
      }
      .ch-actions,
      .actions,
      .qr-actions {
        display: flex;
        gap: 0.5rem;
        flex-wrap: wrap;
      }
      .qr-card {
        margin-bottom: 1.25rem;
      }
      .qr-header {
        display: flex;
        justify-content: space-between;
        align-items: flex-start;
        gap: 1rem;
        margin-bottom: 0.75rem;
        h3 {
          margin: 0;
        }
      }
      .qr-sub {
        margin: 0.25rem 0 0;
        color: var(--text-muted);
        font-size: 0.85rem;
      }
      .qr-preview {
        margin-top: 1rem;
        display: flex;
        flex-direction: column;
        align-items: flex-start;
        gap: 0.5rem;
      }
      .qr-img {
        width: 240px;
        height: 240px;
        border: 1px solid var(--border);
        border-radius: 8px;
        background: #fff;
        padding: 0.4rem;
      }
      @media (max-width: 860px) {
        .layout {
          grid-template-columns: 1fr;
        }
      }
    `,
  ],
})
export class ChannelsComponent implements OnInit {
  private readonly api = inject(ApiService);

  notifiers = signal<NotifierDescriptor[]>([]);
  channels = signal<NotificationChannel[]>([]);
  selectedType = signal('');
  initialConfig = signal<Record<string, unknown>>({});
  editingId = signal<number | null>(null);
  saving = signal(false);
  testingId = signal<number | null>(null);
  bridgeConnected = signal(false);
  loadingQr = signal(false);
  qrDataUrl = signal<string | null>(null);
  qrDuration = signal(30);
  error = signal('');
  feedback = signal('');

  name = '';
  channelConfig: Record<string, unknown> = {};
  configValid = true;

  selectedNotifier = computed(
    () => this.notifiers().find((n) => n.channel_type === this.selectedType()) ?? null
  );

  ngOnInit(): void {
    this.api.getNotifiers().subscribe({
      next: (list) => {
        this.notifiers.set(list);
        if (list.length > 0 && !this.selectedType()) {
          this.selectedType.set(list[0].channel_type);
        }
      },
    });
    this.loadChannels();
    this.checkBridgeStatus();
  }

  checkBridgeStatus(): void {
    this.api.getWhatsappBridgeStatus().subscribe({
      next: (st) => {
        this.bridgeConnected.set(st.connected);
        if (st.connected) {
          this.qrDataUrl.set(null);
        }
      },
      error: () => {
        this.bridgeConnected.set(false);
      },
    });
  }

  generateQr(): void {
    this.loadingQr.set(true);
    this.error.set('');
    this.feedback.set('');
    this.api.generateWhatsappQr().subscribe({
      next: (res) => {
        this.loadingQr.set(false);
        if (res.already_connected) {
          this.bridgeConnected.set(true);
          this.qrDataUrl.set(null);
          this.feedback.set('WhatsApp local ja esta conectado!');
        } else {
          this.qrDataUrl.set(res.qr_data_url);
          this.qrDuration.set(res.qr_duration);
        }
      },
      error: (err) => {
        this.loadingQr.set(false);
        this.error.set(err?.error?.detail ?? 'Erro ao gerar QR Code.');
      },
    });
  }

  loadChannels(): void {
    this.api.getChannels().subscribe({
      next: (list) => this.channels.set(list),
      error: () => this.error.set('Erro ao carregar canais.'),
    });
  }

  onTypeChange(type: string): void {
    this.selectedType.set(type);
    this.initialConfig.set({});
  }

  edit(ch: NotificationChannel): void {
    this.editingId.set(ch.id);
    this.name = ch.name;
    this.selectedType.set(ch.channel_type);
    this.initialConfig.set(ch.config);
    this.channelConfig = ch.config;
  }

  resetForm(): void {
    this.editingId.set(null);
    this.name = '';
    this.initialConfig.set({});
  }

  save(): void {
    if (!this.name.trim()) {
      this.error.set('Informe um nome para o canal.');
      return;
    }
    if (!this.configValid) {
      this.error.set('Preencha os campos obrigatorios do canal.');
      return;
    }

    this.saving.set(true);
    this.error.set('');
    this.feedback.set('');

    const id = this.editingId();
    const req$ =
      id !== null
        ? this.api.updateChannel(id, {
            name: this.name.trim(),
            config: this.channelConfig,
            is_active: true,
          })
        : this.api.createChannel({
            name: this.name.trim(),
            channel_type: this.selectedType(),
            config: this.channelConfig,
            is_active: true,
          });

    req$.subscribe({
      next: () => {
        this.saving.set(false);
        this.feedback.set('Canal salvo com sucesso.');
        this.resetForm();
        this.loadChannels();
      },
      error: (err) => {
        this.saving.set(false);
        const detail = err?.error?.detail;
        this.error.set(typeof detail === 'string' ? detail : 'Erro ao salvar canal.');
      },
    });
  }

  sendTest(ch: NotificationChannel): void {
    this.testingId.set(ch.id);
    this.error.set('');
    this.feedback.set('');
    this.api.testChannel(ch.id).subscribe({
      next: () => {
        this.testingId.set(null);
        this.feedback.set(`Mensagem de teste enviada pelo canal "${ch.name}".`);
      },
      error: (err) => {
        this.testingId.set(null);
        this.error.set(err?.error?.detail ?? 'Falha ao enviar teste.');
      },
    });
  }

  remove(ch: NotificationChannel): void {
    if (!confirm(`Excluir canal "${ch.name}"?`)) return;
    this.api.deleteChannel(ch.id).subscribe({
      next: () => this.loadChannels(),
      error: (err) => this.error.set(err?.error?.detail ?? 'Erro ao excluir canal.'),
    });
  }
}
