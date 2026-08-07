"""
Buscador de Imóveis em Leilão - Cidade de São Paulo
=====================================================
Busca casas e apartamentos em leilão nos bairros configurados em
config.json, filtra pelo valor máximo definido e envia os resultados
novos por WhatsApp (via Twilio).

Como funciona:
1. Busca imóveis em alguns sites de leilão conhecidos.
2. Filtra por tipo (casa/apartamento), bairro e valor máximo — tudo
   configurável no arquivo config.json, sem precisar mexer neste código.
3. Compara com o que já foi enviado antes (arquivo enviados.json) para não
   repetir imóveis já reportados.
4. Envia uma mensagem de WhatsApp com os imóveis novos.

Este script é feito para rodar 1x por semana via agendador (cron, Task
Scheduler ou GitHub Actions — veja o README.md para instruções).
"""

import os
import re
import json
import unicodedata
from datetime import datetime

import requests
from bs4 import BeautifulSoup

# ==================== CONFIGURAÇÃO ====================
# Os filtros (tipo de imóvel, valor máximo e bairros) ficam no arquivo
# config.json, ao lado deste script — assim você edita seus alertas sem
# precisar mexer em código Python. Dá até pra editar direto pelo site do
# GitHub: abra o config.json no repositório, clique no ícone de lápis
# ("Edit this file"), altere e clique em "Commit changes".

CONFIG_FILE = os.path.join(os.path.dirname(__file__), "config.json")

CONFIG_PADRAO = {
    "tipos": ["apartamento", "casa"],
    "valor_maximo": 600_000,
    "bairros": [
        "jardim das vertentes",
        "vila sonia",
        "butanta",
        "bonfiglioli",
    ],
}


def carregar_config() -> dict:
    """Carrega os filtros do config.json. Se o arquivo não existir ou
    estiver com erro, usa os valores padrão definidos acima (e avisa)."""
    if not os.path.exists(CONFIG_FILE):
        print(f"⚠️  {CONFIG_FILE} não encontrado, usando filtros padrão.")
        return dict(CONFIG_PADRAO)
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            config = json.load(f)
        for chave, valor_padrao in CONFIG_PADRAO.items():
            config.setdefault(chave, valor_padrao)
        return config
    except (json.JSONDecodeError, OSError) as e:
        print(f"⚠️  Erro ao ler {CONFIG_FILE} ({e}), usando filtros padrão.")
        return dict(CONFIG_PADRAO)


_config = carregar_config()
TIPOS = [t.lower() for t in _config["tipos"]]       # tipos de imóvel que interessam
VALOR_MAXIMO = _config["valor_maximo"]               # lance inicial máximo em R$
BAIRROS = [b.lower() for b in _config["bairros"]]    # bairros de interesse

# Credenciais do Twilio (defina como variáveis de ambiente, nunca no código)
TWILIO_ACCOUNT_SID = os.environ.get("TWILIO_ACCOUNT_SID")
TWILIO_AUTH_TOKEN = os.environ.get("TWILIO_AUTH_TOKEN")
TWILIO_WHATSAPP_FROM = os.environ.get("TWILIO_WHATSAPP_FROM")  # ex: "whatsapp:+14155238886"
WHATSAPP_TO = os.environ.get("WHATSAPP_TO")                    # ex: "whatsapp:+5511999999999"

HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; LeilaoBot/1.0; +https://example.com)"}

STATE_FILE = os.path.join(os.path.dirname(__file__), "enviados.json")
# ========================================================


def carregar_enviados() -> set:
    """Carrega os links de imóveis já enviados anteriormente."""
    if os.path.exists(STATE_FILE):
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            return set(json.load(f))
    return set()


def salvar_enviados(enviados: set) -> None:
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(sorted(enviados), f, ensure_ascii=False, indent=2)


def extrair_valor(texto: str):
    """Extrai um valor em reais de uma string como 'R$ 542.214,00'."""
    if not texto:
        return None
    match = re.search(r"R\$\s*([\d.,]+)", texto)
    if not match:
        return None
    valor_str = match.group(1).replace(".", "").split(",")[0]
    try:
        return float(valor_str)
    except ValueError:
        return None


def normalizar(texto: str) -> str:
    """Remove acentos e deixa em minúsculas, para facilitar comparação
    (ex: 'Vila Sônia' e 'vila sonia' viram a mesma coisa)."""
    sem_acento = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode("ascii")
    return sem_acento.lower()


def bate_filtro(titulo: str, valor, endereco: str = "") -> bool:
    texto_completo = normalizar(f"{titulo} {endereco}")

    tipo_ok = any(t in texto_completo for t in TIPOS)
    valor_ok = (valor is None) or (valor <= VALOR_MAXIMO)
    bairro_ok = any(normalizar(b) in texto_completo for b in BAIRROS)

    return tipo_ok and valor_ok and bairro_ok


# ==================== FONTES DE BUSCA ====================
# Em vez de escrever uma função separada para cada site, os sites ficam
# "cadastrados" na lista SITES abaixo. Cada item descreve como encontrar
# os imóveis naquele site (seletores CSS de card, título, preço e
# endereço). A função genérica `buscar_site()` usa esse cadastro.
#
# ATENÇÃO: sites de leilão mudam de layout com frequência, e alguns dos
# sites abaixo não puderam ser testados ao vivo (o ambiente que gerou este
# script não tem acesso a esses domínios). Se um site não retornar nada,
# é bem provável que os seletores precisem de ajuste — veja o README.md,
# seção "Sobre as fontes de busca", para o passo a passo de como corrigir.
#
# Para adicionar um novo site, copie um bloco abaixo e ajuste os campos.

SITES = [
    {
        "nome": "Mega Leilões",
        "url": "https://www.megaleiloes.com.br/imoveis/sp/sao-paulo",
        "base_url": "https://www.megaleiloes.com.br",
        "seletor_card": "div.card-item, div.property-card, li.lote-item, article",
        "seletor_titulo": "h2, h3, .card-title, .lote-title",
        "seletor_preco": ".preco, .price, .valor",
        "seletor_endereco": ".endereco, .address, .localizacao, .location",
    },
    {
        "nome": "Viva Leilões",
        "url": "https://www.vivaleiloes.com.br/lotes?cidade=sao-paulo&estado=sp",
        "base_url": "https://www.vivaleiloes.com.br",
        "seletor_card": "div.lote-card, div.card, li.item-lote, article",
        "seletor_titulo": "h2, h3, .titulo",
        "seletor_preco": ".valor, .preco",
        "seletor_endereco": ".endereco, .address, .localizacao, .location",
    },
    {
        "nome": "Zukerman Leilões",
        "url": "https://www.zukerman.com.br/imoveis?estado=SP&cidade=Sao+Paulo",
        "base_url": "https://www.zukerman.com.br",
        "seletor_card": "div.card, div.lote, li.lote-item, article",
        "seletor_titulo": "h2, h3, .titulo, .lote-title",
        "seletor_preco": ".valor, .preco, .price",
        "seletor_endereco": ".endereco, .address, .localizacao",
    },
    {
        "nome": "Frazão Leilões",
        "url": "https://www.frazaoleiloes.com.br/imoveis/sp/sao-paulo",
        "base_url": "https://www.frazaoleiloes.com.br",
        "seletor_card": "div.card, div.lote-card, li.lote, article",
        "seletor_titulo": "h2, h3, .titulo, .lote-title",
        "seletor_preco": ".valor, .preco, .price",
        "seletor_endereco": ".endereco, .address, .localizacao",
    },
    {
        "nome": "Sold Leilões",
        "url": "https://www.soldleiloes.com.br/imoveis?uf=SP&cidade=Sao+Paulo",
        "base_url": "https://www.soldleiloes.com.br",
        "seletor_card": "div.card, div.lote-card, li.lote, article",
        "seletor_titulo": "h2, h3, .titulo, .lote-title",
        "seletor_preco": ".valor, .preco, .price",
        "seletor_endereco": ".endereco, .address, .localizacao",
    },
    {
        "nome": "GL Leilões",
        "url": "https://www.glleiloes.com.br/leiloes?cidade=sao-paulo&uf=sp",
        "base_url": "https://www.glleiloes.com.br",
        "seletor_card": "div.card, div.lote-card, li.lote, article",
        "seletor_titulo": "h2, h3, .titulo, .lote-title",
        "seletor_preco": ".valor, .preco, .price",
        "seletor_endereco": ".endereco, .address, .localizacao",
    },
    {
        "nome": "WebLeilões",
        "url": "https://www.webleiloes.com.br/imoveis/sp/sao-paulo",
        "base_url": "https://www.webleiloes.com.br",
        "seletor_card": "div.card, div.lote-card, li.lote, article",
        "seletor_titulo": "h2, h3, .titulo, .lote-title",
        "seletor_preco": ".valor, .preco, .price",
        "seletor_endereco": ".endereco, .address, .localizacao",
    },
    {
        "nome": "Leiloaria Smart",
        "url": "https://leiloariasmart.com.br/imoveis?cidade=sao-paulo&uf=sp",
        "base_url": "https://leiloariasmart.com.br",
        "seletor_card": "div.card, div.imovel-card, li.imovel, article",
        "seletor_titulo": "h2, h3, .titulo",
        "seletor_preco": ".valor, .preco, .price",
        "seletor_endereco": ".endereco, .address, .localizacao",
    },
    {
        "nome": "Sodré Santoro",
        "url": "https://www.sodresantoro.com.br/imoveis?estado=SP&cidade=Sao+Paulo",
        "base_url": "https://www.sodresantoro.com.br",
        "seletor_card": "div.card, div.lote-card, li.lote, article",
        "seletor_titulo": "h2, h3, .titulo, .lote-title",
        "seletor_preco": ".valor, .preco, .price",
        "seletor_endereco": ".endereco, .address, .localizacao",
    },
    {
        "nome": "Biasi Leilões",
        "url": "https://www.biasileiloes.com.br/imoveis/sp/sao-paulo",
        "base_url": "https://www.biasileiloes.com.br",
        "seletor_card": "div.card, div.lote-card, li.lote, article",
        "seletor_titulo": "h2, h3, .titulo, .lote-title",
        "seletor_preco": ".valor, .preco, .price",
        "seletor_endereco": ".endereco, .address, .localizacao",
    },
    {
        "nome": "Lance Já Leilões",
        "url": "https://www.lancejaleiloes.com.br/imoveis?estado=SP&cidade=Sao+Paulo",
        "base_url": "https://www.lancejaleiloes.com.br",
        "seletor_card": "div.card, div.lote-card, li.lote, article",
        "seletor_titulo": "h2, h3, .titulo, .lote-title",
        "seletor_preco": ".valor, .preco, .price",
        "seletor_endereco": ".endereco, .address, .localizacao",
    },
    {
        "nome": "Leilão Imóvel",
        "url": "https://www.leilaoimovel.com.br/leilao-de-imovel/sp/sao-paulo",
        "base_url": "https://www.leilaoimovel.com.br",
        "seletor_card": "div.card, div.imovel-card, li.imovel, article",
        "seletor_titulo": "h2, h3, .titulo",
        "seletor_preco": ".valor, .preco, .price",
        "seletor_endereco": ".endereco, .address, .localizacao",
    },
]


def buscar_site(site: dict) -> list:
    """Busca imóveis em um site cadastrado em SITES, aplica o filtro
    (tipo, valor, bairro) e devolve a lista de imóveis encontrados."""
    imoveis = []
    try:
        resp = requests.get(site["url"], headers=HEADERS, timeout=20)
        resp.raise_for_status()
    except requests.RequestException as e:
        print(f"[{site['nome']}] Erro ao acessar: {e}")
        return imoveis

    soup = BeautifulSoup(resp.text, "html.parser")
    cards = soup.select(site["seletor_card"])

    for card in cards:
        titulo_el = card.select_one(site["seletor_titulo"])
        preco_el = card.select_one(site["seletor_preco"])
        endereco_el = card.select_one(site["seletor_endereco"])
        link_el = card.select_one("a")
        if not titulo_el or not link_el:
            continue

        titulo = titulo_el.get_text(strip=True)
        link = link_el.get("href", "")
        if link and not link.startswith("http"):
            link = site["base_url"] + link

        preco_texto = preco_el.get_text(strip=True) if preco_el else ""
        valor = extrair_valor(preco_texto)
        endereco = endereco_el.get_text(strip=True) if endereco_el else ""

        if not bate_filtro(titulo, valor, endereco):
            continue

        imoveis.append({
            "fonte": site["nome"],
            "titulo": titulo,
            "valor": valor,
            "link": link,
        })
    return imoveis


def buscar_todas_fontes() -> list:
    """Roda a busca em todos os sites cadastrados em SITES e junta os
    resultados. Se um site der erro, os outros continuam normalmente."""
    imoveis = []
    for site in SITES:
        imoveis += buscar_site(site)
    return imoveis


# ==================== MENSAGEM E ENVIO ====================

def formatar_valor(valor) -> str:
    if valor is None:
        return "valor não informado"
    return f"R$ {valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def montar_mensagem(imoveis: list) -> str:
    data_hoje = datetime.now().strftime("%d/%m/%Y")
    bairros_fmt = ", ".join(b.title() for b in BAIRROS)

    if not imoveis:
        return (
            f"🏠 *Buscador de Leilões - São Paulo* ({data_hoje})\n\n"
            "Nenhum imóvel novo encontrado esta semana dentro do seu filtro "
            f"(casa/apartamento até R$ {VALOR_MAXIMO:,.0f} nos bairros: "
            f"{bairros_fmt}).".replace(",", ".")
        )

    linhas = [
        f"🏠 *Buscador de Leilões - São Paulo* ({data_hoje})",
        f"Bairros: {bairros_fmt}",
        f"Encontrados {len(imoveis)} imóvel(is) novo(s):\n",
    ]
    for i, im in enumerate(imoveis, 1):
        linhas.append(
            f"{i}. *{im['titulo']}*\n"
            f"   💰 {formatar_valor(im['valor'])}\n"
            f"   🔗 {im['link']}\n"
            f"   📍 Fonte: {im['fonte']}\n"
        )
    return "\n".join(linhas)


def enviar_whatsapp(mensagem: str) -> None:
    if not all([TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_WHATSAPP_FROM, WHATSAPP_TO]):
        print("⚠️  Credenciais do Twilio não configuradas (veja README.md).")
        print("Mensagem que seria enviada:\n")
        print(mensagem)
        return

    from twilio.rest import Client
    client = Client(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN)

    # WhatsApp tem limite prático de caracteres por mensagem; dividimos se
    # a mensagem ficar muito longa.
    limite = 1500
    partes = [mensagem[i:i + limite] for i in range(0, len(mensagem), limite)] or [mensagem]
    for parte in partes:
        client.messages.create(
            from_=TWILIO_WHATSAPP_FROM,
            to=WHATSAPP_TO,
            body=parte,
        )
    print(f"✅ Mensagem enviada em {len(partes)} parte(s).")


# ==================== EXECUÇÃO PRINCIPAL ====================

def main():
    enviados = carregar_enviados()

    todos_imoveis = buscar_todas_fontes()
    novos = [im for im in todos_imoveis if im["link"] and im["link"] not in enviados]

    mensagem = montar_mensagem(novos)
    enviar_whatsapp(mensagem)

    for im in novos:
        enviados.add(im["link"])
    salvar_enviados(enviados)


if __name__ == "__main__":
    main()
