---
tipo: contexto
atualizado: 2026-12-07
---

# Contexto do Projeto: Auto Notifier

## Objetivo
Plataforma pessoal de auto checagem recorrente em sites (passaporte, entrevista em consulado, preços de passagens e futuros módulos), com painel web simples de configuração e alertas imediatos.

## Stack Definida
- **Front-end:** Angular 19+ (Standalone, Reactive Forms dinâmicos via JSON Schema), com Home em formato Catálogo de cards coloridos (`/` -> `/subscribe/:id`), painel administrativo protegido por JWT (`/admin`) e sessão ao vivo (`/session-renew/:id`). Servido em produção pelo Caddy 2 com HTTPS automático (Let's Encrypt).
- **Back-end:** Python (FastAPI + APScheduler + HTTPX + Playwright + SQLAlchemy 2.0 + Alembic).
- **Módulos de Transporte (Metrô SP):** Linhas 1-Azul, 5-Lilás e 9-Esmeralda consumindo `https://api.trilhosagora.com.br/v1/status` (chave gratuita em `TRILHOS_AGORA_API_KEY` no `.env` da EC2, cache 25s).
- **Banco de dados:** SQLite em modo WAL por padrão (compatível com migração direta para Amazon RDS PostgreSQL privado via `DATABASE_URL`).
- **Modelo de Assinantes (Batch):** 1 execução do watcher pelo Admin compara o estado e dispara notificações em batch (com deduplicação individual e delay anti-spam) para todos os `subscribers` ativos vinculados.
- **Notificações:** Interface `BaseNotifier` plugável, iniciando com WhatsApp (driver local `whatsmeow` em Go ou driver oficial Meta Cloud API) e suporte estrutural para Telegram, E-mail (SES/SMTP) e Webhook.
- **Renovação de Sessão (Opção A):** quando um portal exigir login ou CAPTCHA (`ACTION_REQUIRED`), o alerta vai somente para o Admin com link assinado para o painel abrir o navegador remoto ao vivo (Playwright CDP Screencast via WebSocket) e rotacionar o `storage_state` criptografado.

## Premissas de Infraestrutura (AWS Free Tier)
- Região AWS definida: `sa-east-1` (São Paulo).
- Rodar containers com `docker compose` em 1 instância EC2 `t3.micro` (1 GB RAM + 2 GB Swap configurado no bootstrap) dentro das 750h/mês dos primeiros 12 meses.
- Portas 80 (redirect HTTP) e 443 (HTTPS via Caddy 2 + Let's Encrypt) abertas (`0.0.0.0/0`) para acesso pelo celular; porta 22 fechada (deploy e manutenção via AWS SSM).
- Deploy inicial com container `whatsapp` (`whatsmeow`) ativo e `INSTALL_PLAYWRIGHT=true` no back-end.
- Semáforo `MAX_CONCURRENT_BROWSERS=1` para não estourar memória RAM ao abrir Playwright.
- Alerta de orçamento (AWS Budgets) de US$ 1,00 para `santanadanielferreira@gmail.com` com Budget Action para parar a instância EC2 automaticamente caso o limite seja atingido.
- Evitar Fargate (sem camada gratuita permanente) e evitar IPv4 público extra em RDS (custo mensal adicional de IPv4 público).
- Caminho pós-12 meses (Always Free): migrar Front-end para S3 + CloudFront e rotinas de checagem para AWS Lambda (Container Image) + EventBridge Scheduler.

## Ambiente AWS Provisionado (sa-east-1)
- **Conta AWS:** `188031664709` (`sa-east-1`)
- **Instância EC2 (`t3.micro`):** `i-0b4c52882066a4b65` (IP público: `15.229.23.117`)
- **Security Group:** `sg-020941e7342d46ff9` (`auto-notifier-sg`, portas 80 e 443 abertas, porta 22 fechada)
- **URL do Painel:** `https://15-229-23-117.sslip.io/` (IP direto: `15.229.23.117`)
- **Role OIDC GitHub Actions:** `arn:aws:iam::188031664709:role/github-actions-auto-notifier-deploy`
- **Workflow manual:** `.github/workflows/deploy-aws.yml` (`workflow_dispatch`)
- **AWS Budget:** `auto-notifier-zero-cost-alert` (limite US$ 1,00/mês, Action `736651a2-9168-4dc5-a887-3f2e86a5d446` para parar `i-0b4c52882066a4b65` ao atingir 100%)
- **Pareamento WhatsApp (`whatsmeow`, porta 3000 interna):** usar port-forwarding via AWS SSM (`aws ssm start-session --region sa-east-1 --target i-0b4c52882066a4b65 --document-name AWS-StartPortForwardingSession --parameters '{"portNumber":["3000"],"localPortNumber":["3000"]}'`) e ler a senha `WA_BASIC_AUTH` em `/opt/auto_notifier/.env`.
