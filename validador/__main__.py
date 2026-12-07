import argparse
import sys
from pathlib import Path

from validador import caminhos
from validador.material import validar_material


def main(argumentos: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    analisador = argparse.ArgumentParser(
        prog="python -m validador", description="Valida materiais de estudo gerados pelo /estudar."
    )
    analisador.add_argument("pastas", nargs="*", type=Path, help="pastas de materiais, ex.: materiais/introducao-redes")
    analisador.add_argument("--todos", action="store_true", help="valida tudo em materiais/ e exemplos/")
    analisador.add_argument(
        "--antes-da-verificacao",
        action="store_true",
        help="confere só o formato, sem exigir o verificacao.md (usado pelo /estudar antes de verificar)",
    )
    opcoes = analisador.parse_args(argumentos)

    pastas = list(opcoes.pastas)
    if opcoes.todos:
        pastas += caminhos.listar_pastas_de_materiais(caminhos.PASTA_MATERIAIS)
        pastas += caminhos.listar_pastas_de_materiais(caminhos.PASTA_EXEMPLOS)
    if not pastas:
        if opcoes.todos:
            print("Nenhum material encontrado em materiais/ nem em exemplos/.")
            return 0
        analisador.error("informe a pasta de um material ou use --todos")

    total_invalidos = 0
    for pasta in pastas:
        _, resultado = validar_material(pasta, exigir_verificacao=not opcoes.antes_da_verificacao)
        if resultado.valido:
            print(f"[OK] {pasta.name}")
        else:
            total_invalidos += 1
            print(f"[ERRO] {pasta.name}")
            for erro in resultado.erros:
                print(f"    - {erro}")
        for aviso in resultado.avisos:
            print(f"    [AVISO] {aviso}")

    print(f"\n{len(pastas) - total_invalidos} de {len(pastas)} material(is) válido(s).")
    if opcoes.antes_da_verificacao:
        print("Atenção: a verificação de conteúdo (verificacao.md) não foi conferida nesta execução.")
    return 1 if total_invalidos else 0


if __name__ == "__main__":
    sys.exit(main())
