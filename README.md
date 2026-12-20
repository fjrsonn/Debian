# FJR Lab

Launcher de terminal para laboratorios locais de seguranca e operacao assistida por IA. O FJR usa tmux para manter cada perfil em uma sessao nomeada, sem exigir interface grafica nem dependencias Python de terceiros.

## Requisitos e compatibilidade

- Debian 13 (sistema registrado em `relatorios/lshw.txt`) ou distribuicao Linux semelhante.
- Python 3.9+, tmux, `iproute2` e `procps`. O perfil Kali usa Podman (preferencial) ou Docker.
- 4 GiB de RAM e processador Celeron N3010 do equipamento documentado: o FJR e leve, mas ferramentas pesadas devem ser escolhidas pelo operador.
- Conexao de rede apenas para instalar pacotes, usar provedores de IA ou atualizar o checkout.

O projeto em si nao instala suites ofensivas. Os perfis iniciais usam comandos locais de observacao, terminais vazios e instrucoes de escopo. Qualquer ferramenta adicional deve ser instalada pelo operador para um laboratorio autorizado.

## Instalar

No checkout local:

```bash
chmod +x scripts/install.sh scripts/update.sh
./scripts/install.sh
```

O instalador usa apt para instalar tmux/Python, Podman e ferramentas locais necessarias quando faltam, copia o launcher e os perfis para `~/.local/share/fjr/app`, cria os comandos `FJR` e `fjr` em `~/.local/bin`, prepara o PATH em `~/.profile` e cria `~/.config/fjr/.env` com permissao privada. Abra um novo terminal para usar `FJR` pelo nome. Para atualizar a instalacao a partir deste checkout, execute `./scripts/update.sh`.

Para obter o projeto em outra maquina, clone o repositorio oficial e rode o instalador a partir do checkout:

```bash
git clone https://github.com/fjrsonn/Debian.git
cd Debian
./scripts/install.sh
```

A atualizacao copia os arquivos da arvore local; ela nao executa `git pull` implicitamente.

## Uso

```bash
FJR
```

Escolha um perfil pelo numero. O FJR abre uma sessao tmux chamada `fjr-<perfil>`; a faixa inferior, com aproximadamente 30% da altura, e reservada a IA/Codex. Os terminais de trabalho ficam na area superior. Ao entrar novamente, uma sessao existente e reutilizada. Atalhos comuns do tmux: `Ctrl-b d` desconecta sem encerrar a sessao; `tmux attach -t fjr-rede` reconecta.

O perfil **Kali Linux** abre duas panes no contêiner rootless `fjr-kali`, com `ip`, `ipconfig` (atalho compativel que mostra enderecos Linux), `iw`, Aircrack-ng/`airmon-ng`, Bettercap, `kmod` (`modprobe`/`modinfo`) e ferramentas de terminal. Ele compartilha a rede do Debian para que `iw dev` possa consultar a interface fisica, mas nao recebe permissao para mudar o estado do radio.

Para controle direto do adaptador, escolha **Kali Wi-Fi / Bettercap**. Na primeira abertura, o FJR pede confirmacao e a senha sudo do Debian; entao cria o contêiner persistente `fjr-kali-radio` com rede do host e adiciona as capabilities `NET_ADMIN` e `NET_RAW`, sem montar arquivos do host nem usar `--privileged`. Isso permite a `iw` e ao Bettercap mudar a interface e capturar quadros. Colocar a placa em modo monitor pode derrubar a conexao Wi-Fi do Debian; para manter internet durante o laboratorio, use Ethernet ou um segundo adaptador Wi-Fi. As duas variantes mantem seus arquivos e pacotes em contêineres separados. Use somente em redes e dispositivos cujo escopo voce controla.

No perfil de controle, `ipconfig` mostra os enderecos (e `ipconfig /all` exibe detalhes). Para colocar a interface em monitor manualmente, use `ip link set wlp3s0 down`, `iw dev wlp3s0 set type monitor` e `ip link set wlp3s0 up`; depois, execute `bettercap -iface wlp3s0` e, no prompt do Bettercap, `wifi.recon on`. Para retornar ao modo conectado, use `ip link set wlp3s0 down`, `iw dev wlp3s0 set type managed` e `ip link set wlp3s0 up`; reconecte a rede pelo Debian se necessario.

No Kali, `modprobe` e `modinfo` pertencem ao pacote `kmod`; nao existe pacote chamado `modprobe`. `airmon-ng` pertence a `aircrack-ng`. O perfil comum pode instalar esses pacotes, mas suas capabilities rootless nao permitem que `airmon-ng` altere a interface; use **Kali Wi-Fi / Bettercap** para isso.

Na primeira abertura da pane inferior, escolha chat por API ou Codex CLI. O modo fica salvo em `~/.config/fjr/settings.json`. O Codex roda no workspace proprio daquele perfil em `~/.local/share/fjr/workspaces/<perfil>` e recebe o contexto do perfil por `AGENTS.md`. Se nao estiver instalado, o launcher oferece instala-lo via npm; a autenticacao segue o fluxo oficial do proprio CLI.

No modo API, Groq e o provedor padrao; Grok, OpenAI, Claude e endpoints compativeis continuam disponiveis. Edite `~/.config/fjr/.env` pelo menu de configuracao ou pelo terminal. Nunca compartilhe esse arquivo. O historico por perfil fica em `~/.local/share/fjr/history/`, com permissoes privadas. Cada chamada reutiliza ate oito mensagens recentes; `/limpar` apaga o historico do perfil e `/sair` volta ao shell. `FJR_CONTEXT_TOKENS` limita o historico com uma estimativa conservadora baseada em caracteres, `FJR_TERMINAL_CONTEXT_CHARS` limita a captura atual das panes (2.000 caracteres por padrao), e `FJR_MAX_OUTPUT_TOKENS` limita a resposta. O historico e contexto enviado ao modelo, nao treinamento ou ajuste dos pesos do modelo.

### Provedores e limites

O provedor inicial e Groq com `openai/gpt-oss-20b`, usando a API compativel com OpenAI. A documentacao publica atualmente, para esse modelo no plano gratuito, limites-base de 10 requisicoes/minuto, 100 requisicoes/dia, 8 mil tokens/minuto e 200 mil tokens/dia; os limites efetivos dependem da conta e aparecem no [painel de limites Groq](https://console.groq.com/docs/rate-limits). O FJR usa como padrao no maximo 3.500 caracteres para o historico e 800 tokens de saida. Para Groq, valores de configuracao maiores sao limitados a 5.500 caracteres de contexto e 800 tokens de saida, inclusive em arquivos `.env` antigos. Ajuste `FJR_GROQ_MODEL`, `FJR_HISTORY_MESSAGES`, `FJR_CONTEXT_TOKENS` e `FJR_MAX_OUTPUT_TOKENS` para limites menores ou para outro provedor. Veja tambem a [lista atual de modelos Groq](https://console.groq.com/docs/models). Grok continua disponivel como alternativa, mas sua API xAI pode ter cobranca: o [quickstart](https://docs.x.ai/developers/quickstart) orienta carregar creditos e a [tabela de modelos](https://docs.x.ai/developers/models) lista valores por token.

Chaves disponiveis: `GROQ_API_KEY`, `XAI_API_KEY`, `OPENAI_API_KEY`, `ANTHROPIC_API_KEY` ou `FJR_API_KEY` para endpoint compativel. Modelos podem ser definidos por `FJR_GROQ_MODEL`, `FJR_GROK_MODEL`, `FJR_OPENAI_MODEL`, `FJR_CLAUDE_MODEL`, e endpoint compativel por `FJR_API_BASE_URL`/`FJR_CUSTOM_MODEL`. A disponibilidade e os nomes dos modelos variam por provedor/conta.

## Perfis e personalizacao

O menu organiza layouts nas categorias Rede, Monitoramento, Forense, Pentest, Wi-fi, OSINT, Blue, Red, Reverse, Malware, Cloud, SIEM e DevSecOps. Use ←/→ para trocar de categoria e ↑/↓ para percorrer os layouts; Enter abre o selecionado. As instruções ficam no rodapé do menu. A arte ASCII usa `800-hands.txt` do projeto [JuliBooli/michelangelo](https://github.com/JuliBooli/michelangelo), ajustada para preencher a tela; o menu fica sobreposto na faixa inferior. Crie layouts locais em `~/.config/fjr/layouts/*.json`, incluindo `category` com um desses nomes, mais `id`, `name`, `description`, `system_prompt` e `panes`. Cada pane define `title` e opcionalmente `command` como lista de argumentos. Sao aceitos ate cinco panes de ferramentas, alem da pane de IA na faixa inferior.

No menu, **E** edita um perfil (cria uma copia local para perfis distribuidos) ou cria um novo, **G** abre a configuracao e **X** remove somente perfis locais, mediante confirmacao digitada. Salvar ocorre apenas depois de validar o JSON; sair do editor ou deixar o ID invalido cancela a gravacao.

Exemplo minimo:

```json
{
  "id": "meu-lab",
  "name": "Meu laboratorio",
  "description": "Estudo local autorizado",
  "system_prompt": "Ajude em atividades locais e autorizadas.",
  "panes": [
    {"title": "Terminal", "command": ["bash"]}
  ]
}
```

## Arquitetura

```text
FJR / fjr (launcher)
        |
   menu interativo ---- config/.env + preferencias
        |
   JSON de perfil ------ validacao e personalizacao local
        |
   motor tmux ---------- sessao isolada por perfil
        |
   pane inferior ------- chat API | Codex CLI + AGENTS.md local
        |                         |
        +---- historico por perfil (limite de contexto)
```

### Arvore do repositorio

```text
.
├── layouts/                 # perfis declarativos distribuidos
├── relatorios/lshw.txt      # inventario de hardware fornecido
├── scripts/                 # instalacao e atualizacao local
├── src/fjr/
│   ├── ai.py                # cliente HTTP API e historico limitado
│   ├── cli.py               # launcher, menus e fluxo Codex
│   ├── config.py            # caminhos XDG e leitura de .env
│   ├── kali.py              # contêiner Kali compartilhado pelas duas panes
│   ├── layouts.py           # parse, validacao e operacoes de layout
│   ├── terminal_context.py  # captura limitada e mascara saida das panes
│   └── tmux_engine.py       # criacao/reuso de sessoes e panes
└── tests/                   # verificacoes locais sem servicos externos
```

## Seguranca e privacidade

- Os perfis Red sao para ambientes locais e autorizados. O projeto nao dispara scans, exploracao, alteracoes de firewall ou comandos com `sudo` por conta propria.
- Os comandos declarados nos JSON sao executados como o usuario atual; revise perfis locais antes de abri-los.
- A IA por API recebe, a cada pergunta, as ultimas 70 linhas de cada pane de ferramentas do layout atual. A captura e temporaria e nao entra no historico local; padroes comuns de chaves, tokens, senhas e chaves privadas sao mascarados. A mascara e uma protecao de melhor esforco: nao mostre dados secretos no terminal, pois o trecho capturado e enviado ao provedor API escolhido. Use `/panes` para inspecionar o contexto enviado.
- Codex pode consultar a mesma captura quando precisar diagnosticar o layout executando `fjr context --layout <id-do-layout>`. O contexto inclui saida recente das panes de ferramentas, sem a pane de IA.
- O Codex CLI pode ler e modificar arquivos dentro do workspace daquele perfil conforme o modo de aprovacao escolhido no proprio CLI; a primeira autenticacao e feita pelo usuario.
- Nao coloque tokens, dados pessoais ou evidencias sensiveis em provedores externos sem avaliar as regras da organizacao.
- O launcher nao grava saida de terminal nem executa atualizacao remota sem acao do usuario.

## Verificacao

```bash
python3 -m unittest discover -s tests -v
python3 -m fjr.cli --version   # com PYTHONPATH=src no checkout
```
