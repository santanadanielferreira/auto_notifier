---
tipo: wiki
atualizado: 2026-12-07
---

# Arquitetura da Plataforma Auto Notifier

## Estilo Arquitetural
**Monólito Modular** em Python (`FastAPI` + `APScheduler` + `SQLAlchemy`) combinado com SPA em **Angular** e bridge leve de WhatsApp em container separado quando usado driver local.

## Fluxo de Execução de uma Checagem
1. O `SchedulerService` dispara o job do `Watcher` (intervalo em minutos ou cron), ou o usuário aciona `POST /api/watchers/{id}/run`.
2. O `CheckRunner` busca o módulo no `ModuleRegistry` pelo `module_slug` e valida `config_json` com `module.config_model`.
3. Se `manifest.execution_mode == "browser"`, adquire o semáforo `MAX_CONCURRENT_BROWSERS` (padrão 1) para proteger a RAM do container.
4. O método `module.check(config, last_state, context)` retorna `CheckResult` com um dos quatro status:
   - `MATCH_FOUND`: melhoria ou condição atingida (ex: data mais próxima que `last_best_date`). Atualiza `last_state` e dispara notificações.
   - `NO_CHANGE`: checagem concluída sem novidade; atualiza `last_state` se necessário e não gera spam.
   - `ACTION_REQUIRED`: sessão expirada, login exigido ou verificação anti-bot humana detectada. Envia alerta uma única vez na transição para `ACTION_REQUIRED`.
   - `ERROR`: erro de rede, timeout ou quebra de seletor.

## Segurança e Segredos
- Credenciais de canais (tokens Meta Cloud API, senhas Basic Auth, headers de webhook) e `session_data` (cookies de login) são criptografados em repouso com Fernet (`SECRET_KEY`).
- A API nunca devolve campos marcados como secretos sem mascaramento em consultas comuns.
