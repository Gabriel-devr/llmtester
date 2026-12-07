"""
Integração real: Chrome + site público de prática de automação (the-internet.herokuapp.com/login).

O site não muda, então a "quebra" é simulada com localizadores propositalmente errados. Os testes
só digitam um valor de teste e conferem o campo: nenhum faz login nem envia o formulário.

Rodar: pytest -m integracao   (precisa de internet e Chrome; sem eles, os testes são pulados)
"""

import runpy

import pytest
from selenium.common.exceptions import NoSuchElementException
from selenium.webdriver.common.by import By

from core.curador import Curador
from tests.helpers import llm_que_escolhe

pytestmark = pytest.mark.integracao

VALOR = "valor-de-teste"


def _curador(**kwargs):
    # sem script curado nem relatorio: aqui o "script" e este arquivo, e nao queremos gravar nada
    return Curador(verbose=False, gerar_script_curado=False, pasta_relatorio=None, **kwargs)


def test_semelhanca_cura_sem_llm(navegador):
    with _curador() as curador:
        campo = navegador.find_element(By.CSS_SELECTOR, 'input[type="password"][name="passwd"]')
    assert campo.get_attribute("id") == "password"
    assert curador.eventos[0].metodo == "similaridade"
    assert curador.eventos[0].novo == ("id", "password")


def test_llm_cura_um_id_que_nao_existe(navegador):
    registro = {}
    with _curador(llm_client=llm_que_escolhe("username", registro)) as curador:
        campo = navegador.find_element(By.ID, "usuario")
        campo.send_keys(VALOR)
    assert campo.get_attribute("id") == "username"
    assert campo.get_attribute("value") == VALOR
    assert curador.eventos[0].metodo == "llm"
    indices = [i["indice"] for i in registro["itens"]]
    assert indices == list(range(len(indices)))  # a LLM recebeu a lista numerada


def test_na_duvida_o_erro_original_sobe(navegador):
    with _curador():
        with pytest.raises(NoSuchElementException):
            navegador.find_element(By.ID, "campo_que_nao_existe_xyz")


def test_botao_nao_e_escolhido_para_digitar(navegador):
    registro = {}
    with _curador(llm_client=llm_que_escolhe("login-botao-inexistente", registro)):
        with pytest.raises(NoSuchElementException):
            navegador.find_element(By.ID, "chave_antiga").send_keys(VALOR)
    tags = {i["tag"] for i in registro["itens"]}
    assert "button" not in tags and "a" not in tags


def test_fluxo_completo_gera_script_curado_que_funciona(navegador, tmp_path):
    """Roda um script quebrado sob o Curador e depois roda a cópia curada, sozinha, sem o Curador."""
    script = tmp_path / "automacao.py"
    script.write_text(f"navegador.find_element('xpath', '//*[@id=\"usuario_errado\"]').send_keys('{VALOR}')\n",
                      encoding="utf-8")

    pasta = tmp_path / "relatorio"
    with Curador(verbose=False, llm_client=llm_que_escolhe("username"), pasta_relatorio=pasta) as curador:
        runpy.run_path(str(script), init_globals={"navegador": navegador}, run_name="__main__")

    # o relatorio traz a evidencia para revisar: o localizador novo, a captura real do campo e o patch
    relatorio = (pasta / "relatorio.html").read_text(encoding="utf-8")
    assert "username" in relatorio and "data:image/png;base64," in relatorio
    assert (pasta / "curas.patch").is_file() and "+navegador.find_element('id', 'username')" in (
        (pasta / "curas.patch").read_text(encoding="utf-8"))

    copia = tmp_path / "automacao_curado.py"
    assert list(curador.script_curado.gerados) == [copia]
    assert "navegador.find_element('id', 'username')" in copia.read_text(encoding="utf-8")
    assert "usuario_errado" in script.read_text(encoding="utf-8")  # o original nao muda

    navegador.get(navegador.current_url)  # recarrega: campo vazio de novo
    runpy.run_path(str(copia), init_globals={"navegador": navegador}, run_name="__main__")
    assert navegador.find_element(By.ID, "username").get_attribute("value") == VALOR
