# modulos/ · Índice de contexto
> Mapa desta pasta: o que existe aqui, quando abrir o quê e as pegadinhas. O agente lê este arquivo antes de procurar qualquer coisa aqui dentro.
> Última atualização: 2026-12-07

## O que é esta pasta
Documenta os contratos e especificações de cada módulo de checagem suportado pela plataforma.

## O que tem aqui
| Item | O que é | Status |
|---|---|---|
| `contrato-modulo.md` | Guia rápido para criar e registrar um novo módulo na plataforma | ativo |
| `backend/app/modules/pf_passaporte.py` | Módulo Playwright SINPA/PF com comparação de datas e detecção `ACTION_REQUIRED` | implementado |
| `backend/app/modules/metro_sp.py` | Módulos Metrô SP (Linhas 1-Azul, 5-Lilás, 9-Esmeralda) via API Trilhos Agora | implementado |

## Quando abrir o quê
- Vai criar um novo módulo (ex: Passaporte, Consulado, Passagens) → `contrato-modulo.md`

## Padrões e pegadinhas
- Todo módulo novo deve definir `ConfigModel` com `Field(title=..., description=...)` claros, pois o Angular gera o formulário diretamente do JSON Schema exportado pelo Pydantic.

<!-- Regra: este índice é MAPA, não fonte da verdade. O fato vive no arquivo.
     Se o índice e o arquivo discordarem, o arquivo vence e o índice é corrigido na hora.
     Quem mantém em dia é o /save. -->
