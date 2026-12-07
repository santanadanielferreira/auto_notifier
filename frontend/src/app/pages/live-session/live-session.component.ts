import { CommonModule } from '@angular/common';
import { Component, OnDestroy, OnInit, inject, signal } from '@angular/core';
import { FormsModule } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { AuthService } from '../../core/auth.service';

@Component({
  selector: 'app-live-session',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink],
  template: `
    <div class="page-header">
      <div>
        <h1>Sessao ao Vivo (Login / Renovacao)</h1>
        <p>{{ statusMsg() }}</p>
      </div>
      <div class="head-actions">
        <a routerLink="/" class="btn">Voltar</a>
        <button
          type="button"
          class="btn btn-primary"
          [disabled]="!connected() || saved()"
          (click)="saveSession()"
        >
          Salvar Sessao e Encerrar
        </button>
      </div>
    </div>

    @if (errorMsg()) {
      <div class="alert alert-error">{{ errorMsg() }}</div>
    }
    @if (saved()) {
      <div class="alert alert-success">
        Sessao salva com criptografia! O watcher voltara a executar normalmente.
      </div>
    }

    <div class="card controls-bar">
      <div class="type-box">
        <input
          type="text"
          [(ngModel)]="textToSend"
          (keyup.enter)="sendText()"
          placeholder="Digite CPF, senha ou codigo aqui e toque em Enviar..."
        />
        <button type="button" class="btn btn-primary btn-sm" (click)="sendText()">Enviar Texto</button>
      </div>

      <div class="quick-keys">
        <button type="button" class="btn btn-sm" (click)="sendKey('Enter')">Enter</button>
        <button type="button" class="btn btn-sm" (click)="sendKey('Tab')">Tab</button>
        <button type="button" class="btn btn-sm" (click)="sendKey('Backspace')">Apagar</button>
        <button type="button" class="btn btn-sm" (click)="scrollPage(-300)">Rolar Cima</button>
        <button type="button" class="btn btn-sm" (click)="scrollPage(300)">Rolar Baixo</button>
      </div>

      @if (currentUrl()) {
        <div class="url-line">URL atual: {{ currentUrl() }}</div>
      }
    </div>

    <div class="card screen-card">
      @if (frameSrc()) {
        <img
          [src]="frameSrc()"
          alt="Tela remota do navegador"
          class="remote-screen"
          (click)="onScreenClick($event)"
        />
      } @else {
        <div class="waiting">Conectando ao navegador remoto na EC2...</div>
      }
    </div>
  `,
  styles: [
    `
      .head-actions {
        display: flex;
        gap: 0.5rem;
        flex-wrap: wrap;
      }
      .controls-bar {
        margin-bottom: 1rem;
        display: flex;
        flex-direction: column;
        gap: 0.7rem;
      }
      .type-box {
        display: flex;
        gap: 0.5rem;
        input {
          flex: 1;
          padding: 0.55rem 0.75rem;
          border: 1px solid var(--border);
          border-radius: 8px;
          font-size: 0.9rem;
        }
      }
      .quick-keys {
        display: flex;
        gap: 0.45rem;
        flex-wrap: wrap;
      }
      .url-line {
        font-size: 0.78rem;
        color: var(--text-muted);
        word-break: break-all;
      }
      .screen-card {
        padding: 0.5rem;
        overflow: hidden;
        text-align: center;
      }
      .remote-screen {
        width: 100%;
        max-width: 1024px;
        height: auto;
        border: 1px solid var(--border);
        border-radius: 6px;
        cursor: crosshair;
        display: block;
        margin: 0 auto;
      }
      .waiting {
        padding: 3rem 1rem;
        color: var(--text-muted);
      }
    `,
  ],
})
export class LiveSessionComponent implements OnInit, OnDestroy {
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly auth = inject(AuthService);

  private ws: WebSocket | null = null;
  private viewportW = 1024;
  private viewportH = 768;

  frameSrc = signal('');
  currentUrl = signal('');
  statusMsg = signal('Inicializando sessao remota...');
  errorMsg = signal('');
  connected = signal(false);
  saved = signal(false);
  textToSend = '';

  ngOnInit(): void {
    const watcherId = Number(this.route.snapshot.paramMap.get('id'));
    const queryToken = this.route.snapshot.queryParamMap.get('token');
    const token = queryToken || this.auth.getToken();

    if (!token) {
      this.router.navigate(['/login']);
      return;
    }

    const isMobile = typeof window !== 'undefined' && window.innerWidth < 700;
    this.viewportW = isMobile ? 412 : 1024;
    this.viewportH = isMobile ? 780 : 768;

    const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const wsUrl = `${proto}//${window.location.host}/api/ws/watchers/${watcherId}/live-session?token=${encodeURIComponent(
      token
    )}&w=${this.viewportW}&h=${this.viewportH}`;

    this.ws = new WebSocket(wsUrl);
    this.ws.onopen = () => {
      this.connected.set(true);
      this.statusMsg.set('Conectado. Toque ou clique na tela para interagir e faca o login.');
    };
    this.ws.onmessage = (event) => {
      const msg = JSON.parse(event.data);
      if (msg.type === 'frame') {
        this.frameSrc.set(`data:image/jpeg;base64,${msg.data}`);
        if (msg.url) this.currentUrl.set(msg.url);
      } else if (msg.type === 'status') {
        this.statusMsg.set(msg.message);
      } else if (msg.type === 'saved') {
        this.saved.set(true);
        this.connected.set(false);
        this.statusMsg.set('Sessao salva com sucesso.');
      } else if (msg.type === 'error') {
        this.errorMsg.set(msg.message);
      }
    };
    this.ws.onclose = () => {
      this.connected.set(false);
      if (!this.saved()) {
        this.statusMsg.set('Conexao encerrada.');
      }
    };
  }

  ngOnDestroy(): void {
    this.ws?.close();
  }

  onScreenClick(event: MouseEvent): void {
    const img = event.target as HTMLImageElement;
    const rect = img.getBoundingClientRect();
    const scaleX = this.viewportW / rect.width;
    const scaleY = this.viewportH / rect.height;
    const x = Math.round((event.clientX - rect.left) * scaleX);
    const y = Math.round((event.clientY - rect.top) * scaleY);
    this.send({ type: 'click', x, y });
  }

  sendText(): void {
    if (!this.textToSend) return;
    this.send({ type: 'type', text: this.textToSend });
    this.textToSend = '';
  }

  sendKey(key: string): void {
    this.send({ type: 'key', key });
  }

  scrollPage(deltaY: number): void {
    this.send({ type: 'scroll', deltaY });
  }

  saveSession(): void {
    this.send({ type: 'save_session' });
  }

  private send(payload: Record<string, unknown>): void {
    if (this.ws && this.ws.readyState === WebSocket.OPEN) {
      this.ws.send(JSON.stringify(payload));
    }
  }
}
