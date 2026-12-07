from pathlib import Path

from validador.cobertura import validar_cobertura
from validador.modelos import ArquivoQuestoes
from validador.paginas import FormatoNaoSuportado, contar_paginas
from validador.questoes import validar_arquivo_questoes
from validador.resultado import ResultadoValidacao
from validador.resumo import validar_resumo
from validador.verificacao import validar_verificacao


def validar_material(
    pasta_material: Path, exigir_verificacao: bool = True
) -> tuple[ArquivoQuestoes | None, ResultadoValidacao]:
    """Valida a pasta inteira de um material; devolve o conteúdo carregado só se não houver erros."""
    resultado = ResultadoValidacao()
    if not pasta_material.is_dir():
        resultado.erros.append(f"A pasta {pasta_material} não existe.")
        return None, resultado

    arquivo_questoes, resultado_questoes = validar_arquivo_questoes(pasta_material / "questoes.json", pasta_material.name)
    resultado.incorporar(resultado_questoes)
    resultado.incorporar(validar_resumo(pasta_material / "resumo.md"))

    if arquivo_questoes is not None:
        material = arquivo_questoes.material
        resultado.incorporar(_verificar_arquivo_original(pasta_material, material.arquivo_original, material.total_paginas))
        resultado.incorporar(
            validar_cobertura(pasta_material / "cobertura.md", material.total_paginas, arquivo_questoes.topicos)
        )
        if exigir_verificacao:
            resultado.incorporar(
                validar_verificacao(pasta_material, [questao.id for questao in arquivo_questoes.questoes])
            )

    return (arquivo_questoes if resultado.valido else None), resultado


def _verificar_arquivo_original(pasta_material: Path, nome_arquivo: str, total_paginas: int) -> ResultadoValidacao:
    resultado = ResultadoValidacao()
    if Path(nome_arquivo).name != nome_arquivo:
        resultado.erros.append(f"material.arquivo_original deve ser só o nome do arquivo, sem pastas (recebido: '{nome_arquivo}').")
        return resultado
    caminho_original = pasta_material / nome_arquivo
    if not caminho_original.is_file():
        resultado.erros.append(f"O arquivo original '{nome_arquivo}' não está na pasta do material.")
        return resultado
    try:
        paginas_reais = contar_paginas(caminho_original)
    except FormatoNaoSuportado:
        resultado.avisos.append(
            f"Não foi possível conferir o total de páginas: o formato de '{nome_arquivo}' não é suportado."
        )
        return resultado
    # As bibliotecas de leitura lançam exceções variadas para arquivos corrompidos.
    except Exception as erro_leitura:
        resultado.erros.append(f"Não foi possível ler '{nome_arquivo}' para contar as páginas: {erro_leitura}")
        return resultado
    if paginas_reais != total_paginas:
        resultado.erros.append(
            f"material.total_paginas é {total_paginas}, mas '{nome_arquivo}' tem {paginas_reais} páginas."
        )
    return resultado
