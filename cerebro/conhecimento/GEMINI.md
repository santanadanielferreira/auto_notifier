# conhecimento/ · Índice de contexto
> Mapa desta pasta: o que existe aqui, quando abrir o quê e as pegadinhas. O agente lê este arquivo antes de procurar qualquer coisa aqui dentro.
> Última atualização: 2026-12-07

## O que é esta pasta
Armazena conhecimento técnico consolidado (`wiki/`) sobre a arquitetura da plataforma e suas decisões de engenharia.

## O que tem aqui
| Item | O que é | Status |
|---|---|---|
| `wiki/arquitetura-plataforma.md` | Visão consolidada do monólito modular, contratos e topologia AWS | ativo |

## Quando abrir o quê
- Precisa entender o fluxo de ponta a ponta (Scheduler -> Módulo -> Deduplicação -> Notifier) → `wiki/arquitetura-plataforma.md`

## Padrões e pegadinhas
- Manter apenas notas destiladas em `wiki/`; código-fonte nunca deve ser copiado para cá.

<!-- Regra: este índice é MAPA, não fonte da verdade. O fato vive no arquivo.
     Se o índice e o arquivo discordarem, o arquivo vence e o índice é corrigido na hora.
     Quem mantém em dia é o /save. -->
