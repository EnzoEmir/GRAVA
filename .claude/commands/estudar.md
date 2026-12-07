---
description: Processa um documento (PDF, PPTX, DOCX, TXT ou MD) e gera cobertura, resumo, questões e verificação em materiais/<slug>/
argument-hint: <caminho do documento, ex.: entrada/aula-01.pdf>
---

Processe o documento `$ARGUMENTS` seguindo **exatamente** os passos abaixo. A prioridade número 1 é o conteúdo estar **correto**: um resumo com erro ou um gabarito errado ensina errado.

Use o Python do ambiente virtual do projeto: `.venv/Scripts/python` no Windows ou `.venv/bin/python` no Linux (abaixo, `python`). Se o `.venv` não existir, peça para o usuário rodar o `iniciar` uma vez, ou crie com `python -m venv .venv` e instale o `requirements.txt`.

Se `$ARGUMENTS` estiver vazio ou o arquivo não existir, liste o que há em `entrada/` e pergunte qual processar.

## Passo 1: preparação

1. Formatos aceitos: `.pdf` (principal), `.pptx`, `.docx`, `.txt`, `.md`. Outro formato: pare e explique.
2. Escolha um **slug** curto e descritivo a partir do título do documento: minúsculas, sem acentos, palavras separadas por hífen (ex.: `introducao-redes`).
3. Se `materiais/<slug>/` já existir, **pare e pergunte** ao usuário: sobrescrever, usar outro slug ou cancelar.
4. Crie `materiais/<slug>/` e copie o documento para `materiais/<slug>/original.<ext>` (extensão em minúsculas).
5. Descubra o total de páginas: `python -m validador.ferramentas paginas materiais/<slug>/original.<ext>`. Em TXT, MD e DOCX, uma "página" é um bloco de até 3000 caracteres; use sempre essa contagem.
6. Rode `python -m validador.ferramentas extrair materiais/<slug>/original.<ext>` e anote a pasta de saída e os avisos:
   - páginas com pouco ou nenhum texto: podem ser escaneadas ou só figuras, e a imagem delas é a fonte principal;
   - PPTX/DOCX com imagens, gráficos ou diagramas que a extração não captura: **avise o usuário** e sugira exportar para PDF; pergunte se deve continuar assim mesmo.
7. Se for PDF, gere a imagem de cada página: `python -m validador.ferramentas imagens materiais/<slug>/original.pdf` (grava `pagina-NNN.png` numa pasta temporária, na mesma numeração da extração e do `cobertura.md`).

## Passo 2: leitura completa e `cobertura.md`

1. Leia o documento **inteiro, página por página**. Não pule páginas e não leia por amostragem.
   - **PDF:** para cada página, leia o `pagina-NNN.txt` da extração **e** abra o `pagina-NNN.png` com a ferramenta Read. Olhe a imagem de **todas** as páginas: só vendo a página dá para saber se há tabela, diagrama, gráfico, figura ou fórmula que o texto extraído perdeu ou embaralhou. Não abra o PDF direto na ferramenta Read. Se as letras de uma imagem ficarem pequenas demais, gere de novo com `--dpi 200`.
   - **PPTX, DOCX, TXT e MD:** leia os arquivos `pagina-NNN.txt` da extração.
2. Considere o conteúdo visual (tabelas, diagramas, gráficos, figuras), não só o texto.
3. Em documentos longos, leia em blocos de cerca de 10 páginas e já escreva as linhas do `cobertura.md` de cada bloco antes de seguir, para não depender da memória da conversa.
4. Escreva `materiais/<slug>/cobertura.md` neste formato (o validador lê estas duas tabelas):

```markdown
# Cobertura: <título do documento>

| Página | Tópicos/conceitos presentes | Importância |
|---|---|---|
| 1 | Capa | sem conteúdo |
| 2 | Definição de X; exemplos de X | alta |
| ... | ... | ... |

## Tópicos consolidados

| ID | Tópico | Páginas | Importância |
|---|---|---|---|
| t01 | Nome do tópico | 2, 3 | alta |
| t02 | Outro tópico | 4–6 | media |
```

   - **Exatamente uma linha por página**, de 1 até o total. Páginas sem conteúdo de estudo (capa, sumário, agradecimento, referências) entram como `sem conteúdo`.
   - Importância de página: `alta`, `média`, `baixa` ou `sem conteúdo`. Importância de tópico: `alta`, `media` ou `baixa`.
   - Os tópicos consolidados têm IDs `t01`, `t02`... e precisam ser **os mesmos, com a mesma importância**, que os do `questoes.json`.

## Passo 3: `resumo.md`

- Sempre em **português do Brasil**, mesmo que o original seja em outra língua. Na primeira vez que um termo técnico vindo do inglês aparecer, mostre o original entre parênteses: "revisão sistemática (*systematic review*)".
- **Completo:** todo tópico de importância alta ou média aparece. Tópicos de importância baixa podem ser agrupados de forma breve. O tamanho é consequência do conteúdo: **não corte para ficar curto**.
- **Linguagem simples**, para quem está aprendendo agora: explique o conceito, dê um exemplo, use analogia quando ajudar, explique o porquê, não só o quê.
- **Fiel ao original:** não invente informação. Explicações didáticas próprias (analogias, exemplos) não podem contradizer o original. Não apresente exemplo seu como se fosse do documento.
- Estrutura com `##` e `###` seguindo os tópicos. O título da seção de cada tópico termina com o ID dele como âncora, para o app ligar questões e estatísticas à seção: `## Modelo OSI {#t01}`. Em cada seção, cite as páginas de origem de forma discreta: `*(pp. 4–7)*` ou `*(p. 3)*`.
- Se o documento for ambíguo, contraditório ou ilegível num ponto, **não escolha uma interpretação em silêncio**: indique no resumo com `> **Atenção:** o documento ... (pp. X e Y).`
- No final, as seções `## Glossário` (termos importantes) e `## Pontos-chave para revisar` (os itens mais importantes, em lista).

## Passo 4: `questoes.json`

Formato: veja os modelos em `validador/modelos.py` e o exemplo em `exemplos/material-exemplo/questoes.json`. Campos de `material`: `id` (= slug), `titulo`, `arquivo_original` (`original.<ext>`), `idioma_original` (ex.: `pt`, `en`), `total_paginas`, `processado_em` (data de hoje, `AAAA-MM-DD`).

**Quantidade:** não há número fixo; é proporcional ao conteúdo importante.
- Tópico de importância **alta**: várias questões, cobrindo os diferentes aspectos dele.
- Tópico de importância **média**: pelo menos uma questão.
- Tópico de importância **baixa**: pode ficar sem questão. **Não pergunte sobre coisa inútil** (nome de autor na capa, data do slide, número de página).
- A única exceção para alta/média sem questão é `motivo_sem_questao` (Passo 6).

**Tipos:** referência de cerca de **70% múltipla escolha e 30% verdadeiro ou falso**, ajustando ao conteúdo. V ou F é bom para definições, afirmações diretas e confusões comuns; múltipla escolha, para comparar conceitos parecidos, aplicar um conceito a uma situação e relações de causa e efeito.

**Todas as questões:**
- em português do Brasil, ligadas a um `topico_id` e às `paginas_referencia` de origem;
- testam **entendimento**, não decoreba de frase literal: prefira situações, exemplos e aplicações;
- a resposta é defensável com base no original, sem ambiguidade e sem depender de opinião;
- sem duplicatas e sem uma questão que entregue a resposta de outra;
- respondíveis por quem estudou o resumo (se não forem, complete o resumo).

**Múltipla escolha:** exatamente **4 alternativas** (`a`, `b`, `c`, `d`), exatamente **1 correta**. **Varie a posição da correta** entre `a`, `b`, `c` e `d`. Distratores plausíveis (erros de quem estudou pela metade), nunca absurdos. **Proibido** "todas as anteriores", "nenhuma das anteriores", "A e B estão corretas" ou qualquer alternativa que dependa das outras: o app embaralha as alternativas. **Toda alternativa tem `explicacao`**: na errada, por que está errada (qual o erro de raciocínio ou de conceito) e, quando fizer sentido, qual seria o certo; na correta, por que está correta.

**Verdadeiro ou falso:** uma afirmação inteiramente verdadeira ou inteiramente falsa, com `explicacao`. Se for falsa, inclua a `versao_corrigida`.

**IDs:** `<slug>-q001`, `<slug>-q002`... Em correções, **mantenha o ID** da questão corrigida; questão removida não tem o ID reaproveitado; questão nova recebe o próximo número livre. O histórico do usuário no app fica ligado ao ID.

## Passo 5: validação de formato

Rode `python -m validador materiais/<slug> --antes-da-verificacao`. Se falhar, corrija os arquivos e rode de novo até passar. **Nunca diga que terminou com o validador falhando.**

## Passo 6: verificação de conteúdo (obrigatória)

O validador só confere o formato. A verificação confere se o conteúdo está certo em relação ao original e é feita pelo **subagente `verificador`** (`.claude/agents/verificador.md`), que não recebe o seu raciocínio.

Para cada rodada N (começando em 1):

1. Gere as questões sem gabarito: `python -m validador.ferramentas questoes-cegas materiais/<slug>` (mostra o caminho do arquivo gerado, na pasta temporária do sistema).
2. Chame o subagente `verificador` passando **só**: a pasta `materiais/<slug>`, o número da rodada N, o caminho das questões às cegas e o caminho onde ele deve gravar as respostas às cegas (na mesma pasta temporária, ex.: `<slug>-respostas-cegas-rodada-N.json`). **Não** envie suas notas, seu raciocínio nem resumos do que você fez.
3. O verificador grava a rodada no `verificacao.md` e devolve o status.
4. Se **APROVADO**, siga para o Passo 7.
5. Se **REPROVADO**, corrija **cada** problema apontado (ou, se discordar de um apontamento, confira de novo no original e só mantenha o conteúdo se tiver certeza, registrando o porquê para o relatório final). Rode o Passo 5 de novo e faça uma **nova rodada sobre o conteúdo inteiro**, não só nos trechos corrigidos, porque uma correção pode introduzir outro erro.

**Limite:** no máximo **3 rodadas com correções**. Se a 3ª ainda reprovar:
- **remova** as questões com problema e marque no resumo, com `> **Atenção:** ...`, os trechos em dúvida (ou remova o trecho se for inventado);
- se algum tópico de importância alta ou média ficar sem questão, preencha `motivo_sem_questao` dele com um motivo **específico** (o que é ambíguo, ilegível ou contraditório e em quais páginas, ex.: "o documento define o termo de formas diferentes nas pp. 12 e 15"). Nunca algo genérico como "não foi possível". **Nunca rebaixe a importância de um tópico para passar no validador**; o tópico continua no resumo, com a ambiguidade indicada;
- rode uma **rodada de confirmação**, sem novas correções de conteúdo. Se ela apontar algo novo, só remova ou marque (nunca reescreva) e confirme de novo, até APROVADO.

**Nunca entregue como certo algo que não foi confirmado.** Quando não for possível ter certeza (página ilegível, documento ambíguo ou contraditório), não crie questão sobre aquele ponto.

## Passo 7: validação final e relatório

1. Rode `python -m validador materiais/<slug>` (agora **com** a verificação) e confirme `[OK]`.
2. Mostre ao usuário:
   - slug e número de páginas lidas (deve bater com o total);
   - número de tópicos, por importância;
   - número de questões (múltipla escolha / V ou F) e por tópico;
   - tópicos sem questão e por quê, destacando os de importância alta/média com `motivo_sem_questao`;
   - **resultado da verificação**: quantas afirmações do resumo e quantas questões foram conferidas, os erros encontrados, como cada um foi corrigido e quantas rodadas foram necessárias;
   - o que não pôde ser verificado com certeza e partes do documento mal lidas (imagem ilegível, página corrompida etc.);
   - lembrete: clicar em **Recarregar materiais** no app para ver o material novo.
