from pathlib import Path

PASTA_RAIZ = Path(__file__).resolve().parent.parent
PASTA_MATERIAIS = PASTA_RAIZ / "materiais"
PASTA_EXEMPLOS = PASTA_RAIZ / "exemplos"


def listar_pastas_de_materiais(pasta_base: Path) -> list[Path]:
    if not pasta_base.is_dir():
        return []
    return sorted(
        pasta for pasta in pasta_base.iterdir() if pasta.is_dir() and not pasta.name.startswith((".", "_"))
    )
