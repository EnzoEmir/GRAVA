import random
from collections.abc import Sequence
from typing import TypeVar

Item = TypeVar("Item")

_gerador_padrao = random.SystemRandom()


def embaralhar(itens: Sequence[Item], gerador: random.Random | None = None) -> list[Item]:
    """Fisher–Yates: devolve uma cópia embaralhada em que todas as ordens são igualmente prováveis."""
    gerador = gerador or _gerador_padrao
    copia = list(itens)
    for indice in range(len(copia) - 1, 0, -1):
        indice_sorteado = gerador.randint(0, indice)
        copia[indice], copia[indice_sorteado] = copia[indice_sorteado], copia[indice]
    return copia
