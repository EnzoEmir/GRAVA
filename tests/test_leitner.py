from datetime import date

import pytest
from sqlmodel import Session

from app.banco import EstadoLeitner, criar_motor
from app.leitner import (
    atualizar_estado_leitner,
    calcular_nova_caixa,
    calcular_proxima_revisao,
    questao_pendente,
)

HOJE = date(2026, 3, 10)


@pytest.mark.parametrize(
    ("caixa_atual", "acertou", "caixa_esperada"),
    [
        (None, True, 2),
        (None, False, 1),
        (1, True, 2),
        (3, True, 4),
        (4, True, 5),
        (5, True, 5),
        (5, False, 1),
        (3, False, 1),
    ],
)
def test_nova_caixa(caixa_atual, acertou, caixa_esperada):
    assert calcular_nova_caixa(caixa_atual, acertou) == caixa_esperada


@pytest.mark.parametrize(("caixa", "dias"), [(1, 1), (2, 2), (3, 4), (4, 8), (5, 16)])
def test_intervalos_de_revisao(caixa, dias):
    assert (calcular_proxima_revisao(caixa, HOJE) - HOJE).days == dias


def test_questao_pendente():
    assert questao_pendente(None, HOJE)
    assert questao_pendente(EstadoLeitner(questao_id="x", material_id="m", caixa=2, proxima_revisao=date(2026, 3, 9)), HOJE)
    assert questao_pendente(EstadoLeitner(questao_id="x", material_id="m", caixa=2, proxima_revisao=HOJE), HOJE)
    assert not questao_pendente(EstadoLeitner(questao_id="x", material_id="m", caixa=2, proxima_revisao=date(2026, 3, 11)), HOJE)


def test_atualizar_estado_sobe_ate_a_caixa_cinco_e_volta_para_um(tmp_path):
    motor = criar_motor(tmp_path / "progresso.db")
    with Session(motor) as sessao_banco:
        for caixa_esperada in (2, 3, 4, 5, 5):
            estado = atualizar_estado_leitner(sessao_banco, "m-q001", "m", True, HOJE)
            sessao_banco.commit()
            assert estado.caixa == caixa_esperada
        assert estado.proxima_revisao == date(2026, 3, 26)

        estado = atualizar_estado_leitner(sessao_banco, "m-q001", "m", False, HOJE)
        sessao_banco.commit()
        assert estado.caixa == 1
        assert estado.proxima_revisao == date(2026, 3, 11)
