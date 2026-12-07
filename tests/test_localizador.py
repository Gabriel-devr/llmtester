from selenium.webdriver.common.by import By

from core.localizador import melhor_localizador


def test_prefere_o_id_quando_unico(driver_falso, make_fp, elemento):
    el = elemento("campo")
    fp = make_fp(id="username", name="username")
    assert melhor_localizador(driver_falso([(fp, el)]), el, fp) == (By.ID, "username")


def test_id_repetido_cai_para_atributo_estavel(driver_falso, make_fp, elemento):
    a, b = elemento("a"), elemento("b")
    fp_a = make_fp(id="dup", name="cpf")
    fp_b = make_fp(id="dup", name="outro")
    driver = driver_falso([(fp_a, a), (fp_b, b)])
    assert melhor_localizador(driver, a, fp_a) == (By.CSS_SELECTOR, 'input[name="cpf"]')


def test_sem_localizador_unico_devolve_none(driver_falso, make_fp, elemento):
    a, b = elemento("a"), elemento("b")
    fp = make_fp(**{"class": "x"})
    assert melhor_localizador(driver_falso([(fp, a), (fp, b)]), a, fp) is None


def test_botao_usa_o_texto(driver_falso, make_fp, elemento):
    el = elemento("botao")
    fp = make_fp(tag="button", text="Entrar")
    assert melhor_localizador(driver_falso([(fp, el)]), el, fp) == (By.XPATH, "//button[normalize-space()='Entrar']")


def test_campo_de_entrada_nao_usa_o_texto(driver_falso, make_fp, elemento):
    # o texto de um input pode ser o que o usuario digitou, entao nao serve de localizador
    el = elemento("campo")
    fp = make_fp(tag="input", text="o que foi digitado")
    assert melhor_localizador(driver_falso([(fp, el)]), el, fp) is None
