import { CommonModule } from '@angular/common';
import { HttpClient } from '@angular/common/http';
import { Component, OnInit, inject, signal } from '@angular/core';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';

@Component({
  selector: 'app-renew-redirect',
  standalone: true,
  imports: [CommonModule, RouterLink],
  template: `
    <div class="wrap">
      <div class="card box">
        @if (error()) {
          <h2>Link invalido ou expirado</h2>
          <p class="muted">{{ error() }}</p>
          <a routerLink="/login" class="btn btn-primary">Ir para o Painel</a>
        } @else {
          <p>Abrindo sessao ao vivo...</p>
        }
      </div>
    </div>
  `,
  styles: [
    `
      .wrap {
        display: flex;
        justify-content: center;
        padding: 3rem 1rem;
      }
      .box {
        max-width: 420px;
        width: 100%;
        text-align: center;
      }
      .muted {
        color: var(--text-muted);
        margin-bottom: 1rem;
      }
    `,
  ],
})
export class RenewRedirectComponent implements OnInit {
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly http = inject(HttpClient);

  error = signal('');

  ngOnInit(): void {
    const code = this.route.snapshot.paramMap.get('code') || '';
    this.http
      .get<{ watcher_id: number; token: string }>(`/api/public/renew-code/${encodeURIComponent(code)}`)
      .subscribe({
        next: (res) => {
          this.router.navigate(['/session-renew', res.watcher_id], {
            queryParams: { token: res.token },
            replaceUrl: true,
          });
        },
        error: () => {
          this.error.set('Este link de renovacao expirou (validade de 30 min) ou ja nao e valido.');
        },
      });
  }
}
