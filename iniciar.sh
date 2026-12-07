#!/usr/bin/env bash
# Inicia o GRAVA no Linux (e no macOS): cria o ambiente virtual e instala as dependências na primeira vez.
# Opções são repassadas ao app, ex.: bash iniciar.sh --porta 8080 --sem-navegador
set -euo pipefail
cd "$(dirname "$0")"

PYTHON_VENV=".venv/bin/python"
MARCADOR_DEPENDENCIAS=".venv/requisitos-instalados.txt"
VERIFICAR_VERSAO='import sys; sys.exit(sys.version_info < (3, 11))'

encontrar_python() {
    for candidato in python3.14 python3.13 python3.12 python3.11 python3 python; do
        if command -v "$candidato" >/dev/null 2>&1 && "$candidato" -c "$VERIFICAR_VERSAO" 2>/dev/null; then
            echo "$candidato"
            return 0
        fi
    done
    return 1
}

if [ ! -x "$PYTHON_VENV" ]; then
    if ! python_base="$(encontrar_python)"; then
        echo "Python 3.11 ou mais novo não encontrado. Instale pelo gerenciador de pacotes da sua distribuição." >&2
        exit 1
    fi
    echo "Criando o ambiente virtual em .venv..."
    if ! "$python_base" -m venv .venv; then
        # O venv pode falhar no meio (ex.: sem ensurepip) e deixar uma pasta incompleta.
        rm -rf .venv
        echo "Não foi possível criar o ambiente virtual. No Debian/Ubuntu, instale o pacote python3-venv" >&2
        echo "da sua versão do Python (ex.: sudo apt install python3-venv) e rode este script de novo." >&2
        exit 1
    fi
fi

if ! "$PYTHON_VENV" -c "$VERIFICAR_VERSAO"; then
    echo "O ambiente .venv usa um Python anterior ao 3.11. Apague a pasta .venv e rode este script de novo." >&2
    exit 1
fi
if ! "$PYTHON_VENV" -m pip --version >/dev/null 2>&1; then
    echo "O ambiente .venv está incompleto (sem pip). Apague a pasta .venv e rode este script de novo." >&2
    exit 1
fi

# Reinstala só quando o requirements.txt mudou desde a última instalação.
if ! cmp -s requirements.txt "$MARCADOR_DEPENDENCIAS"; then
    echo "Instalando as dependências (só na primeira vez ou quando o requirements.txt mudar)..."
    "$PYTHON_VENV" -m pip install --upgrade pip >/dev/null
    "$PYTHON_VENV" -m pip install -r requirements.txt
    cp requirements.txt "$MARCADOR_DEPENDENCIAS"
fi

exec "$PYTHON_VENV" -m app "$@"
