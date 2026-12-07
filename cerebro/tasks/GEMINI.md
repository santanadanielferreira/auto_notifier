# tasks/ · Índice de contexto
> Mapa desta pasta: o que existe aqui, quando abrir o quê e as pegadinhas. O agente lê este arquivo antes de procurar qualquer coisa aqui dentro.
> Última atualização: 2026-12-07

## O que é esta pasta
Fonte única de tarefas pendentes/concluídas e lições operacionais aprendidas durante o projeto.

## O que tem aqui
| Item | O que é | Status |
|---|---|---|
| `todo.md` | Backlog ativo e histórico de tarefas concluídas | ativo |
| `lessons.md` | Regras aprendidas por correções ou armadilhas do ambiente | ativo |

## Quando abrir o quê
- Vai planejar ou verificar o próximo passo de implementação → `todo.md`
- Encontrou erro de ambiente ou quer revisar regras do projeto → `lessons.md`

## Padrões e pegadinhas
- O hook `painel.mjs` lê os primeiros 10 itens `- [ ]` de `todo.md`; manter os itens mais prioritários no topo.

<!-- Regra: este índice é MAPA, não fonte da verdade. O fato vive no arquivo.
     Se o índice e o arquivo discordarem, o arquivo vence e o índice é corrigido na hora.
     Quem mantém em dia é o /save. -->
