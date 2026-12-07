# Curador

Conserta automações Selenium que quebraram. Você entrega o seu script `.py`, e a
ferramenta devolve uma cópia corrigida. O seu script não precisa mudar.

## O problema

O site mudou (um `id` trocado, um botão renomeado, uma tag diferente) e a sua
automação passou a falhar com `NoSuchElementException`, mesmo com o sistema
funcionando. Em vez de caçar cada localizador à mão, você roda o script pelo
Curador.

## Como usar

**1. Instale (uma vez).**

```bash
git clone <este-repositorio>
cd <este-repositorio>
pip install -r requirements.txt
```

**2. (Opcional) Dê uma chave de LLM.** Ela ajuda quando só a semelhança não decide.
O Groq e o Gemini têm plano gratuito. Defina no terminal:

```powershell
$env:GROQ_API_KEY = "sua-chave"      # ou GEMINI_API_KEY
```

Se o Gemini responder `404 ... model ... not found`, o modelo padrão saiu do ar para a
sua chave. Escolha outro com `$env:GEMINI_MODEL = "nome-do-modelo"`.

Cuidado ao compartilhar prints ou logs do terminal: esse comando mostra a chave.
Se ela vazar, revogue e crie outra.

**3. Rode o seu script pelo Curador.** Dentro da pasta do projeto:

```bash
python -m core caminho/do/seu_script.py
```

É só isso. O script roda normalmente. Quando um localizador falha, o Curador acha
o elemento certo e a execução continua. No final, ele grava
`seu_script_curado.py` ao lado do original, com os localizadores corrigidos.

## O que você recebe

```
[interceptor] falha: [id='username'] escopo=driver <- seu_script.py:12 em <module>()
  [curador] curado via 'llm'
  [curador] script curado: seu_script_curado.py (1 localizador(es) trocado(s))
[curador] 1 cura(s):
  1. id='username' -> via 'llm' => id='usuario'
```

Compare o `seu_script_curado.py` com o original. Se estiver certo, passe a usá-lo.

## O relatório

Sempre que há cura, o Curador grava a pasta `curador_relatorio/` (já ignorada pelo git) para você
revisar sem abrir o código:

- **`relatorio.html`**: um arquivo só, que abre offline. Cada cura mostra o localizador antigo e o
  novo, a linha do seu script, a **captura do elemento escolhido**, a descrição dele e, quando foi a
  LLM que decidiu, a justificativa dela.
- **`relatorio.json`**: os mesmos dados, para outras ferramentas (sem as imagens).
- **`curas.patch`**: as trocas em formato de diff. Na pasta do script, `git apply caminho/curas.patch`
  aplica no original, em vez de usar o `_curado.py`.

O relatório pode conter capturas da sua página e o endereço dela. Não o compartilhe se a página tiver
dados sensíveis.

Se o script estiver espalhado em vários arquivos (por exemplo, páginas em módulos
separados), você recebe um `_curado.py` para cada arquivo que teve localizador
curado.

## Opções

Vão antes do nome do script:

```bash
python -m core --contexto "Login no SIGAA da UFBA" seu_script.py
```

| Opção | Para que serve |
|---|---|
| `--contexto "frase"` | Uma frase sobre o que a automação faz. Ajuda a LLM a decidir. |
| `--llm groq` ou `--llm gemini` | Qual LLM usar. Padrão: a que tiver chave definida. |
| `--limiar 0.6` | Confiança mínima para dispensar a LLM. |
| `--sem-script-curado` | Não grava o arquivo `_curado.py`. |
| `--relatorio PASTA` | Onde gravar o relatório. Padrão: `curador_relatorio`. |
| `--sem-relatorio` | Não gera o relatório. |

## Como funciona, em poucas linhas

1. O Curador roda o seu script **no mesmo processo dele**, com o Selenium já
   preparado, e observa os `find_element` que falham, inclusive os de dentro de
   `WebDriverWait`. O seu código não sabe que está sendo observado.
2. Do localizador quebrado, ele deduz o que o elemento era (tag, texto, tipo,
   atributos) e compara com os elementos da página atual.
3. Se um candidato é claramente o melhor, usa esse. Se há empate ou o localizador
   diz pouco, pergunta à LLM.
4. Sem certeza e sem LLM, ele não chuta: o erro original aparece.
5. Ao final, grava a cópia corrigida do script.

## O que ele não faz

- **Não garante que a cura está certa.** Revise sempre o arquivo curado.
- **Só cobre `find_element`** (um elemento), não `find_elements`.
- **Não serve para testes que verificam ausência.** Um teste que afirma que algo
  *não existe* pode ser curado para outro elemento.
- **Só troca localizadores escritos como texto**, como `By.ID, "username"` ou
  `'id', 'username'` (o tipo também pode ser texto, e o estilo do seu código é
  mantido). Os que estão em variáveis ou montados com f-strings aparecem na saída
  como "aplicar manualmente".
- **Ignora campos `hidden` e elementos que não aceitam a ação.** Se o seu script faz
  `clear()` ou `send_keys()`, radios, checkboxes, botões e links não são candidatos.
- **Um localizador só com `id` quase sempre depende da LLM**, porque a semelhança
  sozinha tem pouca informação para decidir.
- **Sem chave de LLM, só cura o que a semelhança resolve com segurança.**

## Privacidade

A LLM recebe o localizador, a frase de `--contexto`, o nome da ação do teste
(`click`, `send_keys`, nunca os argumentos) e a descrição dos elementos da página
(tag, tipo, texto, rótulo, atributos). O texto de campos de formulário pode incluir
o que já foi digitado neles. Não use uma LLM em páginas com dados que não possam
sair da sua máquina, e mantenha senhas fora do `--contexto`.

## Para quem prefere usar dentro do código

```python
from core.curador import Curador
from core.adapters.groq_adapter import groq_client

with Curador(llm_client=groq_client(), contexto="Login no SIGAA da UFBA"):
    driver.find_element(By.NAME, "user.login").send_keys(usuario)
```

## Para suítes com pytest

Coloque isto no `conftest.py`. Os testes não mudam, e o `_curado.py` de cada arquivo
de teste sai no final da sessão:

```python
import pytest
from core.curador import Curador

@pytest.fixture(scope="session", autouse=True)
def curador():
    with Curador(contexto="Frase sobre o que os testes fazem") as c:
        yield c
```

## Usar outra LLM

Crie um arquivo em `core/adapters/` com uma função que receba o prompt (texto) e
devolva a resposta (texto):

```python
from core.llm_client import LLMClient

def meu_provedor_client(api_key=None) -> LLMClient:
    def _chamar(prompt: str) -> str:
        ...  # chame o seu provedor e devolva o texto da resposta
    return _chamar
```


## Para quem desenvolve

```bash
pip install -e ".[dev]"
pytest                    # rapido e offline (79 testes)
pytest -m integracao      # usa Chrome e o site publico the-internet.herokuapp.com (precisa de internet)
```

Para ver o Curador funcionando num site público de prática, com localizadores errados de propósito
(só digita um valor de teste, não faz login):

```bash
curador exemplos/demo_site_publico.py        # sem LLM: cura o que a semelhança resolve e para no resto
curador --contexto "Página de login de teste" exemplos/demo_site_publico.py   # com GROQ_API_KEY ou GEMINI_API_KEY
```

Depois abra `curador_relatorio/relatorio.html`.

Os testes de integração só digitam um valor de teste num campo; nenhum faz login. Se o Chrome
não iniciar, eles são pulados, e `CURADOR_TESTE_CHROME` aponta um `chrome.exe` específico
(`CURADOR_TESTE_NO_SANDBOX=1` ajuda em containers de CI).
