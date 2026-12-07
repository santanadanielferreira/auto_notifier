# GEMINI.md (Auto Notifier)
> Constituição do projeto e do vault local. Leia antes de qualquer ação. Fonte única de contexto e roteamento.
> Gerada em 2026-12-07 pela skill Segundo Cérebro (arquitetura v3), adaptada para Antigravity.

---

## 1. Visão Geral do Projeto

**Projeto:** Auto Notifier (`c:/Users/dfs_2/OneDrive/Documentos/workspace/auto_notifier`)
**Objetivo:** Plataforma modular de checagem recorrente em sites (ex: passaporte, consulado, preços de passagens), com painel administrativo simples em Angular, back-end modular em Python (FastAPI + Playwright + APScheduler), notificações iniciais via WhatsApp e deploy econômico em containers na AWS Free Tier.

### Separação Código vs. Vault (Princípio 6)
- O **código da aplicação** vive em `backend/`, `frontend/`, `deploy/` e arquivos Docker na raiz.
- A **base de conhecimento** vive isolada em `cerebro/` (para abrir como vault no Obsidian sem indexar `node_modules` ou `.venv`).

---

## 2. Protocolo de Captura Contínua (regra número 1)

> **Tudo que for decidido ou informado vira registro no lugar certo, na hora.** Não existe "depois eu salvo". Não existe inbox.

1. **Toda mensagem é fonte de captura.** Se contiver decisão técnica, mudança de escopo, requisito novo de módulo ou lição aprendida, gravar imediatamente no objeto certo (§4).
2. **Anunciar em 1 linha** cada gravação: "Gravei em `cerebro/memoria/projeto-contexto.md`".
3. **No máximo 1 pergunta de completude** quando faltar dado-chave.
4. **Tarefa mencionada vira item em `cerebro/tasks/todo.md`** na hora.
5. **Correção ou armadilha descoberta vira lição em `cerebro/tasks/lessons.md`** na hora.
6. Este protocolo é sustentado por hooks em `.agents/hooks.json` (§8). O fechamento de sessão é o `/save`.

---

## 3. Estrutura do Vault (`cerebro/`)

| Pasta | O que tem |
|---|---|
| `cerebro/tasks/` | `todo.md` (fonte única de tarefas) e `lessons.md` (padrões aprendidos) |
| `cerebro/memoria/` | `MEMORY.md` (contexto vivo indexado), `foco-da-semana.md` e `projeto-contexto.md` |
| `cerebro/conhecimento/` | `wiki/` com notas técnicas destiladas da plataforma |
| `cerebro/modulos/` | Documentação operacional dos contratos e módulos de monitoramento |
| `cerebro/arquivo/` | Histórico arquivado com timestamp. Nunca tratar como ativo |
| `.agents/` | Skill `/save` e hooks de enforcement do Antigravity |

**Não existe (e não criar):** inbox, diário, pastas de fila ou "processar depois".

---

## 4. Roteamento (onde buscar e onde gravar)

> Regra de ouro: todo registro nasce dentro do objeto a que serve. Antes de varrer uma pasta com busca, ler o `GEMINI.md` dela.

| Gatilho | Destino |
|---|---|
| Tarefa, pendência, entrega de fase | `cerebro/tasks/todo.md` |
| Correção, erro recorrente, regra de ambiente | `cerebro/tasks/lessons.md` |
| Foco da semana | `cerebro/memoria/foco-da-semana.md` |
| Decisão estrutural de stack, infra ou custo | `cerebro/memoria/projeto-contexto.md` e `cerebro/conhecimento/wiki/arquitetura-plataforma.md` |
| Contrato ou novo módulo de monitoramento | `cerebro/modulos/` |
| Código de aplicação | `backend/` e `frontend/` (nunca dentro de `cerebro/`) |

---

## 5. Padrões de Nota e Naming

- **Naming:** kebab-case, datado `YYYY-MM-DD` quando for registro de sessão ou evento.
- **Índices:** toda pasta de primeiro nível dentro de `cerebro/` possui `GEMINI.md` atualizado pelo `/save`.

---

## 6. Skills

| Skill | O que faz |
|---|---|
| `save` | Fecha a sessão: checagem final de captura, resumo no objeto certo, foco da semana, todo, lessons e índices `GEMINI.md` em dia |

---

## 7. Regras de Operação

- Nunca deletar conhecimento: arquivar com timestamp em `cerebro/arquivo/`.
- Nunca usar o travessão (U+2014). Usar vírgula, dois-pontos, parênteses ou ponto final.
- No Windows PowerShell deste ambiente, usar `npm.cmd` / `npx.cmd` (em vez de `npm` / `npx`) e o executável explícito do Python ou o `.venv` em `backend/.venv/Scripts/python.exe`.
- Ao fechar um bloco de trabalho, rodar ou sugerir `/save`.

---

## 8. Enforcement (hooks ativos)

| Hook | Quando roda | O que faz |
|---|---|---|
| `.agents/hooks/painel.mjs` | `SessionStart` | Injeta o painel do projeto: foco da semana (alerta se vencido 7+ dias) + topo do `todo.md` + lembrete de captura |
| `.agents/hooks/captura.mjs` | `PreInvocation` | Injeta o protocolo de captura (§2) antes das invocações |
