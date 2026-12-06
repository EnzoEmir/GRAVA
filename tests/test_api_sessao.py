import json
from datetime import date

from sqlmodel import Session, select

from app.banco import EstadoLeitner, Resposta
from tests.conftest import SLUG_EXEMPLO, SLUG_OUTRO_MATERIAL
from tests.fabrica_materiais import SLUG_PADRAO, escrever_verificacao

TOTAL_QUESTOES_POR_MATERIAL = 10
CHAVES_DO_GABARITO = {"correta", "resposta_correta", "explicacao", "versao_corrigida", "posicao_correta", "acertou"}


def criar_sessao(ambiente, materiais, **opcoes):
    resposta = ambiente.cliente.post("/api/sessoes", json={"materiais": materiais, **opcoes})
    assert resposta.status_code == 201, resposta.text
    return resposta.json()


def questao_original(ambiente, questao_exibida):
    return ambiente.catalogo.obter(questao_exibida["material_id"]).questoes_por_id[questao_exibida["questao_id"]]


def resposta_certa(ambiente, questao_exibida):
    original = questao_original(ambiente, questao_exibida)
    if questao_exibida["tipo"] == "verdadeiro_falso":
        return original.resposta_correta
    texto_correto = next(alternativa.texto for alternativa in original.alternativas if alternativa.correta)
    return next(alternativa["posicao"] for alternativa in questao_exibida["alternativas"] if alternativa["texto"] == texto_correto)


def resposta_errada(ambiente, questao_exibida):
    certa = resposta_certa(ambiente, questao_exibida)
    return (not certa) if questao_exibida["tipo"] == "verdadeiro_falso" else (certa + 1) % 4


def responder(ambiente, sessao, questao_exibida, resposta):
    retorno = ambiente.cliente.post(
        f"/api/sessoes/{sessao['sessao_id']}/respostas",
        json={"questao_id": questao_exibida["questao_id"], "resposta": resposta},
    )
    assert retorno.status_code == 200, retorno.text
    return retorno.json()


def coletar_chaves(valor) -> set[str]:
    if isinstance(valor, dict):
        return set(valor) | {chave for item in valor.values() for chave in coletar_chaves(item)}
    if isinstance(valor, list):
        return {chave for item in valor for chave in coletar_chaves(item)}
    return set()


def primeira_do_tipo(sessao, tipo):
    return next(questao for questao in sessao["questoes"] if questao["tipo"] == tipo)


def test_lista_materiais_validos_e_exemplos(ambiente):
    dados = ambiente.cliente.get("/api/materiais").json()
    materiais = {material["id"]: material for material in dados["materiais"]}
    assert set(materiais) == {SLUG_PADRAO, SLUG_OUTRO_MATERIAL, SLUG_EXEMPLO}
    assert materiais[SLUG_EXEMPLO]["eh_exemplo"] is True
    assert materiais[SLUG_PADRAO]["total_questoes"] == 10
    assert materiais[SLUG_PADRAO]["total_topicos"] == 3
    assert dados["invalidos"] == []


def test_recarregar_materiais_mostra_invalidos(ambiente):
    (ambiente.pastas["materiais"] / SLUG_OUTRO_MATERIAL / "resumo.md").unlink()
    dados = ambiente.cliente.post("/api/materiais/recarregar").json()
    assert SLUG_OUTRO_MATERIAL not in {material["id"] for material in dados["materiais"]}
    assert dados["invalidos"][0]["id"] == SLUG_OUTRO_MATERIAL
    assert any("resumo.md" in erro for erro in dados["invalidos"][0]["erros"])


def test_gabarito_e_explicacoes_nao_vao_para_o_navegador_antes_da_resposta(ambiente):
    sessao = criar_sessao(ambiente, [SLUG_PADRAO])
    assert not coletar_chaves(sessao) & CHAVES_DO_GABARITO
    texto_resposta = json.dumps(sessao, ensure_ascii=False)
    material = ambiente.catalogo.obter(SLUG_PADRAO)
    for questao in material.conteudo.questoes:
        if questao.tipo == "multipla_escolha":
            for alternativa in questao.alternativas:
                assert alternativa.explicacao not in texto_resposta
                assert f'"{alternativa.id}"' not in texto_resposta
        else:
            assert questao.explicacao not in texto_resposta
            if questao.versao_corrigida:
                assert questao.versao_corrigida not in texto_resposta


def test_obter_sessao_tambem_nao_traz_gabarito(ambiente):
    sessao = criar_sessao(ambiente, [SLUG_PADRAO])
    dados = ambiente.cliente.get(f"/api/sessoes/{sessao['sessao_id']}").json()
    assert dados["total"] == TOTAL_QUESTOES_POR_MATERIAL
    assert not coletar_chaves(dados) & CHAVES_DO_GABARITO


def test_obter_sessao_informa_as_questoes_ja_respondidas(ambiente):
    sessao = criar_sessao(ambiente, [SLUG_PADRAO])
    assert sessao["respondidas"] == []
    questao = sessao["questoes"][2]
    responder(ambiente, sessao, questao, resposta_errada(ambiente, questao))
    dados = ambiente.cliente.get(f"/api/sessoes/{sessao['sessao_id']}").json()
    assert dados["respondidas"] == [questao["questao_id"]]


def test_sessao_tem_todas_as_questoes_por_padrao_e_mostra_material_e_topico(ambiente):
    sessao = criar_sessao(ambiente, [SLUG_PADRAO])
    assert sessao["total"] == TOTAL_QUESTOES_POR_MATERIAL
    assert sessao["modo"] == "aleatorio"
    questao = sessao["questoes"][0]
    assert questao["material_titulo"] == "Material de Teste"
    assert questao["topico_nome"] in {"Tópico principal", "Tópico secundário"}


def test_sessao_so_tem_questoes_dos_materiais_marcados(ambiente):
    sessao = criar_sessao(ambiente, [SLUG_OUTRO_MATERIAL])
    assert {questao["material_id"] for questao in sessao["questoes"]} == {SLUG_OUTRO_MATERIAL}
    sessao = criar_sessao(ambiente, [SLUG_PADRAO, SLUG_EXEMPLO])
    assert {questao["material_id"] for questao in sessao["questoes"]} == {SLUG_PADRAO, SLUG_EXEMPLO}
    assert sessao["total"] == 2 * TOTAL_QUESTOES_POR_MATERIAL


def test_filtro_por_tipo(ambiente):
    sessao = criar_sessao(ambiente, [SLUG_PADRAO], tipo="verdadeiro_falso")
    assert sessao["total"] == 3 and {questao["tipo"] for questao in sessao["questoes"]} == {"verdadeiro_falso"}
    sessao = criar_sessao(ambiente, [SLUG_PADRAO], tipo="multipla_escolha")
    assert sessao["total"] == 7 and {questao["tipo"] for questao in sessao["questoes"]} == {"multipla_escolha"}


def test_quantidade_sorteia_questoes_diferentes(ambiente):
    conjuntos = set()
    for _ in range(15):
        sessao = criar_sessao(ambiente, [SLUG_PADRAO, SLUG_OUTRO_MATERIAL], quantidade=5)
        assert sessao["total"] == 5
        ids = [questao["questao_id"] for questao in sessao["questoes"]]
        assert len(set(ids)) == 5
        conjuntos.add(frozenset(ids))
    assert len(conjuntos) > 10


def test_quantidade_maior_que_o_total_traz_todas(ambiente):
    assert criar_sessao(ambiente, [SLUG_PADRAO], quantidade=50)["total"] == TOTAL_QUESTOES_POR_MATERIAL


def test_quantidade_invalida(ambiente):
    resposta = ambiente.cliente.post("/api/sessoes", json={"materiais": [SLUG_PADRAO], "quantidade": 0})
    assert resposta.status_code == 422


def test_ordem_das_questoes_muda_entre_sessoes(ambiente):
    ordens = {
        tuple(questao["questao_id"] for questao in criar_sessao(ambiente, [SLUG_PADRAO])["questoes"]) for _ in range(20)
    }
    assert len(ordens) > 15


def test_ordem_das_alternativas_muda_entre_sessoes_sem_perder_nenhuma(ambiente):
    ordens = set()
    for _ in range(30):
        sessao = criar_sessao(ambiente, [SLUG_PADRAO])
        questao = next(item for item in sessao["questoes"] if item["questao_id"] == f"{SLUG_PADRAO}-q001")
        textos = [alternativa["texto"] for alternativa in questao["alternativas"]]
        assert sorted(textos) == sorted(f"Opção 1 {letra}" for letra in "abcd")
        assert [alternativa["posicao"] for alternativa in questao["alternativas"]] == [0, 1, 2, 3]
        ordens.add(tuple(textos))
    assert len(ordens) > 8


def test_multipla_escolha_corrigida_certo_com_alternativas_embaralhadas(ambiente):
    for _ in range(10):
        sessao = criar_sessao(ambiente, [SLUG_PADRAO], tipo="multipla_escolha")
        questao = sessao["questoes"][0]
        correcao = responder(ambiente, sessao, questao, resposta_certa(ambiente, questao))
        assert correcao["acertou"] is True
        assert correcao["posicao_escolhida"] == correcao["posicao_correta"]


def test_correcao_de_multipla_escolha_errada_traz_explicacao_de_todas(ambiente):
    sessao = criar_sessao(ambiente, [SLUG_PADRAO], tipo="multipla_escolha")
    questao = sessao["questoes"][0]
    escolhida = resposta_errada(ambiente, questao)
    correcao = responder(ambiente, sessao, questao, escolhida)
    assert correcao["acertou"] is False
    assert correcao["posicao_escolhida"] == escolhida
    assert correcao["posicao_correta"] == resposta_certa(ambiente, questao)
    assert len(correcao["alternativas"]) == 4
    assert all(alternativa["explicacao"] for alternativa in correcao["alternativas"])
    assert sum(alternativa["correta"] for alternativa in correcao["alternativas"]) == 1
    assert [alternativa["escolhida"] for alternativa in correcao["alternativas"]].count(True) == 1
    assert [alternativa["texto"] for alternativa in correcao["alternativas"]] == [
        alternativa["texto"] for alternativa in questao["alternativas"]
    ]


def test_verdadeiro_falso_certo_e_errado(ambiente):
    sessao = criar_sessao(ambiente, [SLUG_PADRAO], tipo="verdadeiro_falso")
    falsa = next(questao for questao in sessao["questoes"] if questao_original(ambiente, questao).resposta_correta is False)
    verdadeira = next(questao for questao in sessao["questoes"] if questao_original(ambiente, questao).resposta_correta)

    correcao = responder(ambiente, sessao, falsa, False)
    assert correcao["acertou"] is True and correcao["resposta_correta"] is False
    assert correcao["explicacao"] and correcao["versao_corrigida"]

    correcao = responder(ambiente, sessao, verdadeira, False)
    assert correcao["acertou"] is False and correcao["resposta_dada"] is False
    assert correcao["resposta_correta"] is True and correcao["versao_corrigida"] is None


def test_respostas_invalidas(ambiente):
    sessao = criar_sessao(ambiente, [SLUG_PADRAO])
    multipla = primeira_do_tipo(sessao, "multipla_escolha")
    verdadeiro_falso = primeira_do_tipo(sessao, "verdadeiro_falso")
    url = f"/api/sessoes/{sessao['sessao_id']}/respostas"
    for questao, resposta in [(multipla, 7), (multipla, -1), (multipla, True), (verdadeiro_falso, 1), (multipla, "a")]:
        retorno = ambiente.cliente.post(url, json={"questao_id": questao["questao_id"], "resposta": resposta})
        assert retorno.status_code == 422, (questao["tipo"], resposta)


def test_questao_fora_da_sessao_e_sessao_inexistente(ambiente):
    sessao = criar_sessao(ambiente, [SLUG_PADRAO])
    retorno = ambiente.cliente.post(
        f"/api/sessoes/{sessao['sessao_id']}/respostas", json={"questao_id": f"{SLUG_OUTRO_MATERIAL}-q001", "resposta": 0}
    )
    assert retorno.status_code == 404
    assert ambiente.cliente.post("/api/sessoes/9999/respostas", json={"questao_id": "x", "resposta": 0}).status_code == 404
    assert ambiente.cliente.get("/api/sessoes/9999/resultado").status_code == 404


def test_responder_de_novo_nao_duplica_e_devolve_a_primeira_resposta(ambiente):
    sessao = criar_sessao(ambiente, [SLUG_PADRAO], tipo="multipla_escolha")
    questao = sessao["questoes"][0]
    primeira = responder(ambiente, sessao, questao, resposta_errada(ambiente, questao))
    segunda = responder(ambiente, sessao, questao, resposta_certa(ambiente, questao))
    assert segunda == primeira
    with Session(ambiente.motor) as sessao_banco:
        assert len(sessao_banco.exec(select(Resposta)).all()) == 1


def test_resposta_e_salva_e_leitner_atualizado_no_modo_aleatorio(ambiente):
    sessao = criar_sessao(ambiente, [SLUG_PADRAO], tipo="multipla_escolha")
    questao = sessao["questoes"][0]
    responder(ambiente, sessao, questao, resposta_certa(ambiente, questao))
    with Session(ambiente.motor) as sessao_banco:
        resposta = sessao_banco.exec(select(Resposta)).one()
        assert resposta.questao_id == questao["questao_id"]
        assert resposta.material_id == SLUG_PADRAO
        assert resposta.topico_id == questao["topico_id"]
        assert resposta.tipo == "multipla_escolha" and resposta.modo == "aleatorio"
        assert resposta.acertou is True and resposta.resposta_dada in "abcd"
        estado = sessao_banco.get(EstadoLeitner, questao["questao_id"])
        assert estado.caixa == 2 and estado.proxima_revisao == date(2026, 3, 12)


def test_resultado_da_sessao(ambiente):
    sessao = criar_sessao(ambiente, [SLUG_PADRAO])
    questoes = sessao["questoes"]
    for questao in questoes[:3]:
        responder(ambiente, sessao, questao, resposta_certa(ambiente, questao))
    responder(ambiente, sessao, questoes[3], resposta_errada(ambiente, questoes[3]))

    resultado = ambiente.cliente.get(f"/api/sessoes/{sessao['sessao_id']}/resultado").json()
    assert resultado["total_questoes"] == TOTAL_QUESTOES_POR_MATERIAL
    assert resultado["total_respondidas"] == 4
    assert resultado["total_acertos"] == 3 and resultado["total_erros"] == 1
    assert resultado["percentual_acerto"] == 75.0
    assert [errada["questao_id"] for errada in resultado["erradas"]] == [questoes[3]["questao_id"]]
    assert resultado["erradas"][0]["acertou"] is False


def test_resultado_sem_respostas(ambiente):
    sessao = criar_sessao(ambiente, [SLUG_PADRAO])
    resultado = ambiente.cliente.get(f"/api/sessoes/{sessao['sessao_id']}/resultado").json()
    assert resultado["total_respondidas"] == 0 and resultado["percentual_acerto"] == 0.0


def test_refazer_so_as_erradas(ambiente):
    sessao = criar_sessao(ambiente, [SLUG_PADRAO, SLUG_OUTRO_MATERIAL])
    erradas = sessao["questoes"][:4]
    for questao in erradas:
        responder(ambiente, sessao, questao, resposta_errada(ambiente, questao))
    for questao in sessao["questoes"][4:8]:
        responder(ambiente, sessao, questao, resposta_certa(ambiente, questao))

    nova = ambiente.cliente.post(f"/api/sessoes/{sessao['sessao_id']}/refazer-erradas")
    assert nova.status_code == 201
    nova_sessao = nova.json()
    assert nova_sessao["sessao_id"] != sessao["sessao_id"]
    assert {questao["questao_id"] for questao in nova_sessao["questoes"]} == {questao["questao_id"] for questao in erradas}
    assert not coletar_chaves(nova_sessao) & CHAVES_DO_GABARITO


def test_refazer_tambem_embaralha(ambiente):
    sessao = criar_sessao(ambiente, [SLUG_PADRAO], tipo="multipla_escolha")
    for questao in sessao["questoes"]:
        responder(ambiente, sessao, questao, resposta_errada(ambiente, questao))
    ordens = set()
    for _ in range(10):
        nova = ambiente.cliente.post(f"/api/sessoes/{sessao['sessao_id']}/refazer-erradas").json()
        ordens.add(tuple((questao["questao_id"], questao["alternativas"][0]["texto"]) for questao in nova["questoes"]))
    assert len(ordens) > 5


def test_refazer_sem_erros(ambiente):
    sessao = criar_sessao(ambiente, [SLUG_PADRAO])
    questao = sessao["questoes"][0]
    responder(ambiente, sessao, questao, resposta_certa(ambiente, questao))
    retorno = ambiente.cliente.post(f"/api/sessoes/{sessao['sessao_id']}/refazer-erradas")
    assert retorno.status_code == 422 and "Não há questões erradas" in retorno.json()["detail"]


def test_modo_leitner_traz_vencidas_e_nunca_respondidas(ambiente):
    sessao = criar_sessao(ambiente, [SLUG_PADRAO])
    certas = sessao["questoes"][:3]
    errada = sessao["questoes"][3]
    for questao in certas:
        responder(ambiente, sessao, questao, resposta_certa(ambiente, questao))
    responder(ambiente, sessao, errada, resposta_errada(ambiente, errada))

    sessao_leitner = criar_sessao(ambiente, [SLUG_PADRAO], modo="leitner")
    assert sessao_leitner["modo"] == "leitner"
    ids = {questao["questao_id"] for questao in sessao_leitner["questoes"]}
    assert ids == {questao["questao_id"] for questao in sessao["questoes"][4:]}

    ambiente.mudar_hoje(date(2026, 3, 11))
    ids = {questao["questao_id"] for questao in criar_sessao(ambiente, [SLUG_PADRAO], modo="leitner")["questoes"]}
    assert errada["questao_id"] in ids and not ids & {questao["questao_id"] for questao in certas}

    ambiente.mudar_hoje(date(2026, 3, 12))
    ids = {questao["questao_id"] for questao in criar_sessao(ambiente, [SLUG_PADRAO], modo="leitner")["questoes"]}
    assert ids == {questao["questao_id"] for questao in sessao["questoes"]}


def test_modo_leitner_respeita_materiais_escolhidos(ambiente):
    sessao = criar_sessao(ambiente, [SLUG_OUTRO_MATERIAL], modo="leitner")
    assert {questao["material_id"] for questao in sessao["questoes"]} == {SLUG_OUTRO_MATERIAL}


def test_modo_leitner_sem_nada_para_revisar(ambiente):
    sessao = criar_sessao(ambiente, [SLUG_PADRAO])
    for questao in sessao["questoes"]:
        responder(ambiente, sessao, questao, resposta_certa(ambiente, questao))
    retorno = ambiente.cliente.post("/api/sessoes", json={"materiais": [SLUG_PADRAO], "modo": "leitner"})
    assert retorno.status_code == 422 and "Nenhuma questão para revisar hoje" in retorno.json()["detail"]


def test_sessao_sem_materiais_ou_com_material_desconhecido(ambiente):
    assert ambiente.cliente.post("/api/sessoes", json={"materiais": []}).status_code == 422
    retorno = ambiente.cliente.post("/api/sessoes", json={"materiais": ["nao-existe"]})
    assert retorno.status_code == 404 and "nao-existe" in retorno.json()["detail"]


def test_questao_removida_do_json_e_ignorada_sem_quebrar(ambiente):
    sessao = criar_sessao(ambiente, [SLUG_PADRAO])
    respondida, removida_sem_resposta = sessao["questoes"][0], sessao["questoes"][1]
    responder(ambiente, sessao, respondida, resposta_errada(ambiente, respondida))

    pasta = ambiente.pastas["materiais"] / SLUG_PADRAO
    dados = json.loads((pasta / "questoes.json").read_text(encoding="utf-8"))
    ids_removidos = {respondida["questao_id"], removida_sem_resposta["questao_id"]}
    dados["questoes"] = [questao for questao in dados["questoes"] if questao["id"] not in ids_removidos]
    for topico in dados["topicos"]:
        if topico["importancia"] != "baixa" and not any(questao["topico_id"] == topico["id"] for questao in dados["questoes"]):
            topico["motivo_sem_questao"] = "Removido no teste."
    (pasta / "questoes.json").write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
    escrever_verificacao(pasta)
    ambiente.cliente.post("/api/materiais/recarregar")

    dados_sessao = ambiente.cliente.get(f"/api/sessoes/{sessao['sessao_id']}").json()
    assert dados_sessao["total"] == TOTAL_QUESTOES_POR_MATERIAL - 2
    retorno = ambiente.cliente.post(
        f"/api/sessoes/{sessao['sessao_id']}/respostas", json={"questao_id": removida_sem_resposta["questao_id"], "resposta": 0}
    )
    assert retorno.status_code == 410
    resultado = ambiente.cliente.get(f"/api/sessoes/{sessao['sessao_id']}/resultado").json()
    assert resultado["erradas"] == []
    nova = criar_sessao(ambiente, [SLUG_PADRAO])
    assert not {questao["questao_id"] for questao in nova["questoes"]} & ids_removidos
