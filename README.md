# GRAVA: Gera Resumos, Avalia e Verifica o Aprendizado

O GRAVA transforma PDFs, slides e textos de qualquer matéria em **resumos completos** e **questões para praticar**. As questões são aplicadas num app local, que guarda o seu progresso para você revisar ao longo dos dias. O nome também lembra "gravar na memória".

A prioridade do projeto é o **conteúdo correto**: um resumo com erro ou uma questão com gabarito errado ensina errado. Por isso todo material passa por uma verificação independente antes de chegar ao app.

## Como funciona

O projeto tem duas partes independentes.

**1. Processamento dos documentos, feito pelo Claude Code.** Você coloca um documento em `entrada/` e roda o comando `/estudar` no Claude Code. Ele lê o documento inteiro, página por página (olhando como imagem as páginas com tabelas, diagramas e slides), e gera em `materiais/<nome-do-material>/`:

| Arquivo | O que é |
|---|---|
| `original.<ext>` | cópia do documento |
| `cobertura.md` | o que existe em cada página e a lista de tópicos, com a importância de cada um |
| `resumo.md` | resumo completo, em linguagem simples, com glossário e pontos-chave |
| `questoes.json` | questões de múltipla escolha e de verdadeiro ou falso, com explicação de cada alternativa |
| `verificacao.md` | relatório da verificação de conteúdo |

Depois de gerar, o Claude Code:

1. roda o **validador**, que confere o formato (alternativas, gabarito, tópicos, páginas, cobertura de todos os tópicos importantes);
2. chama o **verificador**, um subagente que não vê o raciocínio de quem escreveu. Ele responde às questões às cegas, confere o resumo afirmação por afirmação e cada questão contra o documento original;
3. se o verificador reprovar, corrige e verifica de novo o conteúdo inteiro. O material só fica pronto com o status `APROVADO`.

Se o `questoes.json` ou o `resumo.md` for alterado depois da verificação, o app deixa de carregar o material até ele ser verificado de novo com `/revisar`.

**2. App web local de estudo.** Um servidor em Python (FastAPI + SQLite) que roda só no seu computador, em `http://127.0.0.1:8765`. Ele não usa nenhuma IA nem chave de API: só exibe e aplica o que já foi gerado. Nele você:

- lê os resumos, com sumário e links para cada tópico;
- monta sessões escolhendo os materiais, o tipo de questão e a quantidade, com questões e alternativas em ordem aleatória a cada sessão;
- vê a correção na hora, com a explicação de **todas** as alternativas, e no fim pode refazer só as que errou;
- acompanha estatísticas por material, por tópico e por dia;
- pode usar a repetição espaçada (Leitner) em "Opções avançadas";
- reporta uma questão que pareça errada.

Os resumos e as questões ficam nos arquivos de `materiais/`. O banco `dados/progresso.db` guarda só o seu progresso (respostas, estatísticas, reportes e estado da repetição espaçada).

## Requisitos

- **Python 3.11 ou mais novo.** É o único requisito para usar o app.
- **[Claude Code](https://code.claude.com/docs/pt/overview)**, para processar documentos novos (por exemplo, a extensão do Claude Code no VS Code). Sem ele, o app funciona normalmente com os materiais já processados e com o material de exemplo.
- **Poppler** (programa `pdftoppm`), só para processar **PDFs com mais de 10 páginas**. É o que permite ao Claude Code ver essas páginas como imagem. Veja [como instalar](#pdfs-com-mais-de-10-páginas-poppler).

## Instalação e execução

Baixe o projeto (botão **Code → Download ZIP** no GitHub, ou `git clone`). Os scripts `iniciar` criam o ambiente virtual `.venv` e instalam as dependências na primeira vez. Nas vezes seguintes, só reinstalam se o `requirements.txt` mudar. Depois iniciam o app e abrem o navegador.

### Windows

1. Instale o Python 3.11+ pelo [python.org](https://www.python.org/downloads/) (marque **Add python.exe to PATH**) ou pela Microsoft Store.
2. Dê dois cliques em `iniciar.bat`, ou rode no terminal, dentro da pasta do projeto:

   ```powershell
   .\iniciar.bat
   ```

### Linux

1. Instale o Python 3.11+ e o módulo de ambientes virtuais. No Debian e no Ubuntu, por exemplo:

   ```bash
   sudo apt install python3 python3-venv
   ```

   (Se o seu Python tiver um número de versão no nome, instale o pacote correspondente, ex.: `python3.12-venv`. O script avisa se faltar.)
2. Na pasta do projeto:

   ```bash
   bash iniciar.sh
   ```

### Opções

Os dois scripts repassam opções para o app:

| Opção | Para quê |
|---|---|
| `--porta 8080` | usa outra porta (o padrão é 8765) |
| `--sem-navegador` | não abre o navegador ao iniciar |

Exemplo: `bash iniciar.sh --porta 8080 --sem-navegador`. Para encerrar o app, use `Ctrl+C` no terminal.

Se preferir fazer à mão: crie um ambiente virtual, instale o `requirements.txt` e rode `python -m app`.

O app escuta apenas em `127.0.0.1`, ou seja, só o próprio computador acessa. O banco `dados/progresso.db` é criado automaticamente na primeira execução.

### Atalho na área de trabalho

Para abrir o GRAVA por um ícone, crie o atalho uma vez:

- **Windows:** dê dois cliques em `criar-atalho.bat`. Aparece o ícone **GRAVA** na área de trabalho.
- **Linux:** rode `bash criar-atalho.sh`. O GRAVA aparece no menu de aplicativos e, se existir, na área de trabalho. Em alguns ambientes, como o GNOME, pode ser preciso clicar com o botão direito no ícone e escolher **Permitir executar**.

O atalho abre uma janela de terminal junto com o navegador. Deixe essa janela aberta enquanto estuda: fechá-la encerra o app. Se mover a pasta do projeto, rode o script de novo para atualizar o atalho.

## Como processar um documento com o `/estudar`

1. Abra a pasta do projeto no VS Code com a extensão do Claude Code instalada (ou rode `claude` no terminal, dentro da pasta).
2. Rode o `iniciar` pelo menos uma vez, para criar o `.venv` que o `/estudar` usa.
3. Coloque o documento em `entrada/`. Formatos aceitos: **PDF** (o principal), PPTX, DOCX, TXT e MD.
4. No chat do Claude Code, digite:

   ```
   /estudar entrada/nome-do-arquivo.pdf
   ```

5. Espere terminar. O Claude Code mostra um relatório: páginas lidas, tópicos, questões, o resultado da verificação e o que não pôde ser confirmado.
6. No app, clique em **Recarregar materiais**. Não é preciso reiniciar o servidor.

Dicas:

- **Um documento por conversa.** Processar um documento grande consome bastante contexto. Use `/clear` antes de processar o próximo.
- Em PPTX e DOCX, imagens, gráficos e diagramas não entram na extração de texto. O `/estudar` avisa quando encontra esses elementos e sugere exportar o arquivo para PDF, que é lido também como imagem.
- Em TXT, MD e DOCX, uma "página" é um bloco de até 3000 caracteres. É essa a numeração usada nas referências de página.
- Quando o documento é ambíguo, contraditório ou ilegível num ponto, o resumo marca o trecho com **Atenção** e não cria questão sobre ele.

### PDFs com mais de 10 páginas (poppler)

O Claude Code só consegue ver como imagem as páginas de um PDF com mais de 10 páginas se o programa `pdftoppm`, do pacote **poppler**, estiver instalado. Sem ele, o `/estudar` para e avisa, em vez de ler só o texto e perder tabelas e diagramas.

- **Linux:** `sudo apt install poppler-utils` (Debian e Ubuntu) ou `sudo dnf install poppler-utils` (Fedora).
- **Windows:** baixe a versão mais recente em [poppler-windows](https://github.com/oschwartz10612/poppler-windows/releases), extraia e adicione a pasta `Library\bin` ao `PATH`. Depois, abra o VS Code de novo.

Para conferir, rode `pdftoppm -v` num terminal novo.

## Usando o app

- **Materiais:** a lista dos materiais carregados, com o percentual de acerto e a data do último estudo. Daqui você pode ler o resumo ou estudar. A opção **Mostrar materiais de exemplo** exibe ou oculta o exemplo que vem com o projeto. Materiais com problema (por exemplo, alterados depois da verificação) aparecem numa seção separada, com os erros.
- **Estudar:** escolha os materiais, o tipo de questão (múltipla escolha, verdadeiro ou falso ou ambos) e a quantidade (todas ou um número sorteado). O modo padrão é **aleatório**. Em **Opções avançadas** fica a **repetição espaçada (Leitner)**: entram só as questões com revisão vencida e as que você nunca respondeu. Cada acerto adia a próxima revisão (1, 2, 4, 8 e 16 dias) e cada erro volta para 1 dia.
- **Sessão:** a explicação só aparece depois que você responde. **Atalhos:** teclas **1 a 4** escolhem a alternativa, **V** e **F** respondem verdadeiro ou falso e **Enter** vai para a próxima. O link **Ver no resumo** abre a seção do tópico da questão.
- **Fim da sessão:** acertos, erros, aproveitamento, a correção das questões erradas e o botão **Refazer só as que errei**.
- **Estatísticas:** acerto por material, os tópicos onde você mais erra (com link para o resumo), as questões mais erradas, a evolução por dia e os reportes pendentes. Também é possível zerar o histórico, de um material ou de todos.
- **Tema claro e escuro:** botão no topo. A escolha fica salva.

## A verificação não é perfeita: reporte os erros

Todo material passa pelo validador e pela verificação independente, mas **nenhuma verificação é perfeita**. Se uma questão parecer errada ou ambígua:

1. clique em **Reportar erro nesta questão** (durante a sessão ou no fim dela) e, se quiser, escreva o que parece errado. O reporte aparece em **Estatísticas**;
2. no Claude Code, rode `/revisar <nome-do-material>`. O comando confere cada questão reportada contra o original, corrige ou remove as que estão de fato erradas, explica as que estavam certas, verifica de novo o material inteiro e marca os reportes como resolvidos.

O `/revisar` também serve para verificar de novo um material alterado à mão.

Para ver os reportes no terminal: `python -m app.reportes listar` (use o Python do `.venv`).

## Levar os materiais para outro computador

- **Questões e resumos:** copie a pasta `materiais/` para o projeto no outro computador.
- **Progresso (opcional):** copie também a pasta `dados/`, com o app fechado nos dois computadores.

As pastas `entrada/`, `materiais/` e `dados/` ficam fora do Git: os documentos podem ter direitos autorais e o progresso é pessoal.

## Testes

```bash
# Windows: .venv\Scripts\python   |   Linux: .venv/bin/python
python -m pip install -r requirements-dev.txt
python -m playwright install chromium   # só para os testes no navegador (download de ~150 MB)
python -m pytest
```

- `python -m pytest -m "not e2e"` roda tudo menos os testes no navegador, sem precisar do Chromium.
- Os testes de ponta a ponta (`tests/test_e2e_interface.py`) sobem o app num servidor temporário e usam o Chromium pelo Playwright. Eles não tocam nos seus `materiais/` nem no seu `dados/`.

Para validar os materiais: `python -m validador --todos` (ou `python -m validador materiais/<nome>`).

## Estrutura de pastas

```
├── .claude/
│   ├── agents/verificador.md   instruções do verificador independente
│   ├── commands/estudar.md     o comando /estudar
│   ├── commands/revisar.md     o comando /revisar
│   └── settings.json           configuração do Claude Code para o projeto
├── app/                        backend FastAPI, banco SQLite (só progresso) e reportes
│   └── estatico/               frontend em HTML, CSS e JavaScript puros (sem build e sem CDN)
├── validador/                  modelos Pydantic, validação dos materiais e ferramentas do /estudar
├── exemplos/material-exemplo/  material fictício já processado e verificado
├── entrada/                    seus documentos novos (fora do Git)
├── materiais/                  seus materiais processados (fora do Git)
├── dados/                      progresso.db, criado automaticamente (fora do Git)
├── tests/                      testes com pytest e Playwright
├── CLAUDE.md                   regras do projeto para o Claude Code
├── criar-atalho.bat            cria o atalho na área de trabalho no Windows
├── criar-atalho.sh             cria o atalho no menu e na área de trabalho no Linux
├── iniciar.bat                 inicia o app no Windows
├── iniciar.sh                  inicia o app no Linux
├── requirements.txt            dependências do app
└── requirements-dev.txt        dependências dos testes
```

## Licença

Projeto licenciado sob a licença MIT. Veja o arquivo [LICENSE](LICENSE).
