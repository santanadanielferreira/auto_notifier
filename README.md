# Auto Notifier

Plataforma modular de checagem recorrente em sites (agendamento de passaporte, consulado, monitoramento de preços e outros fluxos) com painel administrativo em Angular, back-end modular em Python (FastAPI + APScheduler) e notificações iniciais via WhatsApp.

## Estrutura do Repositório

- `backend/`: API REST FastAPI, agendador APScheduler, SQLAlchemy + Alembic, registry de módulos (`app/modules/`) e adaptadores de notificação (`app/notifiers/`).
- `frontend/`: SPA Angular com formulários dinâmicos gerados automaticamente a partir do JSON Schema de cada módulo e canal.
- `deploy/`: script de bootstrap para EC2 `t3.micro` (AWS Free Tier).
- `cerebro/`: base de conhecimento local (Segundo Cérebro v3) isolada do código para consulta no Obsidian e acompanhamento contínuo.

## Rodando Localmente (Desenvolvimento)

### 1. Back-end
```powershell
cd backend
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```

Para rodar os testes do back-end:
```powershell
cd backend
.\.venv\Scripts\pytest.exe -v
```

### 2. Front-end
```powershell
cd frontend
npm.cmd start
```
Acesse `http://localhost:4200` (o proxy encaminha `/api` para `http://localhost:8000`).

## Rodando com Docker (Local ou AWS EC2 Free Tier)

1. Copie `.env.example` para `.env` e ajuste `SECRET_KEY` e `WA_BASIC_AUTH`.
2. Suba com o container local de WhatsApp (`whatsmeow`):
```bash
docker compose --profile whatsapp up -d --build
```
3. Para parear o WhatsApp local via QR Code, acesse a interface da bridge na porta `3000` (com o usuário/senha definidos em `WA_BASIC_AUTH`) ou use o driver oficial **Meta Cloud API** diretamente no cadastro do canal no painel Angular.

## Como Adicionar um Novo Módulo de Checagem

Veja o guia em [contrato-modulo.md](cerebro/modulos/contrato-modulo.md): basta criar um arquivo Python em `backend/app/modules/` herdando de `BaseCheckModule`. O módulo passa a aparecer automaticamente na API (`/api/modules`) e no formulário do Angular.
