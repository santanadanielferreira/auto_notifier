import { CommonModule } from '@angular/common';
import { Component, OnInit, inject, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { ApiService } from '../../core/api.service';
import { MarketplaceItem } from '../../core/models';

@Component({
  selector: 'app-marketplace',
  standalone: true,
  imports: [CommonModule, RouterLink],
  template: `
    <section class="hero">
      <h1>Marketplace de Monitoramentos</h1>
      <p>
        Escolha um monitoramento abaixo para se cadastrar e receber alertas instantaneos no
        WhatsApp sempre que surgir uma ocorrencia ou oportunidade.
      </p>
    </section>

    @if (error()) {
      <div class="alert alert-error">{{ error() }}</div>
    }

    @if (loading()) {
      <div class="card">Carregando monitoramentos disponiveis...</div>
    } @else if (items().length === 0) {
      <div class="card empty-market">
        <h3>Nenhum monitoramento publicado no Marketplace ainda</h3>
        <p>Acesse o Painel Admin para ativar os watchers publicos (como as linhas do Metro).</p>
        <a routerLink="/admin" class="btn btn-primary">Ir para o Painel Admin</a>
      </div>
    } @else {
      <div class="market-grid">
        @for (item of items(); track item.id) {
          <a [routerLink]="['/subscribe', item.id]" class="market-card">
            <div class="card-banner" [style.background]="item.accent_color">
              <span class="cat-pill">{{ categoryLabel(item.category) }}</span>
              <span class="live-pill" [ngClass]="statusClass(item.status)">
                {{ statusLabel(item.status) }}
              </span>
            </div>

            <div class="card-body">
              <h2>{{ item.name }}</h2>
              <p class="desc">{{ item.description }}</p>

              <div class="summary-box">
                <span class="summary-label">Situacao atual</span>
                <strong>{{ item.last_summary || 'Aguardando primeira checagem.' }}</strong>
              </div>

              <div class="card-footer">
                <span class="subs-count">{{ item.subscriptions_count }} inscritos</span>
                <span class="cta-btn" [style.background]="item.accent_color">
                  Receber Notificacoes &rarr;
                </span>
              </div>
            </div>
          </a>
        }
      </div>

      <footer class="market-attribution">
        Dados de transporte:
        <a href="https://trilhosagora.com.br" target="_blank" rel="noopener">Trilhos Agora</a>
      </footer>
    }
  `,
  styles: [
    `
      .hero {
        margin-bottom: 1.75rem;
        h1 {
          margin: 0;
          font-size: 1.75rem;
          letter-spacing: -0.02em;
        }
        p {
          margin: 0.4rem 0 0;
          color: var(--text-muted);
          max-width: 680px;
          font-size: 0.96rem;
        }
      }
      .market-grid {
        display: grid;
        grid-template-columns: repeat(auto-fill, minmax(310px, 1fr));
        gap: 1.25rem;
      }
      .market-card {
        display: flex;
        flex-direction: column;
        background: var(--surface);
        border: 1px solid var(--border);
        border-radius: 14px;
        overflow: hidden;
        box-shadow: 0 2px 8px rgba(15, 23, 42, 0.05);
        transition: transform 0.16s ease, box-shadow 0.16s ease;
        cursor: pointer;

        &:hover {
          transform: translateY(-3px);
          box-shadow: 0 10px 24px rgba(15, 23, 42, 0.1);
        }
      }
      .card-banner {
        padding: 1rem 1.15rem;
        color: #ffffff;
        display: flex;
        justify-content: space-between;
        align-items: center;
        gap: 0.5rem;
      }
      .cat-pill {
        font-size: 0.72rem;
        text-transform: uppercase;
        letter-spacing: 0.05em;
        font-weight: 700;
        background: rgba(255, 255, 255, 0.22);
        padding: 0.2rem 0.6rem;
        border-radius: 999px;
      }
      .live-pill {
        font-size: 0.72rem;
        font-weight: 700;
        padding: 0.2rem 0.6rem;
        border-radius: 999px;
        background: rgba(255, 255, 255, 0.92);
        color: #0f172a;

        &.st-match {
          background: #fef3c7;
          color: #92400e;
        }
        &.st-ok {
          background: #dcfce7;
          color: #166534;
        }
        &.st-err {
          background: #fee2e2;
          color: #991b1b;
        }
      }
      .card-body {
        padding: 1.15rem;
        display: flex;
        flex-direction: column;
        flex: 1;
        gap: 0.85rem;

        h2 {
          margin: 0;
          font-size: 1.2rem;
        }
      }
      .desc {
        margin: 0;
        font-size: 0.88rem;
        color: var(--text-muted);
      }
      .summary-box {
        background: var(--surface-alt);
        border: 1px solid var(--border);
        border-radius: 8px;
        padding: 0.65rem 0.8rem;
        font-size: 0.85rem;
        .summary-label {
          display: block;
          font-size: 0.72rem;
          color: var(--text-muted);
          margin-bottom: 0.15rem;
        }
      }
      .card-footer {
        margin-top: auto;
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 0.75rem;
        padding-top: 0.35rem;
      }
      .subs-count {
        font-size: 0.82rem;
        color: var(--text-muted);
        font-weight: 500;
      }
      .cta-btn {
        color: #ffffff;
        padding: 0.5rem 0.95rem;
        border-radius: 8px;
        font-size: 0.84rem;
        font-weight: 600;
      }
      .empty-market {
        text-align: center;
        padding: 2.5rem 1.5rem;
        h3 {
          margin-top: 0;
        }
        p {
          color: var(--text-muted);
          margin-bottom: 1.25rem;
        }
      }
      .market-attribution {
        margin-top: 2rem;
        text-align: center;
        font-size: 0.82rem;
        color: var(--text-muted);
        a {
          text-decoration: underline;
          color: var(--text);
        }
      }
    `,
  ],
})
export class MarketplaceComponent implements OnInit {
  private readonly api = inject(ApiService);

  items = signal<MarketplaceItem[]>([]);
  loading = signal(true);
  error = signal('');

  ngOnInit(): void {
    this.api.getPublicMarketplace().subscribe({
      next: (list) => {
        this.items.set(list);
        this.loading.set(false);
      },
      error: () => {
        this.error.set('Nao foi possivel carregar o marketplace.');
        this.loading.set(false);
      },
    });
  }

  categoryLabel(category: string): string {
    const map: Record<string, string> = {
      transporte: 'Metro / Trem SP',
      agendamentos: 'Agendamento',
      geral: 'Monitor',
    };
    return map[category] ?? category;
  }

  statusLabel(status: string): string {
    const map: Record<string, string> = {
      OK: 'Operacao Normal',
      MATCH_FOUND: 'Alerta Ativo',
      ACTION_REQUIRED: 'Manutencao',
      ERROR: 'Indisponivel',
      IDLE: 'Ativo',
    };
    return map[status] ?? status;
  }

  statusClass(status: string): string {
    switch (status) {
      case 'OK':
        return 'st-ok';
      case 'MATCH_FOUND':
        return 'st-match';
      case 'ERROR':
        return 'st-err';
      default:
        return '';
    }
  }
}
