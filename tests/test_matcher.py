from selenium.webdriver.common.by import By

from core.alvo import fingerprint_do_localizador
from core.matcher import evidencia, melhor_candidato, pontuar


def _par(make_fp, elemento, nome, **kwargs):
    return make_fp(**kwargs), elemento(nome)


def test_evidencia_de_um_id_e_baixa():
    assert evidencia(fingerprint_do_localizador(By.ID, "username")) < 0.2


def test_evidencia_de_tag_tipo_e_name_e_plena():
    alvo = fingerprint_do_localizador(By.CSS_SELECTOR, 'input[type="password"][name="senha"]')
    assert evidencia(alvo) == 1.0


def test_pontuacao_de_elemento_identico_e_maxima(make_fp):
    alvo = fingerprint_do_localizador(By.ID, "username")
    assert pontuar(alvo, make_fp(id="username")) == 1.0


def test_pontuacao_cai_quando_o_valor_difere(make_fp):
    alvo = fingerprint_do_localizador(By.ID, "username")
    assert pontuar(alvo, make_fp(id="zzz")) < pontuar(alvo, make_fp(id="usernam"))


def test_escolhe_o_candidato_mais_parecido(make_fp, elemento):
    alvo = fingerprint_do_localizador(By.CSS_SELECTOR, 'input[type="password"][name="passwd"]')
    senha = _par(make_fp, elemento, "senha", type_="password", name="password")
    usuario = _par(make_fp, elemento, "usuario", type_="text", name="username")
    melhor = melhor_candidato(alvo, [usuario, senha])
    assert melhor.elemento.nome == "senha"
    assert not melhor.ambigua


def test_empate_e_ambiguo(make_fp, elemento):
    alvo = fingerprint_do_localizador(By.CSS_SELECTOR, 'input[type="text"]')
    a = _par(make_fp, elemento, "a", type_="text", name="a")
    b = _par(make_fp, elemento, "b", type_="text", name="b")
    assert melhor_candidato(alvo, [a, b]).ambigua


def test_sem_candidatos_devolve_none():
    assert melhor_candidato(fingerprint_do_localizador(By.ID, "x"), []) is None


def test_candidato_unico_tem_margem_igual_a_pontuacao(make_fp, elemento):
    alvo = fingerprint_do_localizador(By.ID, "username")
    melhor = melhor_candidato(alvo, [_par(make_fp, elemento, "a", id="username")])
    assert melhor.margem == melhor.pontuacao == 1.0
