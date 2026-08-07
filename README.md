# Buscador de Leilões — Bairros perto de você (São Paulo)

Esse projeto busca casas e apartamentos em leilão nos bairros que você
configurar (por padrão: **Jardim das Vertentes, Vila Sônia, Butantã e
Bonfiglioli**), filtra pelo valor máximo do lance inicial e te avisa por
WhatsApp toda semana com os imóveis novos.

## O que você precisa configurar (uma vez só)

### 1. Conta no Twilio (para enviar WhatsApp)

O WhatsApp não permite envio automático sem passar por um provedor
autorizado. O Twilio tem um "sandbox" gratuito, perfeito para uso pessoal:

1. Crie uma conta em https://www.twilio.com/try-twilio (tem crédito grátis).
2. No painel, vá em **Messaging > Try it out > Send a WhatsApp message**.
3. Você verá um número do tipo `whatsapp:+14155238886` e um código como
   `join palavra-chave`.
4. No seu WhatsApp, mande esse `join palavra-chave` para aquele número.
   Isso "conecta" o seu WhatsApp ao sandbox (precisa repetir a cada ~72h
   de inatividade — se quiser algo permanente, dá pra migrar depois para
   um número Twilio pago, é bem barato).
5. Anote 4 valores, você vai usar como variáveis de ambiente / secrets:
   - `TWILIO_ACCOUNT_SID`
   - `TWILIO_AUTH_TOKEN`
   - `TWILIO_WHATSAPP_FROM` → algo como `whatsapp:+14155238886`
   - `WHATSAPP_TO` → o seu número no formato `whatsapp:+5511999999999`

### 2. Rodar automaticamente 1x por semana

Duas opções — escolha uma:

#### Opção A (recomendada): GitHub Actions — gratuito, roda na nuvem

Não precisa deixar seu computador ligado. O passo a passo completo de
como subir o projeto está na seção **"Como subir esse projeto no
GitHub"**, logo abaixo. Resumindo: você sobe os arquivos num repositório,
configura os 4 secrets do Twilio, e o workflow já configurado em
`.github/workflows/weekly.yml` cuida do resto (roda toda segunda-feira
às 08h, horário de Brasília).

#### Opção B: cron no seu próprio computador/servidor (Linux/Mac)

```bash
pip install -r requirements.txt

# defina as variáveis de ambiente (ou coloque num arquivo .env + biblioteca python-dotenv)
export TWILIO_ACCOUNT_SID="..."
export TWILIO_AUTH_TOKEN="..."
export TWILIO_WHATSAPP_FROM="whatsapp:+14155238886"
export WHATSAPP_TO="whatsapp:+5511999999999"

python buscador_leiloes.py
```

Para agendar 1x por semana, edite o crontab (`crontab -e`) e adicione:

```
0 8 * * 1 cd /caminho/para/leilao_buscador && /usr/bin/python3 buscador_leiloes.py
```

(No Windows, use o **Agendador de Tarefas** para rodar o script toda
segunda-feira.)

## Como subir esse projeto no GitHub

Você precisa disso porque é lá que o GitHub Actions vai rodar o script
automaticamente toda semana (Opção A, acima).

### Passo 0: criar uma conta no GitHub (se ainda não tiver)

Acesse https://github.com/signup e crie uma conta grátis.

### Passo 1: criar o repositório

1. Logado no GitHub, clique no **+** no canto superior direito → **New repository**.
2. Dê um nome, por exemplo `leilao-buscador` (pode marcar **Private** se
   não quiser que outras pessoas vejam).
3. **Não** marque a opção de criar `README.md` automaticamente (você já
   tem um).
4. Clique em **Create repository**.

### Passo 2: subir os arquivos — Opção fácil (sem usar comandos)

1. Na página do repositório recém-criado, clique no link **"uploading an
   existing file"** (ou vá em **Add file > Upload files**).
2. Arraste a pasta inteira `leilao_buscador` (com todos os arquivos:
   `buscador_leiloes.py`, `config.json`, `requirements.txt`, `README.md` e
   a pasta `.github`) para a área de upload do navegador.
   - Atenção: a pasta `.github/workflows/weekly.yml` é essencial — ela é o
     que faz o script rodar sozinho toda semana. Confira se ela também foi
     enviada (às vezes é preciso arrastar essa subpasta separadamente,
     dependendo do navegador).
3. Role até o final da página, escreva uma mensagem tipo "primeira versão"
   em **Commit changes**, e clique no botão verde **Commit changes**.

Pronto, o projeto já está no GitHub. Agora é só seguir o **Passo 3**
abaixo (configurar os secrets do Twilio) para ativar o envio automático.

### Passo 2 (alternativa): subir via linha de comando (git)

Se você já usa terminal/git, é mais rápido assim:

```bash
cd caminho/para/leilao_buscador
git init
git add .
git commit -m "primeira versão"
git branch -M main
git remote add origin https://github.com/SEU-USUARIO/leilao-buscador.git
git push -u origin main
```

(Troque `SEU-USUARIO` pelo seu nome de usuário do GitHub e
`leilao-buscador` pelo nome que você deu ao repositório.)

### Passo 3: configurar os secrets do Twilio

Isso é obrigatório para o WhatsApp funcionar (veja a seção "Conta no
Twilio" mais acima, se ainda não configurou):

1. No repositório, vá em **Settings** (aba no topo) → **Secrets and
   variables** (menu lateral) → **Actions**.
2. Clique em **New repository secret** e crie, um de cada vez, os 4
   valores: `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`,
   `TWILIO_WHATSAPP_FROM`, `WHATSAPP_TO`.

### Passo 4: testar

1. Vá na aba **Actions** do repositório.
2. Clique no workflow **"Buscador de Leilões Semanal"** na lista à
   esquerda.
3. Clique no botão **Run workflow** (canto direito) → **Run workflow**
   de novo para confirmar.
4. Aguarde alguns segundos/minutos e clique na execução que apareceu para
   ver os logs — é ali que você vê se algum site deu erro ou quantos
   imóveis foram encontrados.

Se tudo estiver certo, você recebe a mensagem no WhatsApp. Dali em diante,
ele roda sozinho toda segunda-feira, sem precisar fazer mais nada.

## Mudando os bairros / o filtro a qualquer momento

Os filtros ficam no arquivo **`config.json`**, separado do código. Você não
precisa entender Python para editar — é só um arquivo de texto simples:

```json
{
  "tipos": ["apartamento", "casa"],
  "valor_maximo": 600000,
  "bairros": [
    "jardim das vertentes",
    "vila sonia",
    "butanta",
    "bonfiglioli"
  ]
}
```

- **`tipos`**: quais tipos de imóvel você quer receber.
- **`valor_maximo`**: valor máximo do lance inicial, em reais (sem pontos
  nem vírgulas, ex: `600000` = R$ 600 mil).
- **`bairros`**: lista de bairros — o imóvel só é aceito se o título ou
  endereço mencionar pelo menos um deles. Não precisa se preocupar com
  acento ou maiúsculas.

### Como editar (dá pra fazer até pelo celular, sem computador)

1. Abra o repositório no GitHub (pelo navegador do celular ou computador).
2. Clique no arquivo `config.json`.
3. Clique no ícone de lápis (✏️ "Edit this file").
4. Adicione, remova ou troque bairros na lista (mantendo o formato com
   aspas e vírgulas — cada bairro entre aspas, separado por vírgula).
5. Role até o final da página e clique em **"Commit changes"**.

Pronto — na próxima execução semanal (ou se você rodar manualmente pela
aba Actions), o script já vai usar o filtro atualizado. Não precisa mexer
em mais nada nem reinstalar nada.

**Atenção:** como os bairros configurados são relativamente pequenos, é
normal que apareçam poucos imóveis (às vezes nenhum) em algumas semanas —
isso é esperado e não indica erro no script. Se quiser aumentar as chances
de achar algo, adicione bairros vizinhos na lista (ex: Morumbi, Rio
Pequeno, Jóquei Clube).

## Sobre as fontes de busca

O script já vem com **12 leiloeiros cadastrados**: Mega Leilões, Viva
Leilões, Zukerman Leilões, Frazão Leilões, Sold Leilões, GL Leilões,
WebLeilões, Leiloaria Smart, Sodré Santoro, Biasi Leilões, Lance Já
Leilões e Leilão Imóvel. Se um site não retornar imóveis (ou der erro), os
outros continuam funcionando normalmente — não trava o processo todo.

**Importante ser transparente:** os endereços e seletores desses sites
foram montados com base na estrutura pública deles, mas eu não consigo
testar cada um ao vivo daqui de onde gerei este script (sem acesso a esses
domínios). É bem provável que alguns precisem de um ajuste fino na
primeira execução real — principalmente a URL exata de busca e os
seletores CSS. O código já foi escrito para isso ser rápido de corrigir.

### Como ajustar um site que não está funcionando

1. Rode o script localmente (`python buscador_leiloes.py`) e veja no
   terminal quais sites deram erro ou retornaram 0 imóveis.
2. Abra o site num navegador, clique com o botão direito num anúncio de
   imóvel e escolha "Inspecionar".
3. Veja quais classes CSS envolvem o card do imóvel, o título, o preço e
   o endereço.
4. No arquivo `buscador_leiloes.py`, encontre o site na lista `SITES` (no
   topo da seção "FONTES DE BUSCA") e ajuste os campos:

```python
{
    "nome": "Nome do Site",
    "url": "https://exemplo.com/imoveis/sp/sao-paulo",   # URL de busca já filtrada por SP
    "base_url": "https://exemplo.com",                    # usado para completar links relativos
    "seletor_card": "div.card-item",       # o "quadro" de cada imóvel na página
    "seletor_titulo": "h2.titulo",         # onde fica o título dentro do card
    "seletor_preco": ".preco",             # onde fica o valor dentro do card
    "seletor_endereco": ".endereco",       # onde fica o endereço dentro do card
},
```

### Como adicionar um novo site

É só copiar um bloco de exemplo acima, preencher os campos com o site
desejado, e adicionar na lista `SITES`. Não precisa mexer em mais nada — a
função `buscar_site()` já cuida do resto (busca, extração, filtro por
tipo/valor/bairro).

## Como funciona o "não repetir imóveis"

O script salva os links dos imóveis já enviados em `enviados.json`. Assim,
toda semana você só recebe os imóveis **novos** que apareceram desde a
última busca, não a lista inteira de novo.

- No GitHub Actions, esse arquivo é guardado automaticamente entre as
  execuções (usando cache).
- Rodando localmente, ele fica salvo na mesma pasta do script.

## Aviso importante

Este é um projeto pessoal simples de raspagem de sites públicos (não é um
produto oficial dos leiloeiros). Respeite os termos de uso dos sites
consultados e evite rodar o script com muita frequência para não
sobrecarregar os servidores deles — 1x por semana, como configurado, é
uma frequência adequada.
