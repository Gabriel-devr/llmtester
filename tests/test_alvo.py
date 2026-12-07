import pytest
from selenium.webdriver.common.by import By

from core.alvo import acao_da_chamada, compativel_com_acao, fingerprint_do_localizador


def test_id_declara_so_o_id():
    alvo = fingerprint_do_localizador(By.ID, "username")
    assert alvo["attrs"] == {"id": "username"}
    assert alvo["conhecidos"] == {"id"}


def test_link_text_deduz_tag_e_texto():
    alvo = fingerprint_do_localizador(By.LINK_TEXT, "Entrar")
    assert alvo["tag"] == "a" and alvo["text"] == "Entrar"


def test_css_usa_o_ultimo_composto():
    alvo = fingerprint_do_localizador(By.CSS_SELECTOR, 'form#login > input[type="password"][name="senha"].campo')
    assert alvo["tag"] == "input"
    assert alvo["type"] == "password"
    assert alvo["attrs"]["name"] == "senha"
    assert alvo["attrs"]["class"] == "campo"
    assert "id" not in alvo["attrs"]  # o id era do form, nao do campo


def test_xpath_com_atributo_e_texto():
    alvo = fingerprint_do_localizador(By.XPATH, '//button[@id="btn" and contains(text(), "Entrar")]')
    assert alvo["tag"] == "button"
    assert alvo["attrs"]["id"] == "btn"
    assert alvo["text"] == "Entrar"


@pytest.mark.parametrize("by,valor", [
    ("tipo-desconhecido", "x"),
    (By.XPATH, "//*"),          # nao diz nada sobre o elemento
    (By.CSS_SELECTOR, "*"),
])
def test_localizador_sem_informacao_devolve_none(by, valor):
    assert fingerprint_do_localizador(by, valor) is None


@pytest.mark.parametrize("acao,tag,tipo,esperado", [
    ("clear", "input", "radio", False),
    ("clear", "input", "checkbox", False),
    ("clear", "input", "text", True),
    ("clear", "input", None, True),            # sem type, o padrao e texto
    ("clear", "select", None, False),
    ("send_keys", "select", None, True),
    ("send_keys", "textarea", None, True),
    ("send_keys", "button", None, False),
    ("send_keys", "a", None, False),
    ("click", "input", "radio", True),         # click serve para qualquer um
    (None, "button", None, True),              # acao desconhecida: nao rejeita
    ("send_keys", "app-campo", None, True),    # tag personalizada: nao rejeita
])
def test_compativel_com_acao(acao, tag, tipo, esperado):
    assert compativel_com_acao(acao, {"tag": tag, "type": tipo}) is esperado


@pytest.mark.parametrize("linha,esperada", [
    ("d.find_element('id', 'x').send_keys('a')\n", "send_keys"),
    ("d.find_element('id', 'x').clear()\n", "clear"),
    ("d.find_element('id', 'x').click()\n", "click"),
    ("WebDriverWait(d, 5).until(EC.element_to_be_clickable((By.ID, 'x')))\n", "click"),
    ("d.find_element('id', 'x')\n", None),
])
def test_acao_da_chamada(script_com, linha, esperada):
    _, chamada = script_com(linha)
    assert acao_da_chamada(chamada) == esperada


def test_acao_sem_origem_conhecida():
    assert acao_da_chamada(None) is None
