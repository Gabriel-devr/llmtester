import pytest

from core.curador import EventoDeCura
from core.interceptor import CallSite
from core.script_curado import _trocar, gerar_scripts_curados


def _evento(antigo, novo, arquivo="x.py", linha=1):
    return EventoDeCura(f"{antigo[0]}={antigo[1]!r}", "teste", None, antigo, novo, CallSite(arquivo, linha, "<module>"))


def _aplicar(linha, antigo, novo):
    linhas = [linha]
    motivo = _trocar(linhas, _evento(antigo, novo))
    return motivo, linhas[0]


def test_troca_a_forma_by():
    motivo, linha = _aplicar('d.find_element(By.ID, "username").click()\n', ("id", "username"), ("id", "usuario"))
    assert motivo is None
    assert linha == 'd.find_element(By.ID, "usuario").click()\n'


def test_troca_o_tipo_na_forma_by():
    _, linha = _aplicar('d.find_element(By.ID, "u")\n', ("id", "u"), ("css selector", 'input[name="a"]'))
    assert linha == "d.find_element(By.CSS_SELECTOR, 'input[name=\"a\"]')\n"


def test_troca_a_forma_em_texto_e_mantem_o_estilo():
    motivo, linha = _aplicar(
        "nav.find_element('xpath', '//*[@id=\"x_errado\"]').clear()\n",
        ("xpath", '//*[@id="x_errado"]'), ("id", "x"),
    )
    assert motivo is None
    assert linha == "nav.find_element('id', 'x').clear()\n"  # sem By, entao sem exigir o import


def test_forma_em_texto_com_aspas_duplas():
    _, linha = _aplicar('d.find_element("id", "a")\n', ("id", "a"), ("css selector", 'input[name="x"]'))
    # a chave mantem as aspas do original; o valor usa simples porque contem aspas duplas
    assert linha == "d.find_element(\"css selector\", 'input[name=\"x\"]')\n"


@pytest.mark.parametrize("linha,antigo,motivo", [
    ("d.find_element(By.ID, ID_USUARIO)\n", ("id", "u"), "literal"),
    ('d.find_element(By.ID, f"user{n}")\n', ("id", "user"), "literal"),
    ('d.find_element(By.ID, "u"), d.find_element(By.ID, "u")\n', ("id", "u"), "mais de uma vez"),
])
def test_recusa_o_que_nao_da_para_trocar_com_seguranca(linha, antigo, motivo):
    resultado, _ = _aplicar(linha, antigo, ("id", "novo"))
    assert resultado is not None and motivo in resultado


def test_recusa_sem_localizador_novo():
    motivo = _trocar(['d.find_element(By.ID, "u")\n'], _evento(("id", "u"), None))
    assert "estavel" in motivo


def test_gera_copia_sem_alterar_o_original(tmp_path):
    original = tmp_path / "meu_teste.py"
    conteudo = 'from selenium.webdriver.common.by import By\nd.find_element(By.ID, "username").click()\n'
    original.write_text(conteudo, encoding="utf-8")

    resultado = gerar_scripts_curados([_evento(("id", "username"), ("id", "usuario"), str(original), 2)])

    copia = tmp_path / "meu_teste_curado.py"
    assert list(resultado.gerados) == [copia]
    assert 'By.ID, "usuario"' in copia.read_text(encoding="utf-8")
    assert original.read_text(encoding="utf-8") == conteudo


def test_nao_gera_copia_quando_nada_foi_trocado(tmp_path):
    original = tmp_path / "t.py"
    original.write_text("d.find_element(By.ID, NOME)\n", encoding="utf-8")
    resultado = gerar_scripts_curados([_evento(("id", "u"), ("id", "v"), str(original), 1)])
    assert resultado.gerados == {} and resultado.pendentes
    assert not (tmp_path / "t_curado.py").exists()


def test_evento_sem_origem_vira_pendente():
    evento = _evento(("id", "u"), ("id", "v"))
    evento.chamada = None
    resultado = gerar_scripts_curados([evento])
    assert resultado.gerados == {}
    assert any("origem" in motivo for _, motivo in resultado.pendentes)


def test_arquivo_de_origem_inexistente_vira_pendente(tmp_path):
    resultado = gerar_scripts_curados([_evento(("id", "u"), ("id", "v"), str(tmp_path / "nao_existe.py"))])
    assert resultado.gerados == {} and resultado.pendentes
