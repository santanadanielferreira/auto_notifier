---
name: save
description: Fecha a sessão de trabalho do vault cerebro/: faz checagem final de captura, salva resumo no objeto certo, atualiza foco da semana, todo.md e lessons.md, e mantém os índices GEMINI.md das pastas em dia. Use quando o usuário pedir "/save", "salva a sessão" ou ao encerrar um bloco de trabalho.
---

# Skill: /save · Fechamento de Sessão

> Fecha o bloco de trabalho garantindo que nada da conversa se perdeu, mantendo `cerebro/` alinhado ao código real do repositório.

## Setup (leia antes de executar)
1. `GEMINI.md` na raiz do projeto (§2 captura, §3 estrutura, §4 roteamento).
2. `cerebro/memoria/foco-da-semana.md` e `cerebro/tasks/todo.md`.

## Fluxo (na ordem)

### 1. Checagem de captura
Varra a conversa e liste fatos que deveriam estar gravados e ainda não foram:
- Decisão de arquitetura ou infra -> `cerebro/memoria/projeto-contexto.md` ou `cerebro/conhecimento/wiki/arquitetura-plataforma.md`
- Novo módulo ou regra de negócio -> `cerebro/modulos/`
- Tarefa ou pendência -> `cerebro/tasks/todo.md`
- Correção ou armadilha descoberta -> `cerebro/tasks/lessons.md`
Grave agora e anuncie em 1 linha por gravação.

### 2. Resumo da sessão (quando substancial)
Se houve trabalho substancial, registrar `YYYY-MM-DD-<contexto-breve>.md` dentro da pasta temática correspondente em `cerebro/` (ex: `cerebro/conhecimento/` ou `cerebro/modulos/`).

### 3. Foco da semana (`cerebro/memoria/foco-da-semana.md`)
- Se `Semana de:` tiver mais de 7 dias, perguntar novas prioridades e mover o bloco anterior para `## Histórico`.
- Se a sessão alterou prioridades ou resolveu bloqueios, atualizar apenas o que mudou.

### 4. Tasks e Lições
- Marcar itens concluídos em `cerebro/tasks/todo.md` com `[x] YYYY-MM-DD: ...` e mover para `## Concluídas`.
- Registrar novos aprendizados em `cerebro/tasks/lessons.md`.

### 5. Índices `GEMINI.md` das pastas em dia
Para cada pasta em `cerebro/` que teve arquivos criados, renomeados ou arquivados, atualizar o `<pasta>/GEMINI.md` com a tabela e data atualizadas.

### 6. Fechar
Confirmar o que foi salvo e perguntar se há mais algo para registrar antes de encerrar.

## Regras
- Kebab-case + data `YYYY-MM-DD` em novos registros.
- Nunca usar o travessão (U+2014).
- Nunca deletar notas: arquivar com timestamp em `cerebro/arquivo/`.
