# Como usar o Segundo Cérebro do Auto Notifier

> Criado em 2026-12-07 com base na arquitetura v3 da skill Segundo Cérebro, integrado ao Antigravity e compatível com Obsidian.

## Como abrir no Obsidian
Abra a pasta `cerebro/` como vault no Obsidian ("Open folder as vault"). O código em `backend/` e `frontend/` fica fora do vault para manter o Obsidian leve e rápido.

## Os 3 movimentos do dia a dia

**1. Falar (captura automática)**
Durante as sessões de desenvolvimento, qualquer decisão nova, ideia de módulo ou bug resolvido é gravada imediatamente no arquivo certo dentro de `cerebro/`:
- "Quero adicionar um módulo para monitorar passagens da Latam com alerta abaixo de R$ 800"
- "O site da PF mudou o seletor da tabela de horários"

**2. Perguntar (recuperação)**
- "Qual é o contrato para criar um módulo novo?"
- "O que ficou pendente no todo da semana?"
- "Quais são os cuidados para não gerar cobrança na AWS Free Tier?"

**3. Fechar (`/save`)**
Ao terminar um bloco de trabalho, peça `/save`. A skill faz a varredura da sessão, atualiza `cerebro/tasks/todo.md`, `cerebro/tasks/lessons.md`, `cerebro/memoria/foco-da-semana.md` e mantém os índices `GEMINI.md` de cada pasta atualizados.

## O mapa do vault (`cerebro/`)
| Pasta | O que mora lá |
|---|---|
| `memoria/` | Contexto vivo do projeto (`MEMORY.md`, `foco-da-semana.md`, `projeto-contexto.md`) |
| `tasks/` | Lista única de tarefas (`todo.md`) e lições aprendidas (`lessons.md`) |
| `conhecimento/` | Notas técnicas estruturadas (`wiki/`) |
| `modulos/` | Contratos, guias e especificações dos módulos de checagem |
| `arquivo/` | Histórico arquivado com data (nunca deletar) |

## O que NUNCA fazer
- Não colocar código de programação dentro de `cerebro/`.
- Não criar pastas vazias "para quando precisar".
- Não usar o travessão (U+2014) nos textos do vault.
