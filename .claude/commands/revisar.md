---
description: Reverifica o conteúdo de um material já processado e trata os erros reportados no app
argument-hint: <slug do material>
---

Revise o material `$ARGUMENTS`. A prioridade número 1 é o conteúdo estar **correto**.

Use o Python do ambiente virtual do projeto: `.venv/Scripts/python` no Windows ou `.venv/bin/python` no Linux (abaixo, `python`).

## 1. Localizar o material

- A pasta é `materiais/<slug>/` ou, para os exemplos, `exemplos/<slug>/`. Se `$ARGUMENTS` estiver vazio ou a pasta não existir, liste os materiais disponíveis e pergunte qual revisar.
- Rode `python -m validador <pasta>` e anote o resultado (ex.: material alterado depois da verificação, rodada reprovada).
- Descubra o número da próxima rodada: a maior `## Rodada N` do `verificacao.md` mais 1 (ou 1, se o arquivo não existir).

## 2. Erros reportados no app

1. Liste os reportes pendentes: `python -m app.reportes listar <slug>`.
2. Para **cada** reporte, abra a questão no `questoes.json`, leia as páginas de referência **no original** e decida. No PDF, leia o texto e a imagem de cada página, gerados com `python -m validador.ferramentas extrair <original>` e `python -m validador.ferramentas imagens <original>` (não abra o PDF direto na ferramenta Read); nos outros formatos, o `pagina-NNN.txt` da extração. As possibilidades:
   - **a questão está errada** (gabarito, alternativa, explicação ou versão corrigida): corrija mantendo o ID; se não houver como deixá-la inequívoca, remova-a (o ID não é reaproveitado);
   - **a questão é ambígua**: reescreva para ficar inequívoca ou remova;
   - **a questão está certa**: não mude nada e prepare uma explicação clara, com a página do original, para mostrar ao usuário.
3. Se a questão cobrava algo que o resumo não explica, ou se o reporte revelou um erro no resumo, corrija o resumo também.
4. Se uma remoção deixar um tópico de importância alta ou média sem questão, crie outra questão correta para ele ou preencha `motivo_sem_questao` com um motivo específico (o que é ambíguo e em quais páginas). Nunca rebaixe a importância do tópico.

Os reportes **só são marcados como resolvidos no fim** (passo 4), depois da verificação aprovada.

## 3. Verificação de conteúdo

1. Rode `python -m validador <pasta> --antes-da-verificacao` e corrija até passar.
2. Faça a verificação completa, sobre o **conteúdo inteiro**, exatamente como no **Passo 6 do `/estudar`** (`.claude/commands/estudar.md`): questões às cegas, subagente `verificador` sem o seu raciocínio, ciclo de correção com no máximo 3 rodadas com correções e rodada de confirmação, começando pelo número de rodada calculado no passo 1.
3. Rode `python -m validador <pasta>` e confirme `[OK]`.

## 4. Fechar os reportes

Marque cada reporte como resolvido, com uma nota curta do que foi feito:

`python -m app.reportes resolver <id> --nota "Gabarito corrigido: a correta é a alternativa sobre X (p. 4)."`

(ou "Questão removida: ...", ou "Questão estava correta: ...").

## 5. Relatório

Mostre ao usuário:
- para cada reporte: a questão, o que foi decidido (corrigida, removida ou estava certa) e **por quê**, com a página do original;
- outras correções feitas no resumo e nas questões;
- o resultado da verificação (rodadas, problemas encontrados e como foram corrigidos);
- questões removidas: o histórico delas continua no banco, mas o app passa a ignorá-las;
- lembrete: clicar em **Recarregar materiais** no app.
