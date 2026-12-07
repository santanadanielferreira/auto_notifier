---
name: foco-da-semana
description: Foco semanal vigente; injetado em toda sessão via hook SessionStart e atualizado pelo /save (ou toda segunda-feira)
---

# Foco da Semana

**Semana de:** 2026-12-07
**Prioridade 1:** Estruturar a base da plataforma modular (Back-end FastAPI + Registry de Módulos + Agendador)
**Prioridade 2:** Implementar motor de notificações com WhatsApp inicial (`whatsmeow` / Meta Cloud API) e painel Angular
**Prioridade 3:** Preparar containers Docker otimizados para rodar na AWS Free Tier (EC2 `t3.micro`)
**Bloqueio principal:** Nenhum bloqueio no momento; construir fundação e validar ponta a ponta

> Regra: se a data acima tiver mais de 7 dias, o hook de sessão avisa e o agente pergunta o foco novo antes de seguir com trabalho estratégico.

## Histórico
- 2026-12-07: primeira versão criada na estruturação do projeto Auto Notifier.
