const payload = {
  injectSteps: [
    {
      systemMessage: {
        systemMessage:
          '<protocolo-captura>Se esta mensagem contiver decisao nova, requisito de modulo, tarefa ou licao aprendida sobre o projeto, grave em cerebro/ conforme GEMINI.md e anuncie em 1 linha. Tarefa mencionada vai para cerebro/tasks/todo.md.</protocolo-captura>'
      }
    }
  ]
};

process.stdout.write(JSON.stringify(payload));
