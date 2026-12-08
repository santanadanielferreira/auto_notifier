import { CommonModule } from '@angular/common';
import { Component, OnInit, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { ApiService } from '../../core/api.service';
import { PublicWatcherInfo } from '../../core/models';

@Component({
  selector: 'app-public-subscribe',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink],
  template: `
    <div class="pub-wrap">
      <div class="pub-card-shell">
        <a routerLink="/" class="back-link">&larr; Voltar ao Marketplace</a>

        <div class="pub-card">
          @if (loading()) {
            <div class="pub-body"><p>Carregando informacoes...</p></div>
          } @else if (notFound()) {
            <div class="pub-body">
              <h2>Inscricao indisponivel</h2>
              <p class="muted">Este monitoramento nao existe ou nao aceita auto-cadastro.</p>
            </div>
          } @else {
            @if (info(); as w) {
            <div class="pub-banner" [style.background]="w.accent_color">
              <span class="banner-tag">{{ w.module_name }}</span>
              <h1>{{ w.name }}</h1>
              <p>{{ w.description }}</p>
            </div>

            <div class="pub-body">
              @if (w.last_summary) {
                <div class="status-pill-box">
                  <span>Situacao atual:</span>
                  <strong>{{ w.last_summary }}</strong>
                </div>
              }

              @if (done()) {
                <div class="alert alert-success">
                  Cadastro confirmado para <strong>{{ w.name }}</strong>! Voce recebera alertas no
                  WhatsApp assim que houver novidade.
                </div>
                <a routerLink="/" class="btn full-btn">Voltar para o Marketplace</a>
              } @else {
                @if (error()) {
                  <div class="alert alert-error">{{ error() }}</div>
                }

                <div class="form-field">
                  <label for="pub-name">Seu Nome *</label>
                  <input id="pub-name" type="text" [(ngModel)]="name" placeholder="Ex: Daniel" />
                </div>
                <div class="form-field">
                  <label for="pub-phone">WhatsApp (com DDI e DDD) *</label>
                  <input
                    id="pub-phone"
                    type="text"
                    [(ngModel)]="phone"
                    placeholder="5511999999999"
                  />
                  <small>Ex: 55 + DDD + numero (somente digitos).</small>
                </div>

                @if (w.category === 'agendamentos') {
                  <div class="form-field">
                    <label for="pub-date">Avisar somente para datas anteriores a (opcional)</label>
                    <input id="pub-date" type="date" [(ngModel)]="targetDate" />
                  </div>
                  <div class="form-field">
                    <label for="pub-posts">Postos de interesse (opcional)</label>
                    <input
                      id="pub-posts"
                      type="text"
                      [(ngModel)]="preferredPosts"
                      placeholder="Lapa, Eldorado"
                    />
                  </div>
                }

                <button
                  type="button"
                  class="btn btn-primary full-btn"
                  [style.background]="w.accent_color"
                  [style.borderColor]="w.accent_color"
                  (click)="submit()"
                >
                  Quero Receber Notificacoes
                </button>
              }
            </div>
            }
          }
        </div>
      </div>
    </div>
  `,
  styles: [
    `
      .pub-wrap {
        display: flex;
        justify-content: center;
        padding: 1.5rem 1rem;
      }
      .pub-card-shell {
        width: 100%;
        max-width: 480px;
      }
      .back-link {
        display: inline-block;
        margin-bottom: 0.75rem;
        font-size: 0.88rem;
        color: var(--text-muted);
        &:hover {
          color: var(--text);
        }
      }
      .pub-card {
        background: var(--surface);
        border: 1px solid var(--border);
        border-radius: 14px;
        overflow: hidden;
        box-shadow: 0 4px 14px rgba(15, 23, 42, 0.06);
      }
      .pub-banner {
        color: #ffffff;
        padding: 1.35rem 1.35rem 1.15rem;
        h1 {
          margin: 0.45rem 0 0.25rem;
          font-size: 1.4rem;
        }
        p {
          margin: 0;
          font-size: 0.88rem;
          opacity: 0.92;
        }
      }
      .banner-tag {
        font-size: 0.72rem;
        text-transform: uppercase;
        letter-spacing: 0.05em;
        font-weight: 700;
        background: rgba(255, 255, 255, 0.22);
        padding: 0.2rem 0.6rem;
        border-radius: 999px;
      }
      .pub-body {
        padding: 1.35rem;
      }
      .status-pill-box {
        background: var(--surface-alt);
        border: 1px solid var(--border);
        border-radius: 8px;
        padding: 0.65rem 0.8rem;
        font-size: 0.85rem;
        margin-bottom: 1.1rem;
        span {
          display: block;
          font-size: 0.72rem;
          color: var(--text-muted);
        }
      }
      .muted {
        color: var(--text-muted);
        font-size: 0.88rem;
      }
      .full-btn {
        width: 100%;
      }
    `,
  ],
})
export class PublicSubscribeComponent implements OnInit {
  private readonly api = inject(ApiService);
  private readonly route = inject(ActivatedRoute);

  watcherId = 0;
  info = signal<PublicWatcherInfo | null>(null);
  loading = signal(true);
  notFound = signal(false);
  done = signal(false);
  error = signal('');

  name = '';
  phone = '';
  targetDate = '';
  preferredPosts = '';

  ngOnInit(): void {
    this.watcherId = Number(this.route.snapshot.paramMap.get('id'));
    this.api.getPublicWatcherInfo(this.watcherId).subscribe({
      next: (data) => {
        this.info.set(data);
        this.loading.set(false);
      },
      error: () => {
        this.notFound.set(true);
        this.loading.set(false);
      },
    });
  }

  submit(): void {
    if (!this.name.trim() || !this.phone.trim()) {
      this.error.set('Informe seu nome e numero do WhatsApp.');
      return;
    }
    this.error.set('');
    this.api
      .publicSubscribe(this.watcherId, {
        name: this.name.trim(),
        phone: this.phone.trim(),
        target_date: this.targetDate || null,
        preferred_posts: this.preferredPosts.trim() || null,
      })
      .subscribe({
        next: () => this.done.set(true),
        error: (err) => this.error.set(err?.error?.detail ?? 'Erro ao concluir inscricao.'),
      });
  }
}
