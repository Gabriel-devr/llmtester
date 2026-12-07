"""Peças compartilhadas pelos testes: dublês (driver e elementos falsos) e utilitários."""

import os
import urllib.request
from types import SimpleNamespace

import pytest

from tests.helpers import ElementoFalso, DriverFalso, fingerprint, llm_que_escolhe

SITE_PUBLICO = "https://the-internet.herokuapp.com/login"


@pytest.fixture
def make_fp():
    return fingerprint


@pytest.fixture
def elemento():
    return ElementoFalso


@pytest.fixture
def driver_falso():
    return DriverFalso


@pytest.fixture
def script_com(tmp_path):
    """Grava um .py temporário e devolve um CallSite apontando para a linha 1."""
    from core.interceptor import CallSite

    def _criar(linha: str, nome="meu_script.py"):
        caminho = tmp_path / nome
        caminho.write_text(linha, encoding="utf-8")
        return caminho, CallSite(str(caminho), 1, "<module>")

    return _criar


@pytest.fixture
def llm_falsa():
    return llm_que_escolhe


# ---- integração com Chrome e site público ----------------------------------

@pytest.fixture(scope="module")
def _chrome():
    from selenium import webdriver
    from selenium.common.exceptions import WebDriverException
    from selenium.webdriver.chrome.options import Options

    try:
        urllib.request.urlopen(SITE_PUBLICO, timeout=10).close()
    except Exception as erro:
        pytest.skip(f"site publico inacessivel ({erro})")

    opcoes = Options()
    opcoes.add_argument("--headless=new")
    if os.environ.get("CURADOR_TESTE_NO_SANDBOX"):  # necessario em alguns containers de CI
        opcoes.add_argument("--no-sandbox")
    if os.environ.get("CURADOR_TESTE_CHROME"):  # caminho de um chrome.exe especifico
        opcoes.binary_location = os.environ["CURADOR_TESTE_CHROME"]
    try:
        driver = webdriver.Chrome(options=opcoes)
    except WebDriverException as erro:
        pytest.skip(f"Chrome nao iniciou: {str(erro).splitlines()[0]}")
    yield driver
    driver.quit()


@pytest.fixture
def navegador(_chrome):
    _chrome.get(SITE_PUBLICO)
    return _chrome


@pytest.fixture
def pagina_publica():
    return SimpleNamespace(url=SITE_PUBLICO)
