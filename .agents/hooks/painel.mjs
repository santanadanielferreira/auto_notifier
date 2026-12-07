import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const rootDir = path.resolve(__dirname, '..', '..');
const cerebroDir = path.join(rootDir, 'cerebro');

const lines = [];
const today = new Date().toISOString().slice(0, 10);
lines.push(`PAINEL DO VAULT (${today})`);
lines.push('');

const focoPath = path.join(cerebroDir, 'memoria', 'foco-da-semana.md');
if (fs.existsSync(focoPath)) {
  const focoContent = fs.readFileSync(focoPath, 'utf8');
  lines.push('## Foco da Semana');
  const focoLines = focoContent.split(/\r?\n/).filter((line) =>
    /^\*\*(Semana de|Prioridade \d|Bloqueio principal):/.test(line)
  );
  lines.push(...focoLines);

  const match = focoContent.match(/^\*\*Semana de:\*\*\s*(\d{4}-\d{2}-\d{2})/m);
  if (match) {
    const focoDate = new Date(`${match[1]}T00:00:00Z`);
    const nowDate = new Date(`${today}T00:00:00Z`);
    const diffDays = Math.floor((nowDate.getTime() - focoDate.getTime()) / 86400000);
    if (diffDays > 7) {
      lines.push(
        `ALERTA: FOCO VENCIDO (${diffDays} dias). Pergunte o foco da semana nova e atualize cerebro/memoria/foco-da-semana.md.`
      );
    }
  }
  lines.push('');
}

const todoPath = path.join(cerebroDir, 'tasks', 'todo.md');
if (fs.existsSync(todoPath)) {
  const todoContent = fs.readFileSync(todoPath, 'utf8');
  const openTodos = todoContent
    .split(/\r?\n/)
    .filter((line) => line.startsWith('- [ ] '))
    .slice(0, 10);
  if (openTodos.length > 0) {
    lines.push('## Tarefas abertas (topo de cerebro/tasks/todo.md)');
    lines.push(...openTodos);
    lines.push('');
  }
}

lines.push('## Lembrete de captura');
lines.push(
  'Todo fato novo relevante (decisao arquitetural, requisito de modulo, licao aprendida) deve ser gravado em cerebro/ na hora, com anuncio em 1 linha. Roteamento: GEMINI.md.'
);

const payload = {
  injectSteps: [
    {
      systemMessage: {
        systemMessage: lines.join('\n')
      }
    }
  ]
};

process.stdout.write(JSON.stringify(payload));
