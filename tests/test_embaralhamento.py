import random
from collections import Counter

from app.embaralhamento import embaralhar


def test_nao_perde_nem_duplica_itens():
    itens = list(range(25))
    for _ in range(500):
        embaralhado = embaralhar(itens)
        assert sorted(embaralhado) == itens
        assert len(embaralhado) == len(itens)


def test_nao_altera_a_lista_original():
    itens = ["a", "b", "c", "d"]
    embaralhar(itens)
    assert itens == ["a", "b", "c", "d"]


def test_ordem_muda_entre_execucoes():
    ordens = {tuple(embaralhar(range(10))) for _ in range(200)}
    assert len(ordens) > 190


def test_cada_item_aparece_em_todas_as_posicoes():
    contagem_por_posicao = [Counter() for _ in range(4)]
    for _ in range(4000):
        for posicao, item in enumerate(embaralhar("abcd")):
            contagem_por_posicao[posicao][item] += 1
    for contagem in contagem_por_posicao:
        assert set(contagem) == set("abcd")
        assert all(700 < total < 1300 for total in contagem.values())


def test_distribuicao_das_permutacoes_e_uniforme():
    gerador = random.Random(1234)
    total_execucoes = 60000
    contagem = Counter(tuple(embaralhar("abc", gerador)) for _ in range(total_execucoes))
    assert len(contagem) == 6
    esperado = total_execucoes / 6
    qui_quadrado = sum((observado - esperado) ** 2 / esperado for observado in contagem.values())
    # Valor crítico do qui-quadrado com 5 graus de liberdade a 0,1%: 20,5.
    assert qui_quadrado < 20.5


def test_listas_vazia_e_unitaria():
    assert embaralhar([]) == []
    assert embaralhar(["único"]) == ["único"]
