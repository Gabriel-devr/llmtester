"""
Relatorio da execucao: o que o Curador curou, com a evidencia para voce revisar sem abrir o codigo.

Grava numa pasta: relatorio.html (um arquivo so, com as capturas embutidas), relatorio.json e,
quando houve troca no script, curas.patch (diff pronto para `git apply`).
"""

import html
import json
import linecache
import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

_CAMPOS_COM_VALOR = {"input", "textarea", "select"}
_BASE64 = re.compile(r"[A-Za-z0-9+/]+={0,2}")


@dataclass
class ArquivosDoRelatorio:
    html: Path
    json: Path
    patch: Path | None


def descrever_elemento(fingerprint: dict | None) -> dict | None:
    """Resumo do elemento escolhido. Fica de fora o texto de campos de formulario: ali o "texto"
    e o que foi digitado, e pode ser uma senha."""
    if not fingerprint:
        return None
    attrs = fingerprint.get("attrs", {})
    resumo = {"tag": fingerprint.get("tag"), "type": fingerprint.get("type"), "label": fingerprint.get("label")}
    for nome in ("id", "name", "placeholder", "aria-label"):
        resumo[nome] = attrs.get(nome)
    if fingerprint.get("tag") not in _CAMPOS_COM_VALOR:
        resumo["text"] = (fingerprint.get("text") or "")[:80]
    return {k: v for k, v in resumo.items() if v}


def _status(evento, resultado) -> tuple[str, str]:
    if resultado is None:
        return "desativado", "a geracao do script curado esta desativada"
    if any(e is evento for e in resultado.aplicados):
        origem = Path(evento.chamada.file)
        return "trocado", str(origem.with_name(f"{origem.stem}_curado{origem.suffix}"))
    for e, motivo in resultado.pendentes:
        if e is evento:
            return "manual", motivo
    return "sem_troca", "o script curado nao tem uma troca para esta cura"


def _dados(numero: int, evento, resultado) -> dict:
    chamada = evento.chamada
    status, detalhe = _status(evento, resultado)
    codigo = linecache.getline(chamada.file, chamada.line).strip() if chamada else ""
    return {
        "numero": numero,
        "metodo": evento.metodo,
        "confianca": None if evento.confianca is None else round(evento.confianca, 3),
        "localizador_antigo": {"by": evento.antigo[0], "value": evento.antigo[1]},
        "localizador_novo": {"by": evento.novo[0], "value": evento.novo[1]} if evento.novo else None,
        "arquivo": chamada.file if chamada else None,
        "linha": chamada.line if chamada else None,
        "funcao": chamada.function if chamada else None,
        "codigo": codigo or None,
        "url": evento.url,
        "elemento": evento.elemento,
        "justificativa": evento.justificativa,
        "status": status,
        "detalhe": detalhe,
        "tem_captura": bool(evento.captura),
    }


def _e(valor) -> str:
    return html.escape(str(valor), quote=True)


_STATUS_TEXTO = {
    "trocado": ("Trocado no script curado", "ok"),
    "manual": ("Aplicar manualmente", "aviso"),
    "desativado": ("Script curado desativado", "neutro"),
    "sem_troca": ("Sem troca no script", "neutro"),
}


def _cartao(d: dict, captura: str | None) -> str:
    rotulo, classe = _STATUS_TEXTO[d["status"]]
    metodo = "decidido pela LLM" if d["metodo"] == "llm" else "por semelhanca"
    if d["confianca"] is not None:
        metodo += f" (confianca {d['confianca']:.2f})"
    antigo = f"{d['localizador_antigo']['by']} = {d['localizador_antigo']['value']!r}"
    if d["localizador_novo"]:
        novo = f"{d['localizador_novo']['by']} = {d['localizador_novo']['value']!r}"
        linha_nova = f'<div class="mais"><span>+</span><code>{_e(novo)}</code></div>'
    else:
        linha_nova = '<div class="mais"><span>+</span><em>nenhum localizador estavel foi encontrado para este elemento</em></div>'

    onde = ""
    if d["arquivo"]:
        onde = f'<p class="onde">{_e(Path(d["arquivo"]).name)}:{d["linha"]} em {_e(d["funcao"])}()</p>'
        if d["codigo"]:
            onde += f'<pre>{_e(d["codigo"])}</pre>'

    elemento = ""
    if d["elemento"]:
        itens = "".join(f"<dt>{_e(k)}</dt><dd>{_e(v)}</dd>" for k, v in d["elemento"].items())
        elemento = f"<dl>{itens}</dl>"
    imagem = ""
    if captura and _BASE64.fullmatch(captura):
        imagem = f'<img src="data:image/png;base64,{captura}" alt="Captura do elemento escolhido na cura {d["numero"]}">'
    justificativa = f'<p class="llm"><strong>Justificativa da LLM:</strong> {_e(d["justificativa"])}</p>' if d["justificativa"] else ""
    aviso = ""
    if d["metodo"] == "llm":
        aviso = '<p class="atencao">A LLM escolheu este elemento. Confira com cuidado se e o que o script queria.</p>'

    return f"""
<article class="cura {classe}">
  <header>
    <h2>Cura {d["numero"]}</h2>
    <span class="chip {classe}">{_e(rotulo)}</span>
  </header>
  <p class="metodo">{_e(metodo)}</p>
  {aviso}
  <div class="troca">
    <div class="menos"><span>&minus;</span><code>{_e(antigo)}</code></div>
    {linha_nova}
  </div>
  {onde}
  <h3>Elemento escolhido</h3>
  <div class="escolhido">{elemento}{imagem}</div>
  {justificativa}
  <p class="url">Pagina: {_e(d["url"] or "desconhecida")}</p>
  <p class="detalhe">{_e(d["detalhe"])}</p>
</article>"""


_CSS = """
:root{--bg:#f7f6f2;--fg:#1d1d1b;--mudo:#6b6a64;--card:#fff;--linha:#dedcd2;--ok:#1f7a45;--aviso:#9a5b00;--neutro:#555;
--mais:#e6f4ea;--menos:#fbe9e7;--cod:#f0eee6}
@media (prefers-color-scheme:dark){:root{--bg:#161614;--fg:#ecebe5;--mudo:#a3a198;--card:#1f1f1c;--linha:#33322d;--ok:#5fcf8b;
--aviso:#f0b35a;--neutro:#aaa;--mais:#173523;--menos:#3a1e1b;--cod:#2a2925}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.5 system-ui,sans-serif}
main{max-width:880px;margin:0 auto;padding:24px 16px 64px}
h1{margin:0 0 4px;font-size:1.6rem}h2{margin:0;font-size:1.1rem}h3{margin:20px 0 8px;font-size:.85rem;color:var(--mudo);
text-transform:uppercase;letter-spacing:.05em}
.sub{color:var(--mudo);margin:0 0 20px}.resumo{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 20px}
.resumo span,.chip{border:1px solid var(--linha);border-radius:999px;padding:2px 12px;font-size:.85rem;background:var(--card)}
.como{background:var(--card);border:1px solid var(--linha);border-radius:10px;padding:12px 16px;margin-bottom:24px}
.como ol{margin:6px 0 0;padding-left:20px}
.cura{background:var(--card);border:1px solid var(--linha);border-left:4px solid var(--neutro);border-radius:10px;
padding:16px;margin-bottom:16px}.cura.ok{border-left-color:var(--ok)}.cura.aviso{border-left-color:var(--aviso)}
.cura header{display:flex;justify-content:space-between;align-items:center;gap:8px}
.chip.ok{color:var(--ok);border-color:var(--ok)}.chip.aviso{color:var(--aviso);border-color:var(--aviso)}
.metodo,.url,.detalhe,.onde{color:var(--mudo);margin:4px 0;font-size:.9rem;word-break:break-word}
.atencao{margin:8px 0;padding:8px 12px;border-radius:8px;background:var(--menos);font-size:.9rem}
.troca{margin:12px 0;border:1px solid var(--linha);border-radius:8px;overflow:hidden;font-family:ui-monospace,Consolas,monospace;
font-size:.9rem}.troca div{display:flex;gap:10px;padding:6px 10px;overflow-x:auto}.mais{background:var(--mais)}.menos{background:var(--menos)}
code,pre{font-family:ui-monospace,Consolas,monospace;font-size:.9rem}pre{background:var(--cod);border-radius:8px;padding:8px 12px;
overflow-x:auto;margin:6px 0}
.escolhido{display:flex;flex-wrap:wrap;gap:16px;align-items:flex-start}
dl{margin:0;display:grid;grid-template-columns:auto 1fr;gap:2px 12px;font-size:.9rem}dt{color:var(--mudo)}dd{margin:0;word-break:break-word}
img{max-width:100%;border:1px solid var(--linha);border-radius:6px;background:#fff}
.llm{margin:12px 0 0;font-size:.9rem}
"""


def _pagina(dados: list[dict], capturas: list[str | None], agora: datetime, patch: Path | None, resumo: dict) -> str:
    cartoes = "".join(_cartao(d, c) for d, c in zip(dados, capturas))
    if patch:
        passo_patch = f'<li>Para aplicar as trocas: <code>git apply "{_e(patch)}"</code> (na pasta do script).</li>'
    else:
        passo_patch = "<li>Nenhuma troca automatica foi possivel: aplique as correcoes a mao.</li>"
    return f"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Relatorio do Curador</title><style>{_CSS}</style></head>
<body><main>
<h1>Relatorio do Curador</h1>
<p class="sub">{resumo["curas"]} cura(s) em {_e(agora.strftime("%d/%m/%Y %H:%M"))}</p>
<div class="resumo"><span>{resumo["trocadas"]} trocada(s) no script</span><span>{resumo["manuais"]} para aplicar a mao</span><span>{resumo["via_llm"]} decidida(s) pela LLM</span></div>
<section class="como"><strong>Como revisar</strong><ol>
<li>Compare a captura e a descricao do elemento escolhido com o que o seu script queria.</li>
<li>Estando certo, use o arquivo <code>_curado.py</code> ao lado do seu script.</li>
{passo_patch}
</ol></section>
{cartoes}
</main></body></html>
"""


def gerar_relatorio(eventos, resultado_script, pasta, agora: datetime | None = None) -> ArquivosDoRelatorio:
    """Grava o relatorio de `eventos` (curas) em `pasta`. `resultado_script` pode ser None."""
    agora = agora or datetime.now()
    pasta = Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)

    dados = [_dados(i, e, resultado_script) for i, e in enumerate(eventos, 1)]
    resumo = {
        "curas": len(dados),
        "trocadas": sum(d["status"] == "trocado" for d in dados),
        "manuais": sum(d["status"] == "manual" for d in dados),
        "via_llm": sum(d["metodo"] == "llm" for d in dados),
    }

    caminho_patch = None
    if resultado_script is not None and resultado_script.patch:
        caminho_patch = pasta / "curas.patch"
        caminho_patch.write_bytes(resultado_script.patch.encode("utf-8"))

    caminho_html, caminho_json = pasta / "relatorio.html", pasta / "relatorio.json"
    caminho_html.write_text(_pagina(dados, [e.captura for e in eventos], agora, caminho_patch.resolve() if caminho_patch else None, resumo),
                            encoding="utf-8")
    caminho_json.write_text(json.dumps(
        {"versao": 1, "gerado_em": agora.isoformat(timespec="seconds"), "resumo": resumo, "curas": dados,
         "patch": caminho_patch.name if caminho_patch else None},
        ensure_ascii=False, indent=2), encoding="utf-8")
    return ArquivosDoRelatorio(caminho_html, caminho_json, caminho_patch)
