"""Dublês e utilitários dos testes (importados por conftest e pelos testes)."""

import json


def fingerprint(tag="input", type_=None, text="", label=None, **attrs):
    """Descrição de um elemento, no mesmo formato que dom_capture devolve."""
    return {"tag": tag, "type": type_, "text": text, "label": label, "attrs": attrs, "visible": True}


class ElementoFalso:
    def __init__(self, nome: str, captura: str | None = None):
        self.nome = nome
        self.captura = captura

    @property
    def screenshot_as_base64(self):
        if self.captura is None:
            raise RuntimeError("elemento sem captura")  # como um elemento fora da tela
        return self.captura

    def __repr__(self) -> str:
        return f"<{self.nome}>"


class DriverFalso:
    """Imita só o que o Curador usa do driver: página atual, captura de elementos e busca."""

    def __init__(self, elementos: list[tuple[dict, ElementoFalso]], url="https://exemplo.test/pagina"):
        self.elementos = elementos
        self.current_url = url

    def execute_script(self, script, argumento):
        if isinstance(argumento, ElementoFalso):
            return next(fp for fp, el in self.elementos if el is argumento)
        return [{"fingerprint": fp, "node": el} for fp, el in self.elementos]

    def find_elements(self, by, value):
        return [el for fp, el in self.elementos if _casa(fp, by, value)]

    def find_element(self, by, value):
        from selenium.common.exceptions import NoSuchElementException
        achados = self.find_elements(by, value)
        if not achados:
            raise NoSuchElementException(f"{by}={value}")
        return achados[0]


def _casa(fp: dict, by: str, value: str) -> bool:
    attrs = fp["attrs"]
    if by == "id":
        return attrs.get("id") == value
    if by == "name":
        return attrs.get("name") == value
    if by == "css selector":
        for atributo in ("data-testid", "name", "aria-label", "placeholder"):
            if value == f'{fp["tag"]}[{atributo}="{attrs.get(atributo)}"]':
                return True
        return False
    if by == "xpath":
        return value == f'//{fp["tag"]}[normalize-space()=\'{fp["text"]}\']'
    return False


def candidato_por_prompt(prompt: str) -> list[dict]:
    """Extrai do prompt da LLM a lista de candidatos numerados."""
    resto = prompt[prompt.index("Candidatos encontrados"):]
    return json.loads(resto[resto.index("["):resto.rindex("]") + 1])


def llm_que_escolhe(id_do_elemento: str, registro: dict | None = None):
    """LLM falsa: escolhe o candidato cujo id é o dado (por ele, não por posição)."""

    def _llm(prompt: str) -> str:
        itens = candidato_por_prompt(prompt)
        if registro is not None:
            registro["prompt"], registro["itens"] = prompt, itens
        escolhido = next((i["indice"] for i in itens if i["attrs"].get("id") == id_do_elemento), None)
        return json.dumps({"indice": escolhido, "justificativa": "llm falsa de teste"})

    return _llm
