# memoria/ · Índice de contexto
> Mapa desta pasta: o que existe aqui, quando abrir o quê e as pegadinhas. O agente lê este arquivo antes de procurar qualquer coisa aqui dentro.
> Última atualização: 2026-12-07

## O que é esta pasta
Guarda o contexto vivo do projeto Auto Notifier, prioridades semanais e decisões arquiteturais permanentes.

## O que tem aqui
| Item | O que é | Status |
|---|---|---|
| `MEMORY.md` | Índice rápido das notas de memória | ativo |
| `foco-da-semana.md` | Prioridades da semana vigente (lido pelo hook SessionStart) | ativo |
| `projeto-contexto.md` | Stack escolhida, premissas de módulos e regras AWS Free Tier | ativo |

## Quando abrir o quê
- Precisa saber a prioridade atual ou se o foco venceu → `foco-da-semana.md`
- Precisa conferir stack, banco ou restrições AWS → `projeto-contexto.md`

## Padrões e pegadinhas
- Manter `**Semana de:** YYYY-MM-DD` na linha exata em `foco-da-semana.md` para o hook `painel.mjs` calcular o vencimento corretamente.
- Nunca usar travessão (U+2014).

<!-- Regra: este índice é MAPA, não fonte da verdade. O fato vive no arquivo.
     Se o índice e o arquivo discordarem, o arquivo vence e o índice é corrigido na hora.
     Quem mantém em dia é o /save. -->
