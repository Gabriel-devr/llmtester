"""Decisão do Curador (lembrete -> filtro -> similaridade -> LLM), sem navegador."""

import json

import pytest

from core.curador import Curador
from core.interceptor import FindFailure
from tests.helpers import candidato_por_prompt


@pytest.fixture
def pagina(driver_falso, make_fp, elemento):
    """Página parecida com a de login: usuário, senha, um radio e um botão."""
    usuario, senha, radio, botao = elemento("usuario"), elemento("senha"), elemento("radio"), elemento("botao")
    elementos = [
        (make_fp(type_="text", name="usuario", id="usuario", label="Usuário"), usuario),
        (make_fp(type_="password", name="senha", id="senha", label="Senha"), senha),
        (make_fp(type_="radio", id="rbt_filtro1"), radio),
        (make_fp(tag="button", type_="button", text="Entrar", id="botao-entrar"), botao),
    ]
    return driver_falso(elementos), {"usuario": usuario, "senha": senha, "radio": radio, "botao": botao}


def _falha(script_com, linha, by, value):
    _, chamada = script_com(linha)
    return FindFailure(by, value, "driver", "https://exemplo.test/pagina", chamada)


def _curador(**kwargs):
    return Curador(verbose=False, gerar_script_curado=False, **kwargs)


def test_semelhanca_resolve_quando_o_localizador_diz_bastante(pagina, script_com):
    driver, el = pagina
    falha = _falha(script_com, "d.find_element(...).send_keys('x')\n", "css selector", 'input[type="password"][name="passwd"]')
    c = _curador()
    assert c._curar(driver, falha, Exception()) is el["senha"]
    assert c.eventos[0].metodo == "similaridade"


def test_um_id_sozinho_nao_basta_sem_llm(pagina, script_com):
    driver, _ = pagina
    falha = _falha(script_com, "d.find_element(...).send_keys('x')\n", "id", "usuario_antigo")
    c = _curador()
    assert c._curar(driver, falha, Exception()) is None
    assert c.eventos == []


def test_llm_decide_quando_a_semelhanca_nao_basta(pagina, script_com):
    driver, el = pagina
    falha = _falha(script_com, "d.find_element(...).send_keys('x')\n", "id", "usuario_antigo")

    def llm(prompt):
        itens = candidato_por_prompt(prompt)
        return json.dumps({"indice": next(i["indice"] for i in itens if i["attrs"].get("id") == "usuario")})

    c = _curador(llm_client=llm)
    assert c._curar(driver, falha, Exception()) is el["usuario"]
    assert c.eventos[0].metodo == "llm"
    assert c.eventos[0].novo == ("id", "usuario")


def test_llm_nao_ve_elementos_que_nao_aceitam_a_acao(pagina, script_com):
    driver, _ = pagina
    falha = _falha(script_com, "d.find_element(...).clear()\n", "id", "x_antigo")
    visto = {}

    def llm(prompt):
        visto["ids"] = [i["attrs"].get("id") for i in candidato_por_prompt(prompt)]
        return json.dumps({"indice": None})

    _curador(llm_client=llm)._curar(driver, falha, Exception())
    assert visto["ids"] == ["usuario", "senha"]  # sem o radio e sem o botao


def test_com_click_o_radio_continua_candidato(pagina, script_com):
    driver, _ = pagina
    falha = _falha(script_com, "d.find_element(...).click()\n", "id", "x_antigo")
    visto = {}

    def llm(prompt):
        visto["ids"] = [i["attrs"].get("id") for i in candidato_por_prompt(prompt)]
        return json.dumps({"indice": None})

    _curador(llm_client=llm)._curar(driver, falha, Exception())
    assert "rbt_filtro1" in visto["ids"]


def test_llm_que_responde_nada_deixa_o_erro_subir(pagina, script_com):
    driver, _ = pagina
    falha = _falha(script_com, "d.find_element(...).send_keys('x')\n", "id", "usuario_antigo")
    c = _curador(llm_client=lambda p: json.dumps({"indice": None}))
    assert c._curar(driver, falha, Exception()) is None
    assert c.eventos == []


def test_cura_repetida_e_lembrada_sem_nova_consulta(pagina, script_com):
    driver, el = pagina
    falha = _falha(script_com, "d.find_element(...).send_keys('x')\n", "id", "usuario_antigo")
    chamadas = []

    def llm(prompt):
        chamadas.append(1)
        itens = candidato_por_prompt(prompt)
        return json.dumps({"indice": next(i["indice"] for i in itens if i["attrs"].get("id") == "usuario")})

    c = _curador(llm_client=llm)
    assert c._curar(driver, falha, Exception()) is el["usuario"]
    assert c._curar(driver, falha, Exception()) is el["usuario"]
    assert len(chamadas) == 1 and len(c.eventos) == 1


def test_relatorio_sem_curas():
    assert "nenhuma cura" in _curador().relatorio()
