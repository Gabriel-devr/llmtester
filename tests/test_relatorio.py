import json
import shutil
import subprocess

import pytest

from core.curador import Curador, EventoDeCura
from core.interceptor import CallSite, FindFailure
from core.relatorio import descrever_elemento, gerar_relatorio
from core.script_curado import gerar_scripts_curados
from tests.helpers import llm_que_escolhe

PNG = "iVBORw0KGgo="  # so precisa ser base64 valido


def _evento(tmp_path, conteudo='d.find_element(By.ID, "u").send_keys("x")\n', antigo=("id", "u"),
            novo=("id", "usuario"), **extra):
    script = tmp_path / "meu_script.py"
    script.write_bytes(conteudo.encode("utf-8"))
    campos = dict(url="https://exemplo.test/login", elemento={"tag": "input", "id": "usuario"},
                  justificativa=None, captura=None)
    campos.update(extra)
    return EventoDeCura(f"{antigo[0]}={antigo[1]!r}", "llm", None, antigo, novo,
                        CallSite(str(script), 1, "<module>"), **campos), script


def test_grava_html_json_e_patch(tmp_path):
    evento, _ = _evento(tmp_path)
    resultado = gerar_scripts_curados([evento])
    arquivos = gerar_relatorio([evento], resultado, tmp_path / "rel")

    assert arquivos.html.is_file() and arquivos.json.is_file() and arquivos.patch.is_file()
    dados = json.loads(arquivos.json.read_text(encoding="utf-8"))
    assert dados["resumo"] == {"curas": 1, "trocadas": 1, "manuais": 0, "via_llm": 1}
    cura = dados["curas"][0]
    assert cura["localizador_antigo"] == {"by": "id", "value": "u"}
    assert cura["localizador_novo"] == {"by": "id", "value": "usuario"}
    assert cura["status"] == "trocado" and cura["linha"] == 1
    assert cura["codigo"] == 'd.find_element(By.ID, "u").send_keys("x")'
    assert dados["patch"] == "curas.patch"


def test_html_e_um_arquivo_so_e_escapa_o_que_vem_da_pagina(tmp_path):
    evento, _ = _evento(
        tmp_path, antigo=("css selector", "<script>alert(1)</script>"), novo=("id", '"><img src=x onerror=1>'),
        justificativa="<b>oi</b>", elemento={"tag": "input", "label": "<i>x</i>"})
    arquivos = gerar_relatorio([evento], None, tmp_path / "rel")
    texto = arquivos.html.read_text(encoding="utf-8")
    assert "<script" not in texto and "<img src=x" not in texto and "<b>oi" not in texto
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in texto
    assert "http://" not in texto.replace("https://exemplo.test", "")  # nada externo


def test_captura_valida_e_embutida_e_invalida_e_ignorada(tmp_path):
    com, _ = _evento(tmp_path, captura=PNG)
    sem, _ = _evento(tmp_path, captura='"><script>x</script>')
    arquivos = gerar_relatorio([com, sem], None, tmp_path / "rel")
    texto = arquivos.html.read_text(encoding="utf-8")
    assert texto.count("data:image/png;base64,") == 1
    assert f"data:image/png;base64,{PNG}" in texto


def test_o_json_nao_carrega_as_imagens(tmp_path):
    evento, _ = _evento(tmp_path, captura=PNG)
    arquivos = gerar_relatorio([evento], None, tmp_path / "rel")
    texto = arquivos.json.read_text(encoding="utf-8")
    assert PNG not in texto and json.loads(texto)["curas"][0]["tem_captura"] is True


def test_cura_que_nao_deu_para_trocar_aparece_como_manual(tmp_path):
    evento, _ = _evento(tmp_path, conteudo="d.find_element(By.ID, NOME)\n")
    resultado = gerar_scripts_curados([evento])
    arquivos = gerar_relatorio([evento], resultado, tmp_path / "rel")
    cura = json.loads(arquivos.json.read_text(encoding="utf-8"))["curas"][0]
    assert cura["status"] == "manual" and "literal" in cura["detalhe"]
    assert arquivos.patch is None
    assert "Aplicar manualmente" in arquivos.html.read_text(encoding="utf-8")


def test_sem_script_curado_o_relatorio_diz_isso(tmp_path):
    evento, _ = _evento(tmp_path)
    arquivos = gerar_relatorio([evento], None, tmp_path / "rel")
    assert json.loads(arquivos.json.read_text(encoding="utf-8"))["curas"][0]["status"] == "desativado"


def test_descricao_nao_inclui_o_texto_de_campos_de_formulario():
    campo = {"tag": "input", "type": "password", "text": "minha-senha-secreta", "label": "Senha",
             "attrs": {"id": "senha", "name": "senha"}}
    botao = {"tag": "button", "type": "submit", "text": "Entrar", "label": None, "attrs": {"id": "ok"}}
    assert "text" not in descrever_elemento(campo)
    assert "minha-senha-secreta" not in json.dumps(descrever_elemento(campo))
    assert descrever_elemento(botao)["text"] == "Entrar"
    assert descrever_elemento(None) is None


# ---- o patch ---------------------------------------------------------------

pytestmark_git = pytest.mark.skipif(shutil.which("git") is None, reason="git nao encontrado")


@pytestmark_git
@pytest.mark.parametrize("conteudo", [
    'x = 1\nd.find_element(By.ID, "u").click()\ny = 2\n',
    'd.find_element(By.ID, "u").click()',  # sem quebra de linha no fim
])
def test_o_patch_aplica_e_gera_o_mesmo_arquivo_curado(tmp_path, conteudo):
    linha = conteudo.splitlines().index('d.find_element(By.ID, "u").click()') + 1
    evento, script = _evento(tmp_path, conteudo=conteudo, antigo=("id", "u"), novo=("id", "usuario"))
    evento.chamada = CallSite(str(script), linha, "<module>")
    resultado = gerar_scripts_curados([evento])
    arquivos = gerar_relatorio([evento], resultado, tmp_path / "rel")

    saida = subprocess.run(["git", "apply", str(arquivos.patch)], cwd=tmp_path, capture_output=True, text=True)
    assert saida.returncode == 0, saida.stderr
    # o git no Windows pode gravar CRLF (core.autocrlf); o que importa e o conteudo
    assert script.read_bytes().replace(b"\r\n", b"\n") == (tmp_path / "meu_script_curado.py").read_bytes()


# ---- Curador de ponta a ponta, sem navegador --------------------------------

@pytest.fixture
def pagina(driver_falso, make_fp, elemento):
    usuario = elemento("usuario", captura=PNG)
    senha = elemento("senha")  # sem captura: como um elemento fora da tela
    return driver_falso([
        (make_fp(type_="text", name="usuario", id="usuario", label="Usuário"), usuario),
        (make_fp(type_="password", name="senha", id="senha", label="Senha", text="valor-digitado"), senha),
    ])


def _falha(script_com):
    _, chamada = script_com("d.find_element(By.ID, 'usuario_antigo').send_keys('x')\n")
    return FindFailure("id", "usuario_antigo", "driver", "https://exemplo.test/login", chamada)


def test_curador_grava_o_relatorio_ao_sair(pagina, script_com, tmp_path):
    falha = _falha(script_com)
    with Curador(verbose=False, llm_client=llm_que_escolhe("usuario"), pasta_relatorio=tmp_path / "rel") as curador:
        assert curador._curar(pagina, falha, Exception()) is not None

    arquivos = curador.arquivos_do_relatorio
    assert arquivos is not None and arquivos.html.is_file()
    cura = json.loads(arquivos.json.read_text(encoding="utf-8"))["curas"][0]
    assert cura["metodo"] == "llm" and cura["justificativa"] == "llm falsa de teste"
    assert cura["tem_captura"] is True and cura["url"] == "https://exemplo.test/login"
    assert cura["elemento"]["id"] == "usuario"
    assert "data:image/png;base64," in arquivos.html.read_text(encoding="utf-8")


def test_elemento_sem_captura_nao_impede_a_cura(pagina, script_com, tmp_path):
    _, chamada = script_com("d.find_element(By.ID, 'senha_antiga').send_keys('x')\n")
    falha = FindFailure("id", "senha_antiga", "driver", "https://exemplo.test/login", chamada)
    with Curador(verbose=False, llm_client=llm_que_escolhe("senha"), pasta_relatorio=tmp_path / "rel") as curador:
        assert curador._curar(pagina, falha, Exception()) is not None
    cura = json.loads(curador.arquivos_do_relatorio.json.read_text(encoding="utf-8"))["curas"][0]
    assert cura["tem_captura"] is False
    assert "valor-digitado" not in curador.arquivos_do_relatorio.json.read_text(encoding="utf-8")


def test_sem_pasta_nao_gera_relatorio(pagina, script_com, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    with Curador(verbose=False, llm_client=llm_que_escolhe("usuario"), pasta_relatorio=None) as curador:
        curador._curar(pagina, _falha(script_com), Exception())
    assert curador.arquivos_do_relatorio is None
    assert not (tmp_path / "curador_relatorio").exists()


def test_sem_curas_nao_gera_relatorio(tmp_path):
    with Curador(verbose=False, pasta_relatorio=tmp_path / "rel") as curador:
        pass
    assert curador.arquivos_do_relatorio is None and not (tmp_path / "rel").exists()
