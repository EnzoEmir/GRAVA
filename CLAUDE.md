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

## Como o processamento funciona

1. O usuário coloca o documento em `entrada/` e roda `/estudar entrada/<arquivo>` (`.claude/commands/estudar.md`).
2. O documento é lido **inteiro**, página por página (no PDF, o texto e a imagem de cada página), e são gerados em `materiais/<slug>/`: `original.<ext>`, `cobertura.md` (uma linha por página + tópicos consolidados), `resumo.md` e `questoes.json`.
3. O validador confere o formato (`python -m validador materiais/<slug> --antes-da-verificacao`).
4. O subagente **`verificador`** (`.claude/agents/verificador.md`), sem acesso ao raciocínio de quem escreveu, responde às questões às cegas, confere o resumo afirmação por afirmação e cada questão contra o original, e grava uma rodada no `verificacao.md` (com os hashes SHA-256 do `questoes.json` e do `resumo.md`). Reprovou: corrige e verifica de novo o conteúdo inteiro (até 3 rodadas com correções, depois só remoções e uma rodada de confirmação).
5. Só com `APROVADO` o material está pronto. Se o `questoes.json` ou o `resumo.md` mudar depois, o validador e o app passam a recusar o material até rodar `/revisar <slug>` (`.claude/commands/revisar.md`), que também trata os erros reportados no app.

**Fonte da verdade:** questões e resumos ficam nos arquivos de `materiais/`; o banco `dados/progresso.db` guarda só o progresso.

**Processar um documento grande consome bastante contexto: processe um documento por conversa e use `/clear` entre um documento e outro.**

## Comandos úteis

Use o Python do `.venv` (`.venv/Scripts/python` no Windows, `.venv/bin/python` no Linux).

| Comando | Para quê |
|---|---|
| `python -m validador materiais/<slug>` / `--todos` | valida um material / todos (materiais/ e exemplos/) |
| `python -m validador <pasta> --antes-da-verificacao` | confere só o formato, antes da verificação |
| `python -m validador.ferramentas paginas <arquivo>` | total de páginas (TXT/MD/DOCX: blocos de 3000 caracteres) |
| `python -m validador.ferramentas extrair <arquivo>` | texto de cada página em `pagina-NNN.txt` + avisos |
| `python -m validador.ferramentas imagens <arquivo.pdf>` | imagem de cada página do PDF em `pagina-NNN.png` |
| `python -m validador.ferramentas questoes-cegas <pasta>` | questões sem gabarito para o verificador |
| `python -m validador.ferramentas modelo-rodada <pasta> --rodada N` | esqueleto de uma rodada do `verificacao.md`, com hashes |
| `python -m validador.ferramentas comparar-respostas <pasta> <respostas.json>` | compara as respostas às cegas com o gabarito |
| `python -m app.reportes listar [<slug>]` / `resolver <id> --nota "..."` | erros reportados no app |
| `python -m app` | inicia o app em `http://127.0.0.1:8765` |
| `python -m pytest` | testes (os E2E precisam de `playwright install chromium`) |

## Estrutura

- `validador/`: modelos Pydantic e validação dos materiais (também usados pelo app), ferramentas do pipeline.
- `app/`: backend FastAPI, banco SQLite (só progresso), reportes; `app/estatico/` é o frontend (HTML, CSS e JS puros, sem build e sem CDN).
- `exemplos/`: material fictício de demonstração, já processado e verificado.
- `entrada/`, `materiais/`, `dados/`: do usuário, fora do Git.
- `tests/`: pytest; `tests/fabrica_materiais.py` gera materiais sintéticos válidos.
