# GRAVA: Gera Resumos, Avalia e Verifica o Aprendizado

Projeto de estudo: a partir de PDFs, slides ou textos, o Claude Code gera resumos e questões verificados (comando `/estudar`), e um app web local (FastAPI + SQLite) aplica as questões e guarda o progresso.

**Prioridade número 1: o conteúdo gerado tem que estar correto.** Um resumo com erro ou uma questão com gabarito errado ensina errado.

## Regras permanentes

- **Nunca faça commit, push ou qualquer operação que altere o histórico do Git.** Os commits são sempre feitos pelo usuário. `git status` e `git diff` podem ser usados para conferir.
- **Trabalhe em etapas pequenas.** Ao terminar cada etapa, com os testes dela passando, pare e mostre: o que foi feito, os arquivos que entram no commit e uma mensagem de commit sugerida no padrão Conventional Commits (`feat:`, `fix:`, `test:`, `docs:`, `refactor:`, `chore:`), só a linha de título, curta e em português. Espere o usuário fazer o commit antes de seguir. Nenhum commit pode deixar o projeto quebrado.
- **Sem atribuição ao Claude ou a IA no Git:** nada de `Co-Authored-By`, "Generated with Claude Code" ou menção a IA em mensagens de commit e descrições de PR. A atribuição automática está desativada em `.claude/settings.json`.
- **Nada pessoal no projeto:** nenhum arquivo pode conter informação sobre quem usa o projeto (nome, curso, instituição, computador etc.). A única exceção é o `LICENSE`, que não deve ser alterado.
- **Nomes descritivos** para variáveis, funções e arquivos. Nada de `x`, `tmp`, `d`, `q`, `res`.
- **Comentários só quando necessários, e curtos:** apenas o porquê de uma decisão, uma regra não óbvia ou uma armadilha. Nada de comentários que repetem o código, comentários decorativos ou código comentado. Docstrings de uma linha, só quando a função não for autoexplicativa.
- **Multiplataforma (Windows e Linux):** use `pathlib`, sem caminhos fixos.
- **Python 3.11+**, dependências mínimas em `requirements.txt` (e `requirements-dev.txt` para testes).
- **Sem IA dentro do app:** o app não chama API de IA; ele só exibe e aplica o que já foi gerado.
- **Idioma:** interface, README, resumos e questões em português do Brasil. No código, os conceitos do domínio usam nomes em português (`questao`, `material`, `topico`, `sessao`).
