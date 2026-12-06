"""Reportes de erro feitos no app. Uso pelo terminal (o /revisar usa estes comandos):

    python -m app.reportes listar [<slug>] [--todos]
    python -m app.reportes resolver <id> [<id> ...] [--nota "o que foi feito"]
"""

import argparse
import sys
from pathlib import Path

from sqlmodel import Session, col, select

from app.banco import CAMINHO_BANCO_PADRAO, Reporte, agora, criar_motor


def criar_reporte(sessao_banco: Session, questao_id: str, material_id: str, comentario: str) -> Reporte:
    reporte = Reporte(questao_id=questao_id, material_id=material_id, comentario=comentario.strip())
    sessao_banco.add(reporte)
    sessao_banco.commit()
    sessao_banco.refresh(reporte)
    return reporte


def listar_reportes(sessao_banco: Session, material_id: str | None = None, incluir_resolvidos: bool = False) -> list[Reporte]:
    consulta = select(Reporte).order_by(col(Reporte.id))
    if material_id is not None:
        consulta = consulta.where(Reporte.material_id == material_id)
    if not incluir_resolvidos:
        consulta = consulta.where(col(Reporte.resolvido).is_(False))
    return list(sessao_banco.exec(consulta))


def resolver_reporte(sessao_banco: Session, reporte_id: int, nota: str | None = None) -> Reporte | None:
    reporte = sessao_banco.get(Reporte, reporte_id)
    if reporte is None:
        return None
    if not reporte.resolvido:
        reporte.resolvido = True
        reporte.resolvido_em = agora()
        reporte.nota_resolucao = nota
        sessao_banco.add(reporte)
        sessao_banco.commit()
    return reporte


def _comando_listar(sessao_banco: Session, opcoes) -> int:
    reportes = listar_reportes(sessao_banco, opcoes.slug, incluir_resolvidos=opcoes.todos)
    escopo = f" de {opcoes.slug}" if opcoes.slug else ""
    if not reportes:
        print(f"Nenhum reporte{'' if opcoes.todos else ' pendente'}{escopo}.")
        return 0
    print(f"Reportes{'' if opcoes.todos else ' pendentes'}{escopo}: {len(reportes)}")
    for reporte in reportes:
        estado = f"resolvido em {reporte.resolvido_em:%Y-%m-%d}" if reporte.resolvido else "pendente"
        print(f"\n#{reporte.id}  questão {reporte.questao_id}  ({reporte.criado_em:%Y-%m-%d %H:%M}, {estado})")
        print(f"    Comentário: {reporte.comentario or '(sem comentário)'}")
        if reporte.nota_resolucao:
            print(f"    Resolução: {reporte.nota_resolucao}")
    return 0


def _comando_resolver(sessao_banco: Session, opcoes) -> int:
    codigo_saida = 0
    for reporte_id in opcoes.ids:
        reporte = sessao_banco.get(Reporte, reporte_id)
        if reporte is None:
            print(f"Reporte #{reporte_id} não encontrado.")
            codigo_saida = 1
        elif reporte.resolvido:
            print(f"Reporte #{reporte_id} já estava resolvido.")
        else:
            resolver_reporte(sessao_banco, reporte_id, opcoes.nota)
            print(f"Reporte #{reporte_id} marcado como resolvido.")
    return codigo_saida


def main(argumentos: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    analisador = argparse.ArgumentParser(prog="python -m app.reportes", description="Reportes de erro feitos no app.")
    analisador.add_argument("--banco", type=Path, default=CAMINHO_BANCO_PADRAO, help=argparse.SUPPRESS)
    subcomandos = analisador.add_subparsers(dest="comando", required=True)

    comando = subcomandos.add_parser("listar", help="lista os reportes pendentes")
    comando.add_argument("slug", nargs="?", help="só os reportes deste material")
    comando.add_argument("--todos", action="store_true", help="inclui os já resolvidos")
    comando.set_defaults(executar=_comando_listar)

    comando = subcomandos.add_parser("resolver", help="marca reportes como resolvidos")
    comando.add_argument("ids", nargs="+", type=int)
    comando.add_argument("--nota", help="o que foi feito (corrigida, removida ou estava certa)")
    comando.set_defaults(executar=_comando_resolver)

    opcoes = analisador.parse_args(argumentos)
    with Session(criar_motor(opcoes.banco)) as sessao_banco:
        return opcoes.executar(sessao_banco, opcoes)


if __name__ == "__main__":
    sys.exit(main())
