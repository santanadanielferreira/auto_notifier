import { CommonModule } from '@angular/common';
import { Component, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { Router } from '@angular/router';
import { AuthService } from '../../core/auth.service';

@Component({
  selector: 'app-login',
  standalone: true,
  imports: [CommonModule, FormsModule],
  template: `
    <div class="login-wrap">
      <div class="card login-card">
        <h1>Acesso Administrativo</h1>
        <p class="subtitle">Entre para gerenciar seus monitoramentos, sessoes e assinantes.</p>

        @if (error()) {
          <div class="alert alert-error">{{ error() }}</div>
        }

        <form (ngSubmit)="submit()">
          <div class="form-field">
            <label for="username">Usuario</label>
            <input id="username" name="username" type="text" [(ngModel)]="username" required />
          </div>

          <div class="form-field">
            <label for="password">Senha</label>
            <input id="password" name="password" type="password" [(ngModel)]="password" required />
          </div>

          <button type="submit" class="btn btn-primary full-btn" [disabled]="loading()">
            {{ loading() ? 'Entrando...' : 'Entrar' }}
          </button>
        </form>
      </div>
    </div>
  `,
  styles: [
    `
      .login-wrap {
        display: flex;
        justify-content: center;
        padding: 3rem 1rem;
      }
      .login-card {
        width: 100%;
        max-width: 400px;
        h1 {
          margin: 0;
          font-size: 1.35rem;
        }
      }
      .subtitle {
        color: var(--text-muted);
        font-size: 0.88rem;
        margin: 0.35rem 0 1.25rem;
      }
      .full-btn {
        width: 100%;
        margin-top: 0.5rem;
      }
    `,
  ],
})
export class LoginComponent {
  private readonly auth = inject(AuthService);
  private readonly router = inject(Router);

  username = 'admin';
  password = '';
  loading = signal(false);
  error = signal('');

  submit(): void {
    this.loading.set(true);
    this.error.set('');
    this.auth.login(this.username.trim(), this.password).subscribe({
      next: () => {
        this.loading.set(false);
        this.router.navigate(['/admin']);
      },
      error: (err) => {
        this.loading.set(false);
        this.error.set(err?.error?.detail ?? 'Falha ao autenticar.');
      },
    });
  }
}
