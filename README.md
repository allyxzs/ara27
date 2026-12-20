<div align="center">
  <img src="assets/logo.svg" alt="Logo ARA 27" width="100" />
  <h1>ARA 27</h1>
  <p><strong>Um assistente útil para conversar, descobrir e criar no WhatsApp.</strong></p>
  <p><img src="https://img.shields.io/badge/release-0.1.0-53FFE2?style=for-the-badge" alt="release 0.1.0" /> <img src="https://img.shields.io/badge/Python-3.11%2B-6D80FF?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.11+" /> <img src="https://img.shields.io/badge/WhatsApp-Cloud%20API-25D366?style=for-the-badge" alt="WhatsApp Cloud API" /></p>
</div>

<p align="center"><img src="assets/preview.svg" alt="Prévia ilustrada dos comandos ARA 27" width="100%" /></p>

## Comandos

| Comando | Resultado |
| --- | --- |
| `/figurinha` | Imagem ou primeiro frame de vídeo vira figurinha estática WebP. |
| `/figurinha_audio` | Vídeo vira figurinha e o áudio é enviado como outra mensagem. Figurinhas não têm trilha de áudio embutida. |
| `/wiki <tema>` | Pesquisa até três verbetes em português e mostra links das fontes. |
| `/web <termos>` | Resultados de pesquisa com descrição e links (chave Brave necessária). |
| `/noticias <tema>` | Manchetes atuais filtradas em feeds RSS configurados. |
| `/noticias assinar <tema>` | Ativa atualizações filtradas e voluntárias. `/noticias cancelar` desativa. |
| `/remover_fundo` | Retorna PNG com fundo removido (extra `background`). |
| `/yt mp3|mp4 <URL>` | Converte mídia pública do YouTube. |
| `/tiktok mp3|mp4 <URL>` | Converte mídia pública do TikTok. |
| `/twitter mp3|mp4 <URL>` | Converte mídia pública do X/Twitter. |

<p align="center"><img src="assets/demo.gif" alt="Animação dos recursos da ARA 27" width="800" /></p>

Envie o comando como legenda de uma imagem ou vídeo, ou responda à mídia recebida com o comando. `/figurinha_audio` exige vídeo com áudio. O bot envia arquivos somente até o limite configurado. A disponibilidade de downloads depende do serviço de origem e do direito de acesso à mídia.

## Executar

Requer uma conta WhatsApp Business Cloud API, token, ID do número, segredo do app, webhook HTTPS, FFmpeg e Python 3.11+.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e '.[background]'
cp .env.example .env
set -a; source .env; set +a
uvicorn ara27.app:app --host 0.0.0.0 --port 8000
```

Configure na Meta o endpoint `https://SEU_DOMINIO/webhook`, o token de verificação e o campo `messages`. O webhook verifica `X-Hub-Signature-256` antes de aceitar mensagens. O endpoint `/health` retorna o estado do servidor. A persistência SQLite registra mensagens recebidas, evita processamento duplicado e guarda inscrições de notícias.

Para pesquisar na web, configure `BRAVE_SEARCH_API_KEY`. Edite `NEWS_FEEDS` com URLs RSS HTTPS separadas por vírgula. A remoção de fundo requer o extra `background`, que instala o modelo local na primeira execução.

### Notícias programadas

As notícias sob demanda funcionam com `/noticias <tema>`. Para atualizações programadas fora da janela de atendimento, configure `NEWS_TEMPLATE_NAME` com um modelo **aprovado pela Meta** contendo `{{1}}` para título e `{{2}}` para link. Execute `ara27-news` em um agendador sob seu controle; o comando envia no máximo uma notícia nova por inscrição por execução. O usuário pode cancelar a qualquer momento.

### Limites práticos

- O comando de áudio cria **duas mensagens**: figurinha e MP3. Não existe figurinha com áudio embutido neste fluxo.
- Links devem ser HTTPS e pertencer ao domínio do serviço correspondente. Playlists não são processadas.
- `yt-dlp` e FFmpeg fazem a conversão local; conteúdos privados, protegidos ou indisponíveis podem falhar. Use apenas conteúdo cujo download você esteja autorizado a realizar.
- O servidor precisa estar acessível via HTTPS público para receber webhooks da Meta. Nunca exponha o arquivo `.env`.

## Testes

```bash
python3 -m unittest discover -s tests -v
```

A suíte não importa configurações nem segredos: confere a allowlist de domínios HTTPS dos downloads (links inválidos são recusados antes de qualquer processo externo), o webhook fechado sem `META_APP_SECRET` e com HMAC em tempo constante, deduplicação de mensagens, SQL parametrizado e a figurinha funcional de 512×512 em WebP abaixo do teto de 100 KB. CI: o workflow ainda precisa ser adicionado manualmente pela interface do GitHub.

## Organização

`app.py` verifica e roteia webhooks; `meta.py` envia/recebe mídias; `services.py` implementa buscas, figurinhas e conversões; `store.py` persiste inscrições e IDs; `news_dispatch.py` envia notícias por modelos aprovados.

MIT · allyxzs
