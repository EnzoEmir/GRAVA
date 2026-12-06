from datetime import date, timedelta

from sqlmodel import Session

from app.banco import EstadoLeitner, agora

INTERVALO_DIAS_POR_CAIXA = {1: 1, 2: 2, 3: 4, 4: 8, 5: 16}
CAIXA_INICIAL = 1
CAIXA_MAXIMA = 5


def calcular_nova_caixa(caixa_atual: int | None, acertou: bool) -> int:
    if not acertou:
        return CAIXA_INICIAL
    return min((caixa_atual or CAIXA_INICIAL) + 1, CAIXA_MAXIMA)


def calcular_proxima_revisao(caixa: int, hoje: date) -> date:
    return hoje + timedelta(days=INTERVALO_DIAS_POR_CAIXA[caixa])


def questao_pendente(estado: EstadoLeitner | None, hoje: date) -> bool:
    """Nunca respondida ou com a revisão vencida até hoje."""
    return estado is None or estado.proxima_revisao <= hoje


def atualizar_estado_leitner(
    sessao_banco: Session, questao_id: str, material_id: str, acertou: bool, hoje: date
) -> EstadoLeitner:
    estado = sessao_banco.get(EstadoLeitner, questao_id)
    nova_caixa = calcular_nova_caixa(estado.caixa if estado else None, acertou)
    if estado is None:
        estado = EstadoLeitner(questao_id=questao_id, material_id=material_id, caixa=nova_caixa, proxima_revisao=hoje)
    estado.caixa = nova_caixa
    estado.proxima_revisao = calcular_proxima_revisao(nova_caixa, hoje)
    estado.atualizado_em = agora()
    sessao_banco.add(estado)
    return estado
