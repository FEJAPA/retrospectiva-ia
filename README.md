# Retrospectiva IA

Uma skill que transforma o histórico de uso de uma IA num vídeo vertical de retrospectiva do ano. Funciona com Claude Code, Codex, GitHub Copilot CLI, Gemini CLI e ChatGPT, e gera um vídeo por IA: "Sua Retrospectiva Codex 2026", "Sua Retrospectiva ChatGPT 2026" e assim por diante. O vídeo tem 1080x1920, 30 fps, até 76 segundos e música própria.

Os números vêm do histórico que já está no seu computador (ou da exportação do ChatGPT). Nada é enviado para fora: a contagem é um script Python que só lê arquivos, e o vídeo é renderizado localmente com [Remotion](https://www.remotion.dev/).

![Prévia das cenas com dados de exemplo](docs/previa.png)

![Aberturas e resumos de Claude, Codex e ChatGPT com dados de exemplo](docs/previa-ias.png)

## Onde a skill roda

A skill segue o padrão aberto [Agent Skills](https://www.anthropic.com/news/donating-agent-skills-to-the-agentic-ai-foundation) (um `SKILL.md` com scripts). Ela precisa de um agente que rode comandos no seu computador, porque lê arquivos locais, instala dependências com `npm` e renderiza o vídeo.

Com o instalador (veja [Instalação](#instalação)), a skill fica numa pasta só, `~/.agents/skills/retrospectiva-ia`, e os agentes que não leem essa pasta ganham um atalho para ela. Atualizar uma vez vale para todos.

| Agente | Como encontra a skill | Situação |
|---|---|---|
| Claude Code | Atalho em `~/.claude/skills` (não lê `~/.agents/skills`) | Testado |
| Codex (CLI e app) | Lê `~/.agents/skills` | Compatível pelo padrão, não testado |
| GitHub Copilot CLI | Lê `~/.agents/skills` | Compatível pelo padrão, não testado |
| Gemini CLI | Lê `~/.agents/skills` | Compatível pelo padrão, não testado. Em versões antigas, skills precisam ser ativadas nas configurações. |
| Cursor | Lê `~/.claude/skills`; sem Claude Code, ganha atalho em `~/.cursor/skills` | Compatível pelo padrão, não testado |
| ChatGPT (site e app) | Upload em Skills | Não recomendado. O ChatGPT roda skills num ambiente na nuvem, sem acesso ao seu computador; renderizar o vídeo lá não foi testado. Para a retrospectiva do ChatGPT, exporte seus dados e use um dos agentes acima. |

O Copilot CLI também pode ler `~/.claude/skills`; se a skill aparecer duas vezes nele, as duas entradas são a mesma pasta.

Em agentes com sandbox (Codex, Gemini CLI), pode ser preciso permitir a leitura de pastas fora do projeto (`~/.claude`, `~/.codex`, `~/.agents` etc.) e o acesso à rede para o `npm ci`.

## De quais IAs o vídeo sabe ler

Cada IA registra coisas diferentes. Cenas sem dado são puladas, e o vídeo fica mais curto: com dados completos são 13 cenas e 76 s; com o ChatGPT, umas 9 cenas e 52 s.

| Bloco | Claude Code | Codex | Copilot CLI | Gemini CLI | ChatGPT |
|---|:-:|:-:|:-:|:-:|:-:|
| Mensagens, conversas, horas, ritmo, dia recorde | sim | sim | sim | sim | sim |
| Tokens | sim | sim | sim | sim | não |
| Custo estimado na API | sim | não | não | não | não |
| Top projetos | sim | sim¹ | sim | só com nome legível² | não |
| Top ferramentas | sim | sim | sim | sim | sim³ |
| Skills e agentes | sim | não | sim | não | não |
| Modelos | sim | sim | sim | sim | sim⁴ |
| Linhas de código, comandos, arquivos | sim | sim | sim | sim | não |
| Palavra do ano e bordão | sim | sim | sim | sim | sim |
| Testado com histórico real | sim | sim | não⁵ | não⁵ | não⁵ |

1. As pastas que o app do Codex cria para cada conversa avulsa não contam como projeto.
2. O Gemini CLI guarda as sessões numa pasta com o hash do projeto; quando não dá para saber o nome, a cena é pulada.
3. Python, busca na web, geração de imagem, canvas etc.
4. Sem tokens, a divisão por modelo usa o número de respostas.
5. Testado com arquivos de exemplo montados a partir do formato documentado. Se algo sair errado com o seu histórico, abra uma issue.

| Fonte | Onde fica o histórico |
|---|---|
| Claude Code | `~/.claude/projects` |
| Codex | `~/.codex/sessions` e `~/.codex/archived_sessions` |
| Copilot CLI | `~/.copilot/session-state` |
| Gemini CLI | `~/.gemini/tmp/*/chats` |
| ChatGPT | Exportação: Configurações → Controles de dados → Exportar dados (o link chega por e-mail) |

## Requisitos

- Um dos agentes da primeira tabela, ou um terminal para rodar à mão
- Python 3.8 ou mais novo, com `numpy` (só para a trilha)
- Node.js 18 ou mais novo
- Cerca de 1,5 GB livres. No primeiro render, o Remotion baixa um navegador headless e o FFmpeg.

## Instalação

Precisa do `git`. A skill fica em `~/.agents/skills/retrospectiva-ia` e o instalador cria os atalhos para os agentes instalados no computador. Ele não apaga nem sobrescreve pastas que já existem.

Windows (PowerShell):

```powershell
git clone https://github.com/FEJAPA/retrospectiva-ia "$env:USERPROFILE\.agents\skills\retrospectiva-ia"
powershell -ExecutionPolicy Bypass -File "$env:USERPROFILE\.agents\skills\retrospectiva-ia\instalar.ps1"
```

O `-ExecutionPolicy Bypass` vale só para essa execução: o Windows bloqueia scripts `.ps1` por padrão. No Windows, os atalhos são junctions, que não pedem administrador.

macOS e Linux:

```bash
git clone https://github.com/FEJAPA/retrospectiva-ia ~/.agents/skills/retrospectiva-ia
sh ~/.agents/skills/retrospectiva-ia/instalar.sh
```

O instalador mostra, agente por agente, o que fez. Rode de novo depois de instalar um agente novo.

- **Atualizar:** `git -C ~/.agents/skills/retrospectiva-ia pull` (no PowerShell, troque `~` por `$env:USERPROFILE`). Vale para todos os agentes.
- **Remover:** rode o instalador com `-Desinstalar` (Windows) ou `--desinstalar` (macOS e Linux) para tirar os atalhos e depois apague a pasta.
- **Sem instalador:** clone direto na pasta de skills de um agente, por exemplo `~/.claude/skills/retrospectiva-ia`.

## Uso

No agente, digite `/retrospectiva-ia` ou peça com as suas palavras, por exemplo "faz a minha retrospectiva do Codex". A skill mostra quais históricos encontrou e pergunta de qual IA é o vídeo e como o seu nome deve aparecer. Antes de renderizar, ela mostra o que vai entrar no vídeo para você decidir o que esconder. O resultado fica em `~/Retrospectiva IA/Retrospectiva <IA> <ANO>.mp4`.

### Sem agente

Dá para rodar tudo à mão. macOS e Linux:

```bash
S=~/.agents/skills/retrospectiva-ia
python $S/scripts/contar.py --listar          # quais históricos existem aqui
cp -r $S/video ~/retrospectiva && cd ~/retrospectiva
npm ci
python $S/scripts/contar.py --fonte codex --nome "Ana" --saida public/dados.json
# ChatGPT: --fonte chatgpt --arquivo ~/Downloads/export.zip
python $S/scripts/gerar_trilha.py public/trilha.wav
npm run stills   # um PNG por cena em out/stills/, para conferir
npm run render   # vídeo em out/retrospectiva.mp4
```

Windows (PowerShell):

```powershell
$S = "$env:USERPROFILE\.agents\skills\retrospectiva-ia"
python "$S\scripts\contar.py" --listar
Copy-Item -Recurse "$S\video" "$env:USERPROFILE\retrospectiva"
Set-Location "$env:USERPROFILE\retrospectiva"
npm ci
python "$S\scripts\contar.py" --fonte codex --nome "Ana" --saida public\dados.json
python "$S\scripts\gerar_trilha.py" public\trilha.wav
npm run stills
npm run render
```

Valores de `--fonte`: `claude-code` (padrão), `codex`, `copilot-cli`, `gemini-cli` e `chatgpt`. Sem `public/dados.json`, o vídeo usa os dados fictícios de `video/src/dados-exemplo.json`.

## Privacidade

O vídeo foi feito para ser postado, então revise antes. Alguns campos podem expor coisas que você não quer mostrar:

- nomes de projetos (trabalho, faculdade, clientes);
- nomes de skills e agentes que você criou;
- palavra do ano e bordão, que vêm do que você digitou;
- o custo estimado.

Para esconder algo, edite `public/dados.json` antes do render. Você pode renomear um item ("Projeto 1"), trocar a palavra ou esvaziar a lista (`[]`) para pular a cena.

## Como os números são calculados

- **Mensagens:** só as que você digitou. Instruções injetadas pelo agente (contexto do ambiente, `AGENTS.md`, instruções personalizadas do ChatGPT), saídas de comandos e avisos do sistema não contam. Registros repetidos contam uma vez só.
- **ChatGPT:** vale o ramo que você vê na conversa. Respostas regeneradas e mensagens editadas que ficaram para trás não contam.
- **Horas:** soma dos intervalos de até 15 minutos entre eventos da conversa principal. Pausas maiores não contam, e o tempo de subagentes não é somado.
- **Tokens:** cada resposta conta uma vez, mesmo quando o histórico repete o total acumulado.
- **Custo:** só para o Claude Code, pelo preço de tabela da API por milhão de tokens (entrada, saída e leitura de cache; a escrita de cache vale 1,25x a entrada). A tabela fica no topo de `scripts/contar.py`. Não é o que você pagou: quem usa assinatura paga outro valor. As outras IAs ficam sem custo para não inventar preço.
- **Período:** Claude Code e Gemini CLI apagam conversas com mais de 30 dias por padrão. Se você não mudou isso, a retrospectiva cobre só o último mês. O período real aparece no vídeo.

## Personalização

- Cores e tipografia: `video/src/tema.ts` (cada IA tem uma cor de destaque)
- Ordem e duração das cenas: `video/src/plano.ts` (mantenha as durações em múltiplos de 60 frames para cortar na batida)
- Textos das cenas: `video/src/cenas/`
- Música: `scripts/gerar_trilha.py`. A seed é fixa, então mude a seed para ter outra variação.
- Prévia interativa: `npm run studio`

## Estrutura

```
SKILL.md                 instruções que o agente segue
instalar.ps1             instalador para Windows
instalar.sh              instalador para macOS e Linux
scripts/contar.py        linha de comando e Claude Code; gera dados.json (só biblioteca padrão)
scripts/fonte_*.py       leitura de Codex, Copilot CLI, Gemini CLI e ChatGPT
scripts/nucleo.py        contagem comum a todas as fontes
scripts/gerar_trilha.py  sintetiza a trilha de 76 s (numpy)
tests/                   testes com históricos de exemplo (python tests/testar.py)
video/                   projeto Remotion com as 13 cenas
```

## Licença

Código sob a [licença MIT](LICENSE).

O Remotion tem licença própria: é gratuito para pessoas físicas e empresas pequenas, e empresas maiores precisam comprar uma licença. Veja [remotion.dev/license](https://www.remotion.dev/license). A fonte DM Sans é carregada do Google Fonts sob a SIL Open Font License.

Este projeto não tem relação com Anthropic, OpenAI, GitHub ou Google. Claude, Codex, ChatGPT, Copilot e Gemini são marcas dos seus donos e aparecem aqui só para dizer com o que a skill é compatível.
