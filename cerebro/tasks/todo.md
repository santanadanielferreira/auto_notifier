# Todo único do vault
> Fonte única de tarefas. Alimentado pelo protocolo de captura e pelo /save. Não criar outras listas de tarefas em outros lugares.

## Esta semana (espelho do foco)
- [ ] Parear WhatsApp (`whatsmeow` via túnel AWS SSM) ou configurar Meta Cloud API no painel (`http://15.229.23.117/channels`)
- [ ] Testar o módulo `pf_passaporte` com sessão real no SINPA via Sessão ao Vivo (`/session-renew/:id`) e ajustar seletores se necessário
- [ ] Criar módulo de Consulado e módulo de Passagens Aéreas sobre o contrato `BaseCheckModule`

## Concluídas (mover pra cá com data)
- [x] 2026-12-07: Autenticação JWT de Admin, assinantes com envio em batch, Sessão ao Vivo (Playwright CDP Screencast) e módulo `pf_passaporte` implementados
- [x] 2026-12-07: Ambiente AWS Free Tier (`sa-east-1`, `i-0b4c52882066a4b65`) provisionado e esteira manual no GitHub Actions validada (`run 47944374300`)
- [x] 2026-12-07: Fase 1 concluída (Segundo Cérebro v3 criado em `cerebro/` com hooks ativos e skill `/save`)
- [x] 2026-12-07: Fase 2 concluída (Fundação modular FastAPI, SQLAlchemy 2.0, Alembic, criptografia Fernet, Registry, APScheduler)
- [x] 2026-12-07: Fase 3 concluída (`WhatsAppNotifier`, `WebhookNotifier`, `http_monitor`, `appointment_monitor`, 4 testes pytest passando)
- [x] 2026-12-07: Fase 4 concluída (Painel Angular 19 com `DynamicSchemaFormComponent`, Dashboard, Canais e Histórico compilado)
- [x] 2026-12-07: Fase 5 concluída (Dockerfiles, `docker-compose.yml`, `.env.example`, `deploy/aws-ec2-bootstrap.sh`, `README.md`)
