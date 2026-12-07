import { CommonModule } from '@angular/common';
import { Component, OnInit, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute } from '@angular/router';
import { ApiService } from '../../core/api.service';
import { PublicWatcherInfo } from '../../core/models';

@Component({
  selector: 'app-public-subscribe',
  standalone: true,
  imports: [CommonModule, FormsModule],
  template: `
    <div class="pub-wrap">
      <div class="card pub-card">
        @if (loading()) {
          <p>Carregando informacoes...</p>
        } @else if (notFound()) {
          <h2>Inscricao indisponivel</h2>
          <p class="muted">Este monitoramento nao existe ou nao aceita auto-cadastro.</p>
        } @else if (done()) {
          <div class="alert alert-success">
            Cadastro confirmado para <strong>{{ info()?.name }}</strong>! Voce recebera alertas no
            WhatsApp quando surgir uma vaga.
          </div>
        } @else {
          <h1>Receber Alertas: {{ info()?.name }}</h1>
          <p class="muted">Cadastre seu WhatsApp para ser avisado em lote quando surgir nova vaga.</p>

          @if (error()) {
            <div class="alert alert-error">{{ error() }}</div>
          }

          <div class="form-field">
            <label for="pub-name">Seu Nome *</label>
            <input id="pub-name" type="text" [(ngModel)]="name" />
          </div>
          <div class="form-field">
            <label for="pub-phone">WhatsApp (com DDI e DDD) *</label>
            <input id="pub-phone" type="text" [(ngModel)]="phone" placeholder="5511999999999" />
          </div>
          <div class="form-field">
            <label for="pub-date">Avisar somente para datas anteriores a (opcional)</label>
            <input id="pub-date" type="date" [(ngModel)]="targetDate" />
          </div>
          <div class="form-field">
            <label for="pub-posts">Postos de interesse (opcional)</label>
            <input id="pub-posts" type="text" [(ngModel)]="preferredPosts" placeholder="Lapa, Eldorado" />
          </div>

          <button type="button" class="btn btn-primary full-btn" (click)="submit()">
            Quero Receber Alertas
          </button>
        }
      </div>
    </div>
  `,
  styles: [
    `
      .pub-wrap {
        display: flex;
        justify-content: center;
        padding: 2rem 1rem;
      }
      .pub-card {
        width: 100%;
        max-width: 460px;
        h1 {
          margin: 0 0 0.35rem;
          font-size: 1.3rem;
        }
      }
      .muted {
        color: var(--text-muted);
        font-size: 0.88rem;
        margin-bottom: 1.25rem;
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
