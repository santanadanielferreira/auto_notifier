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
