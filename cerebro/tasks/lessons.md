# Lessons
> Padrões aprendidos com correções e restrições do ambiente. Atualizar após QUALQUER correção ou descoberta crítica.

- **Roteamento direto, sem inbox**: todo material novo nasce dentro do objeto a que serve; não existe fila de "processar depois".
- **Regra escrita sem enforcement vira letra morta**: comportamento recorrente vive em hook (`.agents/hooks.json`), não só em texto.
- **Nunca usar o travessão (U+2014)** em nenhuma saída ou arquivo de conhecimento.
- **Python no Windows local**: `python` sem caminho aponta para o alias da Microsoft Store sem permissão; usar `C:\Users\dfs_2\AppData\Local\Python\bin\python.exe` ou `backend\.venv\Scripts\python.exe`.
- **npm/npx no PowerShell local**: a ExecutionPolicy bloqueia `npm.ps1`; invocar `npm.cmd` e `npx.cmd`.
- **gh e aws CLI no Windows local**: instalados em `C:\Program Files\GitHub CLI\gh.exe` e `C:\Program Files\Amazon\AWSCLIV2\aws.exe` (usar caminho explícito quando não estiverem no PATH da sessão).
- **AWS Free Tier**: Fargate não tem camada gratuita permanente e IPv4 público adicional é cobrado; usar EC2 `t3.micro` + 2 GB Swap e SQLite WAL (ou RDS privado sem IP público).
- **Playwright em `python:3.12-slim`**: o driver Node embutido do Playwright exige `libatomic1` instalado via `apt-get` antes de rodar `playwright install chromium --with-deps`.
- **GitHub OIDC `sub` com IDs imutáveis**: o GitHub pode enviar `repo:<owner>@<owner_id>/<repo>@<repo_id>:ref:refs/heads/main` na claim `sub`; sempre incluir ou conferir o formato exato via CloudTrail na trust policy IAM.
- **AWS SSM `AWS-RunShellScript` no Ubuntu**: roda em `/bin/sh` (`dash`), não `bash`; usar `set -eu` (sem `-o pipefail`).
- **GOWA v8+ (`go-whatsapp-web-multidevice:latest`)**: exige criar o dispositivo via `POST /devices` (`{"device_id":"default"}`), passar o header `X-Device-Id: default` em `/app/login` e `/send/message`, e enviar Basic Auth (`WA_BASIC_AUTH`).
- **Links clicáveis no WhatsApp mobile**: o WhatsApp no celular frequentemente quebra links com IP numérico puro ou query string longa (`?token=...`); usar domínio DNS (ex: `15-229-23-117.sslip.io`) e rota curta `/r/<codigo>`.
- **HTTPS obrigatório para acesso mobile**: navegadores modernos no celular (Chrome HTTPS-First, Safari e WebView do WhatsApp) promovem automaticamente `http://` em domínios para `https://` ou bloqueiam HTTP puro; abrir a porta 443 no Security Group e servir com Caddy 2 + Let's Encrypt em `sslip.io`.
- **Timezone no SQLite + Angular DatePipe**: o SQLite remove o fuso ao ler colunas `DateTime(timezone=True)` e o Pydantic serializa strings ISO sem `Z`, levando o navegador a interpretá-las como hora local. Sempre serializar `datetime` com sufixo explícito `Z` (UTC) no schema Pydantic e fixar `DATE_PIPE_DEFAULT_OPTIONS` com offset numérico (`'-0300'`) no Angular, pois o `DatePipe` usa `Date.parse(...)` e não aceita nomes IANA como `'America/Sao_Paulo'`.
