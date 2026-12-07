"""
Curador: liga as pecas da cura. Uso: `python -m core seu_script.py` ou `with Curador(...)`.

Em uma falha: lembrete (ja curado nesta execucao) -> alvo -> candidatos -> matcher
(aceita se nota x evidencia >= limiar e sem ambiguidade) -> LLM. Sem cura, o erro
original sobe. Ao sair do with, grava teste_curado.py de cada script com cura e um
relatorio (HTML, JSON e patch) para revisar o que foi curado.
"""

from dataclasses import dataclass
from pathlib import Path

from selenium.common.exceptions import NoSuchElementException

from core.alvo import acao_da_chamada, compativel_com_acao, fingerprint_do_localizador
from core.dom_capture import capture_candidates, capture_fingerprint, seletor_candidatos
from core.interceptor import CallSite, FindFailure, Interceptor
from core.llm_client import LLMClient
from core.llm_healer import curar as curar_com_llm
from core.localizador import melhor_localizador
from core.matcher import evidencia, melhor_candidato
from core.relatorio import ArquivosDoRelatorio, descrever_elemento, gerar_relatorio
from core.script_curado import ResultadoScript, gerar_scripts_curados


@dataclass
class EventoDeCura:
    localizador: str
    metodo: str
    confianca: float | None
    antigo: tuple[str, str]
    novo: tuple[str, str] | None
    chamada: CallSite | None
    # evidencia para o relatorio
    url: str | None = None
    elemento: dict | None = None  # resumo do elemento escolhido (sem o texto de campos de formulario)
    justificativa: str | None = None  # a explicacao da LLM, quando foi ela quem decidiu
    captura: str | None = None  # PNG do elemento escolhido, em base64


class Curador:
    def __init__(
        self,
        llm_client: LLMClient | None = None,
        contexto: str | None = None,
        limiar_confianca: float = 0.6,
        gerar_script_curado: bool = True,
        verbose: bool = True,
        pasta_relatorio: str | Path | None = "curador_relatorio",
    ):
        self.llm_client = llm_client
        self.contexto = contexto
        self.limiar_confianca = limiar_confianca
        self.gerar_script_curado = gerar_script_curado
        self.verbose = verbose
        self.pasta_relatorio = pasta_relatorio  # None: nao gera o relatorio
        self.eventos: list[EventoDeCura] = []
        self.script_curado: ResultadoScript | None = None
        self.arquivos_do_relatorio: ArquivosDoRelatorio | None = None
        self._interceptor: Interceptor | None = None
        self._curados: dict[tuple, tuple[str, str]] = {}

    def __enter__(self) -> "Curador":
        self._interceptor = Interceptor(on_failure=self._curar, verbose=self.verbose)
        self._interceptor.install()
        return self

    def __exit__(self, *exc_info) -> bool:
        self._interceptor.uninstall()
        if self.gerar_script_curado and self.eventos:
            try:
                self.script_curado = gerar_scripts_curados(self.eventos)
                for linha in self.script_curado.linhas():
                    self._log(linha)
            except Exception as erro:
                self._log(f"nao foi possivel gerar o script curado: {erro}")
        if self.pasta_relatorio and self.eventos:
            try:
                self.arquivos_do_relatorio = gerar_relatorio(self.eventos, self.script_curado, self.pasta_relatorio)
                self._log(f"relatorio: {self.arquivos_do_relatorio.html.resolve()}")
                if self.arquivos_do_relatorio.patch:
                    self._log(f"patch: {self.arquivos_do_relatorio.patch.resolve()}")
            except Exception as erro:
                self._log(f"nao foi possivel gerar o relatorio: {erro}")
        return False

    def relatorio(self) -> str:
        if not self.eventos:
            return "[curador] nenhuma cura foi necessaria."
        linhas = [f"[curador] {len(self.eventos)} cura(s):"]
        for i, e in enumerate(self.eventos, 1):
            nota = f" confianca={e.confianca:.2f}" if e.confianca is not None else ""
            novo = f" => {e.novo[0]}={e.novo[1]!r}" if e.novo else ""
            linhas.append(f"  {i}. {e.localizador} -> via '{e.metodo}'{nota}{novo}")
        return "\n".join(linhas)

    def _curar(self, alvo, falha: FindFailure, exc: Exception):
        driver = alvo if hasattr(alvo, "current_url") else alvo.parent

        elemento = self._curar_pelo_lembrete(driver, falha)
        if elemento is not None:
            return elemento

        esperado = fingerprint_do_localizador(falha.by, falha.value)
        acao = acao_da_chamada(falha.call_site)
        candidatos = [
            c for c in capture_candidates(driver, seletor_candidatos(esperado["tag"] if esperado else None))
            if compativel_com_acao(acao, c[0])
        ]

        if esperado is not None:
            melhor = melhor_candidato(esperado, candidatos)
            if melhor is not None:
                confianca = melhor.pontuacao * evidencia(esperado)
                if confianca >= self.limiar_confianca and not melhor.ambigua:
                    return self._concluir(driver, falha, melhor.elemento, "similaridade", confianca)

        info = {}
        elemento = curar_com_llm(
            self.llm_client, self.contexto, falha.by, falha.value, acao, candidatos, info,
        )
        if elemento is not None:
            return self._concluir(driver, falha, elemento, "llm", None, info.get("justificativa"))
        return None

    def _curar_pelo_lembrete(self, driver, falha: FindFailure):
        novo = self._curados.get((falha.url, falha.scope, falha.by, falha.value))
        if novo is None:
            return None
        try:
            return driver.find_element(*novo)
        except NoSuchElementException:
            return None

    def _concluir(self, driver, falha: FindFailure, elemento, metodo: str, confianca: float | None,
                  justificativa: str | None = None):
        novo, descricao = None, None
        try:
            fingerprint = capture_fingerprint(driver, elemento)
            descricao = descrever_elemento(fingerprint)
            novo = melhor_localizador(driver, elemento, fingerprint)
        except Exception as erro:
            self._log(f"nao foi possivel gerar um localizador novo: {erro}")
        if novo:
            self._curados[(falha.url, falha.scope, falha.by, falha.value)] = novo

        self.eventos.append(EventoDeCura(
            f"{falha.by}={falha.value!r}", metodo, confianca,
            (falha.by, falha.value), novo, falha.call_site,
            url=falha.url, elemento=descricao, justificativa=justificativa,
            captura=self._capturar(elemento) if self.pasta_relatorio else None,
        ))
        nota = f"{confianca:.2f}" if confianca is not None else "n/d"
        self._log(f"curado via '{metodo}' (confianca={nota})")
        return elemento

    def _capturar(self, elemento) -> str | None:
        """PNG do elemento escolhido; elementos fora da tela ou sem tamanho nao tem captura."""
        try:
            return elemento.screenshot_as_base64
        except Exception:
            return None

    def _log(self, msg) -> None:
        if self.verbose:
            print(f"  [curador] {msg}")
