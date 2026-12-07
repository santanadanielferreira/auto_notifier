---
tipo: contexto
atualizado: 2026-12-07
---

# Contexto do Projeto: Auto Notifier

## Objetivo
Plataforma pessoal de auto checagem recorrente em sites (passaporte, entrevista em consulado, preços de passagens e futuros módulos), com painel web simples de configuração e alertas imediatos.

## Stack Definida
- **Front-end:** Angular 19+ (Standalone, Reactive Forms dinâmicos via JSON Schema).
- **Back-end:** Python (FastAPI + APScheduler + HTTPX + Playwright + SQLAlchemy 2.0 + Alembic).
- **Banco de dados:** SQLite em modo WAL por padrão (compatível com migração direta para Amazon RDS PostgreSQL privado via `DATABASE_URL`).
- **Notificações:** Interface `BaseNotifier` plugável, iniciando com WhatsApp (driver local `whatsmeow` em Go ou driver oficial Meta Cloud API) e suporte estrutural para Telegram, E-mail (SES/SMTP) e Webhook.

## Premissas de Infraestrutura (AWS Free Tier)
- Região AWS definida: `sa-east-1` (São Paulo).
- Rodar containers com `docker compose` em 1 instância EC2 `t3.micro` (1 GB RAM + 2 GB Swap configurado no bootstrap) dentro das 750h/mês dos primeiros 12 meses.
- Porta 80 aberta (`0.0.0.0/0`) para acesso pelo celular; porta 22 fechada (deploy e manutenção via AWS SSM).
- Deploy inicial com container `whatsapp` (`whatsmeow`) ativo e `INSTALL_PLAYWRIGHT=true` no back-end.
- Semáforo `MAX_CONCURRENT_BROWSERS=1` para não estourar memória RAM ao abrir Playwright.
- Alerta de orçamento (AWS Budgets) de US$ 1,00 para `santanadanielferreira@gmail.com` com Budget Action para parar a instância EC2 automaticamente caso o limite seja atingido.
- Evitar Fargate (sem camada gratuita permanente) e evitar IPv4 público extra em RDS (custo mensal adicional de IPv4 público).
- Caminho pós-12 meses (Always Free): migrar Front-end para S3 + CloudFront e rotinas de checagem para AWS Lambda (Container Image) + EventBridge Scheduler.
