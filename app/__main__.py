import argparse
import threading
import webbrowser

import uvicorn

from app.principal import criar_app

# Só a própria máquina acessa o app: o progresso é pessoal e não há autenticação.
ENDERECO = "127.0.0.1"
PORTA_PADRAO = 8765


def main() -> None:
    analisador = argparse.ArgumentParser(prog="python -m app", description="Inicia o app de estudo do GRAVA.")
    analisador.add_argument("--porta", type=int, default=PORTA_PADRAO)
    analisador.add_argument("--sem-navegador", action="store_true", help="não abre o navegador ao iniciar")
    opcoes = analisador.parse_args()

    url = f"http://{ENDERECO}:{opcoes.porta}"
    app = criar_app()
    if not opcoes.sem_navegador:
        threading.Timer(1.5, webbrowser.open, args=(url,)).start()
    print(f"GRAVA rodando em {url}  (Ctrl+C para encerrar)", flush=True)
    uvicorn.run(app, host=ENDERECO, port=opcoes.porta, log_level="warning")


if __name__ == "__main__":
    main()
