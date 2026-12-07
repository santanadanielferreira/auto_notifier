import { CommonModule } from '@angular/common';
import { Component, OnInit, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ApiService } from '../../core/api.service';
import { Subscriber, Watcher, WatcherSubscription } from '../../core/models';

@Component({
  selector: 'app-subscribers',
  standalone: true,
  imports: [CommonModule, FormsModule],
  template: `
    <div class="page-header">
      <div>
        <h1>Assinantes e Notificacao em Batch</h1>
        <p>Cadastre usuarios que receberao alertas no WhatsApp quando um watcher encontrar novidade.</p>
      </div>
    </div>

    @if (error()) {
      <div class="alert alert-error">{{ error() }}</div>
    }
    @if (feedback()) {
      <div class="alert alert-success">{{ feedback() }}</div>
    }

    <div class="layout">
      <div class="card">
        <h3>Novo Assinante</h3>
        <div class="form-field">
          <label for="sub-name">Nome *</label>
          <input id="sub-name" type="text" [(ngModel)]="newName" placeholder="Ex: Joao Silva" />
        </div>
        <div class="form-field">
          <label for="sub-phone">WhatsApp (DDI + DDD + numero) *</label>
          <input id="sub-phone" type="text" [(ngModel)]="newPhone" placeholder="5511999999999" />
        </div>
        <div class="form-field">
          <label for="sub-email">E-mail (opcional)</label>
          <input id="sub-email" type="email" [(ngModel)]="newEmail" />
        </div>
        <button type="button" class="btn btn-primary" (click)="createSubscriber()">
          Cadastrar Assinante
        </button>

        <hr class="sep" />

        <h3>Assinantes Cadastrados ({{ subscribers().length }})</h3>
        @for (s of subscribers(); track s.id) {
          <div class="sub-row">
            <div>
              <strong>{{ s.name }}</strong>
              <small>{{ s.phone }}</small>
            </div>
            <button type="button" class="btn btn-danger btn-sm" (click)="removeSubscriber(s)">
              Remover
            </button>
          </div>
        }
      </div>

      <div class="card">
        <h3>Vincular Assinantes a um Watcher</h3>
        <div class="form-field">
          <label for="w-select">Selecione o Watcher</label>
          <select
            id="w-select"
            [ngModel]="selectedWatcherId()"
            (ngModelChange)="onSelectWatcher($event)"
          >
            @for (w of watchers(); track w.id) {
              <option [ngValue]="w.id">{{ w.name }} ({{ w.subscriptions_count }} inscritos)</option>
            }
          </select>
        </div>

        @if (selectedWatcher(); as w) {
          @if (w.allow_public_signup) {
            <div class="public-box">
              <span>Link de auto-cadastro habilitado:</span>
              <button type="button" class="btn btn-sm" (click)="copyPublicUrl(w.id)">
                Copiar Link Publico
              </button>
            </div>
          }

          <div class="link-form">
            <div class="form-field">
              <label for="link-sub">Assinante</label>
              <select id="link-sub" [(ngModel)]="linkSubscriberId">
                @for (s of subscribers(); track s.id) {
                  <option [ngValue]="s.id">{{ s.name }} ({{ s.phone }})</option>
                }
              </select>
            </div>
            <div class="form-field">
              <label for="link-date">Alertar se data for anterior a (opcional)</label>
              <input id="link-date" type="date" [(ngModel)]="linkTargetDate" />
            </div>
            <div class="form-field">
              <label for="link-posts">Filtro de postos (opcional, virgula)</label>
              <input id="link-posts" type="text" [(ngModel)]="linkPosts" placeholder="Lapa, Eldorado" />
            </div>
            <button type="button" class="btn btn-primary btn-sm" (click)="linkSubscriber()">
              Vincular ao Watcher
            </button>
          </div>

          <h4 class="sub-title">Inscritos neste Watcher ({{ subscriptions().length }})</h4>
          @if (subscriptions().length === 0) {
            <p class="muted">Nenhum assinante vinculado a este monitoramento ainda.</p>
          } @else {
            @for (sub of subscriptions(); track sub.id) {
              <div class="sub-row">
                <div>
                  <strong>{{ sub.subscriber_name }}</strong>
                  <small>
                    {{ sub.subscriber_phone }}
                    @if (sub.target_date) {
                      · Alvo &lt; {{ sub.target_date }}
                    }
                    @if (sub.last_notified_value) {
                      · Ultimo alerta: {{ sub.last_notified_value }}
                    }
                  </small>
                </div>
                <button
                  type="button"
                  class="btn btn-danger btn-sm"
                  (click)="unlinkSubscription(sub.id)"
                >
                  Desvincular
                </button>
              </div>
            }
          }
        }
      </div>
    </div>
  `,
  styles: [
    `
      .layout {
        display: grid;
        grid-template-columns: 1fr 1.2fr;
        gap: 1.25rem;
        align-items: start;
      }
      .sep {
        border: none;
        border-top: 1px solid var(--border);
        margin: 1.25rem 0;
      }
      .sub-row {
        display: flex;
        justify-content: space-between;
        align-items: center;
        gap: 0.75rem;
        padding: 0.6rem 0;
        border-bottom: 1px solid var(--border);
        small {
          display: block;
          color: var(--text-muted);
          font-size: 0.78rem;
        }
      }
      .public-box {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 0.5rem;
        background: var(--info-bg);
        color: var(--info);
        padding: 0.65rem 0.85rem;
        border-radius: 8px;
        font-size: 0.85rem;
        margin-bottom: 1rem;
      }
      .link-form {
        background: var(--surface-alt);
        border: 1px solid var(--border);
        border-radius: 8px;
        padding: 0.9rem;
        margin-bottom: 1rem;
      }
      .sub-title {
        margin: 0.75rem 0 0.5rem;
      }
      .muted {
        color: var(--text-muted);
        font-size: 0.85rem;
      }
      @media (max-width: 860px) {
        .layout {
          grid-template-columns: 1fr;
        }
      }
    `,
  ],
})
export class SubscribersComponent implements OnInit {
  private readonly api = inject(ApiService);

  subscribers = signal<Subscriber[]>([]);
  watchers = signal<Watcher[]>([]);
  selectedWatcherId = signal<number | null>(null);
  subscriptions = signal<WatcherSubscription[]>([]);
  error = signal('');
  feedback = signal('');

  newName = '';
  newPhone = '';
  newEmail = '';
  linkSubscriberId: number | null = null;
  linkTargetDate = '';
  linkPosts = '';

  ngOnInit(): void {
    this.loadSubscribers();
    this.api.getWatchers().subscribe({
      next: (list) => {
        this.watchers.set(list);
        if (list.length > 0) {
          this.onSelectWatcher(list[0].id);
        }
      },
    });
  }

  selectedWatcher(): Watcher | null {
    const id = this.selectedWatcherId();
    return this.watchers().find((w) => w.id === id) ?? null;
  }

  loadSubscribers(): void {
    this.api.getSubscribers().subscribe({
      next: (list) => {
        this.subscribers.set(list);
        if (list.length > 0 && this.linkSubscriberId === null) {
          this.linkSubscriberId = list[0].id;
        }
      },
    });
  }

  onSelectWatcher(id: number): void {
    this.selectedWatcherId.set(id);
    this.api.getWatcherSubscriptions(id).subscribe({
      next: (subs) => this.subscriptions.set(subs),
    });
  }

  createSubscriber(): void {
    if (!this.newName.trim() || !this.newPhone.trim()) {
      this.error.set('Informe nome e WhatsApp do assinante.');
      return;
    }
    this.error.set('');
    this.api
      .createSubscriber({
        name: this.newName.trim(),
        phone: this.newPhone.trim(),
        email: this.newEmail.trim() || null,
      })
      .subscribe({
        next: (created) => {
          this.newName = '';
          this.newPhone = '';
          this.newEmail = '';
          this.feedback.set(`Assinante "${created.name}" cadastrado.`);
          this.loadSubscribers();
          this.linkSubscriberId = created.id;
        },
        error: (err) => this.error.set(err?.error?.detail ?? 'Erro ao cadastrar assinante.'),
      });
  }

  removeSubscriber(sub: Subscriber): void {
    if (!confirm(`Remover assinante "${sub.name}"?`)) return;
    this.api.deleteSubscriber(sub.id).subscribe({
      next: () => {
        this.loadSubscribers();
        const wid = this.selectedWatcherId();
        if (wid !== null) this.onSelectWatcher(wid);
      },
    });
  }

  linkSubscriber(): void {
    const wid = this.selectedWatcherId();
    if (wid === null || this.linkSubscriberId === null) {
      this.error.set('Selecione um watcher e um assinante.');
      return;
    }
    this.error.set('');
    this.api
      .addWatcherSubscription(wid, {
        subscriber_id: this.linkSubscriberId,
        target_date: this.linkTargetDate || null,
        preferred_posts: this.linkPosts.trim() || null,
      })
      .subscribe({
        next: () => {
          this.feedback.set('Assinante vinculado ao watcher.');
          this.onSelectWatcher(wid);
        },
        error: (err) => this.error.set(err?.error?.detail ?? 'Erro ao vincular assinante.'),
      });
  }

  unlinkSubscription(subId: number): void {
    const wid = this.selectedWatcherId();
    if (wid === null) return;
    this.api.deleteWatcherSubscription(wid, subId).subscribe({
      next: () => this.onSelectWatcher(wid),
    });
  }

  copyPublicUrl(watcherId: number): void {
    const url = `${window.location.origin}/subscribe/${watcherId}`;
    navigator.clipboard?.writeText(url);
    this.feedback.set(`Link copiado: ${url}`);
  }
}
