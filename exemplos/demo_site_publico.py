"""
Exemplo para ver o Curador funcionando num site publico de pratica (the-internet.herokuapp.com).

Os localizadores abaixo estao ERRADOS DE PROPOSITO, como se o site tivesse mudado. O script so digita
um valor de teste nos campos; nao faz login nem envia o formulario.

    curador exemplos/demo_site_publico.py
    curador --contexto "Pagina de login de teste" exemplos/demo_site_publico.py   (com GROQ_API_KEY ou GEMINI_API_KEY)

- Cura 1 (semelhanca): o CSS descreve bem o campo de senha, so o `name` esta errado. Nao precisa de LLM.
- Cura 2 (LLM): um `id` que nao existe diz pouco; sem chave de LLM o script para aqui, com o erro original.

Se o Chrome nao iniciar, aponte um chrome.exe com a variavel CURADOR_TESTE_CHROME.
"""

import os

from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By

opcoes = Options()
opcoes.add_argument("--headless=new")  # tire esta linha para ver o navegador abrir
if os.environ.get("CURADOR_TESTE_CHROME"):
    opcoes.binary_location = os.environ["CURADOR_TESTE_CHROME"]

navegador = webdriver.Chrome(options=opcoes)
try:
    navegador.get("https://the-internet.herokuapp.com/login")
    navegador.find_element(By.CSS_SELECTOR, 'input[type="password"][name="passwd"]').send_keys("valor-de-teste")
    navegador.find_element(By.ID, "usuario").send_keys("valor-de-teste")
    print("Script terminou sem erro.")
finally:
    navegador.quit()
