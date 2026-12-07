from core.dom_capture import seletor_candidatos


def test_seletor_padrao_exclui_input_hidden():
    seletor = seletor_candidatos()
    assert "input:not([type='hidden'])" in seletor
    assert "button" in seletor and "textarea" in seletor


def test_tag_personalizada_entra_na_busca():
    assert seletor_candidatos("app-campo").endswith(", app-campo")


def test_tag_padrao_nao_e_duplicada():
    assert seletor_candidatos("input") == seletor_candidatos()


def test_tag_suspeita_e_ignorada():
    assert seletor_candidatos("a; drop") == seletor_candidatos()
    assert seletor_candidatos("<script>") == seletor_candidatos()
