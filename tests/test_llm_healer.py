import json

import pytest

from core.llm_healer import curar
from tests.helpers import candidato_por_prompt


@pytest.fixture
def candidatos(make_fp, elemento):
    return [(make_fp(id=f"campo{i}"), elemento(f"el{i}")) for i in range(3)]


def _resposta(valor):
    return lambda prompt: json.dumps({"indice": valor, "justificativa": "x"})


def test_devolve_o_elemento_do_indice_escolhido(candidatos):
    assert curar(_resposta(2), None, "id", "x", "clear", candidatos) is candidatos[2][1]


def test_o_prompt_numera_cada_candidato(candidatos):
    visto = {}

    def llm(prompt):
        visto["itens"] = candidato_por_prompt(prompt)
        return _resposta(0)(prompt)

    curar(llm, "contexto qualquer", "id", "x", "clear", candidatos)
    assert [i["indice"] for i in visto["itens"]] == [0, 1, 2]
    assert [i["attrs"]["id"] for i in visto["itens"]] == ["campo0", "campo1", "campo2"]


def test_o_prompt_leva_localizador_acao_e_contexto(candidatos):
    visto = {}
    curar(lambda p: visto.setdefault("p", p) and _resposta(None)(p), "Consulta de nota", "id", "chave_x", "send_keys", candidatos)
    assert "chave_x" in visto["p"] and "send_keys" in visto["p"] and "Consulta de nota" in visto["p"]


def test_entrega_a_justificativa_quando_pedida(candidatos):
    info = {}
    llm = lambda p: json.dumps({"indice": 0, "justificativa": "o id lembra o antigo"})
    curar(llm, None, "id", "x", None, candidatos, info)
    assert info == {"justificativa": "o id lembra o antigo"}


def test_aceita_json_cercado_de_texto(candidatos):
    llm = lambda p: 'Claro! ```json\n{"indice": 1, "justificativa": "ok"}\n```'
    assert curar(llm, None, "id", "x", None, candidatos) is candidatos[1][1]


@pytest.mark.parametrize("indice", [None, -1, 3, 99, True, "1", 1.0])
def test_recusa_indice_invalido(candidatos, indice):
    assert curar(_resposta(indice), None, "id", "x", None, candidatos) is None


@pytest.mark.parametrize("texto", ["", "sem json", "{quebrado", "[1, 2]"])
def test_recusa_resposta_fora_do_formato(candidatos, texto):
    assert curar(lambda p: texto, None, "id", "x", None, candidatos) is None


def test_erro_do_provedor_nao_derruba_a_cura(candidatos):
    def llm(prompt):
        raise RuntimeError("404 NOT_FOUND")

    assert curar(llm, None, "id", "x", None, candidatos) is None


def test_sem_llm_ou_sem_candidatos_nao_faz_nada(candidatos):
    assert curar(None, None, "id", "x", None, candidatos) is None
    assert curar(_resposta(0), None, "id", "x", None, []) is None
