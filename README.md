# Retrospectiva IA

Uma skill que transforma o seu histórico no Claude Code ou no Codex num vídeo vertical de retrospectiva do ano. É um vídeo por IA: "Sua Retrospectiva Claude 2026" e "Sua Retrospectiva Codex 2026". O vídeo tem 1080x1920, 30 fps, até 76 segundos e música própria.

Os números vêm do histórico que já está no seu computador. Nada é enviado para fora: a contagem é um script Python que só lê arquivos, e o vídeo é renderizado localmente com [Remotion](https://www.remotion.dev/).

![Prévia das cenas com dados de exemplo](docs/previa.png)

![Aberturas e resumos de Claude e Codex com dados de exemplo](docs/previa-ias.png)

## Onde a skill roda

A skill segue o padrão aberto [Agent Skills](https://www.anthropic.com/news/donating-agent-skills-to-the-agentic-ai-foundation) (um `SKILL.md` com scripts) e roda dentro do Claude Code ou do Codex. Os dois rodam comandos no seu computador, que é o que a skill precisa para ler o histórico, instalar dependências com `npm` e renderizar o vídeo.

Com o instalador (veja [Instalação](#instalação)), a skill fica numa pasta só, `~/.agents/skills/retrospectiva-ia`, e serve aos dois agentes. Atualizar uma vez vale para ambos.

| Agente | Como encontra a skill | Situação |
|---|---|---|
| Claude Code | Atalho em `~/.claude/skills` (o Claude Code não lê `~/.agents/skills`) | Testado |
| Codex (CLI e app) | Lê `~/.agents/skills` | Compatível pelo padrão, não testado |

No Codex, se a sandbox bloquear, permita a leitura de `~/.claude`, `~/.codex` e `~/.agents` e o acesso à rede para o `npm ci`.

## O que o vídeo mostra

Cenas sem dado são puladas, e o vídeo fica mais curto. Com dados completos são 13 cenas e 76 s.

| Bloco | Claude Code | Codex |
|---|:-:|:-:|
| Mensagens, conversas, horas, ritmo, dia recorde | sim | sim |
| Tokens | sim | sim¹ |
| Custo estimado na API | sim | não |
| Top projetos | sim | sim² |
| Top ferramentas | sim | sim |
| Skills e agentes | sim | não |
| Modelos | sim | sim |
| Linhas de código, comandos, arquivos | sim | sim |
| Palavra do ano e bordão | sim | sim |
| Testado com histórico real | sim | sim |

1. O app do Codex também guarda conversas num banco local, que não tem o detalhamento de tokens. Se alguma conversa do período só existir lá, a cena de tokens sai do vídeo para não mostrar um total incompleto.
2. As pastas que o app do Codex cria para cada conversa avulsa não contam como projeto.

| Fonte | Onde fica o histórico |
|---|---|
| Claude Code | `~/.claude/projects` |
| Codex | `~/.codex/sessions`, `~/.codex/archived_sessions` e o banco do app (`~/.codex/state_*.sqlite` e `thread_history_*.sqlite`) |

Os bancos do Codex são lidos a partir de uma cópia temporária, sem travar nem alterar o original.

## Requisitos

- Claude Code ou Codex, ou um terminal para rodar à mão
- Python 3.8 ou mais novo, com `numpy` (só para a trilha)
- Node.js 18 ou mais novo
- Cerca de 1,5 GB livres. No primeiro render, o Remotion baixa um navegador headless e o FFmpeg.

## Instalação

Precisa do `git`. A skill fica em `~/.agents/skills/retrospectiva-ia`, onde o Codex já procura, e o instalador cria um atalho para o Claude Code. Ele não apaga nem sobrescreve pastas que já existem.

Windows (PowerShell):

```powershell
git clone https://github.com/FEJAPA/retrospectiva-ia "$env:USERPROFILE\.agents\skills\retrospectiva-ia"
powershell -ExecutionPolicy Bypass -File "$env:USERPROFILE\.agents\skills\retrospectiva-ia\instalar.ps1"
```

O `-ExecutionPolicy Bypass` vale só para essa execução: o Windows bloqueia scripts `.ps1` por padrão. No Windows, o atalho é uma junction, que não pede administrador.

macOS e Linux:

```bash
git clone https://github.com/FEJAPA/retrospectiva-ia ~/.agents/skills/retrospectiva-ia
sh ~/.agents/skills/retrospectiva-ia/instalar.sh
```

O instalador mostra o que fez em cada agente. Se instalar o Claude Code depois, rode de novo.

- **Atualizar:** `git -C ~/.agents/skills/retrospectiva-ia pull` (no PowerShell, troque `~` por `$env:USERPROFILE`). Vale para os dois agentes.
- **Remover:** rode o instalador com `-Desinstalar` (Windows) ou `--desinstalar` (macOS e Linux) para tirar o atalho e depois apague a pasta.
- **Sem instalador:** clone direto em `~/.claude/skills/retrospectiva-ia` (Claude Code) ou `~/.agents/skills/retrospectiva-ia` (Codex).

## Uso

No agente, digite `/retrospectiva-ia` (no Codex, `$retrospectiva-ia`) ou peça com as suas palavras, por exemplo "faz a minha retrospectiva do Codex". A skill mostra quais históricos encontrou e pergunta de qual IA é o vídeo e como o seu nome deve aparecer. Antes de renderizar, ela mostra o que vai entrar no vídeo para você decidir o que esconder. O resultado fica em `~/Retrospectiva IA/Retrospectiva <IA> <ANO>.mp4`.

### Sem agente

Dá para rodar tudo à mão. macOS e Linux:

```bash
S=~/.agents/skills/retrospectiva-ia
python $S/scripts/contar.py --listar          # quais históricos existem aqui
cp -r $S/video ~/retrospectiva && cd ~/retrospectiva
npm ci
python $S/scripts/contar.py --fonte codex --nome "Ana" --saida public/dados.json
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

Valores de `--fonte`: `claude-code` (padrão) e `codex`. Sem `public/dados.json`, o vídeo usa os dados fictícios de `video/src/dados-exemplo.json`.

## Privacidade

O vídeo foi feito para ser postado, então revise antes. Alguns campos podem expor coisas que você não quer mostrar:

- nomes de projetos (trabalho, faculdade, clientes);
- nomes de skills e agentes que você criou;
- palavra do ano e bordão, que vêm do que você digitou;
- o custo estimado.

Para esconder algo, edite `public/dados.json` antes do render. Você pode renomear um item ("Projeto 1"), trocar a palavra ou esvaziar a lista (`[]`) para pular a cena.

## Como os números são calculados

- **Mensagens:** só as que você digitou. Instruções injetadas pelo agente (contexto do ambiente, `AGENTS.md`), saídas de comandos e avisos do sistema não contam. Registros repetidos contam uma vez só.
- **Conversas:** cada conversa conta uma vez, mesmo quando aparece nos arquivos e no banco do Codex. Subagentes não contam como conversa.
- **Horas:** soma dos intervalos de até 15 minutos entre eventos da conversa principal. Pausas maiores não contam, e o tempo de subagentes não é somado.
- **Tokens:** cada resposta conta uma vez, mesmo quando o histórico repete o total acumulado.
- **Custo:** só para o Claude Code, pelo preço de tabela da API por milhão de tokens (entrada, saída e leitura de cache; a escrita de cache vale 1,25x a entrada). A tabela fica no topo de `scripts/contar.py`. Não é o que você pagou: quem usa assinatura paga outro valor. O Codex fica sem custo para não inventar preço.
- **Período:** o Claude Code apaga conversas com mais de 30 dias por padrão. Se você não mudou isso, a retrospectiva do Claude cobre só o último mês. O período real aparece no vídeo.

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
scripts/fonte_codex.py   leitura do Codex (arquivos de sessão e banco do app)
scripts/nucleo.py        contagem comum às duas fontes
scripts/gerar_trilha.py  sintetiza a trilha de 76 s (numpy)
tests/                   testes com históricos de exemplo (python tests/testar.py)
video/                   projeto Remotion com as 13 cenas
```

## Licença

Código sob a [licença MIT](LICENSE).

O Remotion tem licença própria: é gratuito para pessoas físicas e empresas pequenas, e empresas maiores precisam comprar uma licença. Veja [remotion.dev/license](https://www.remotion.dev/license). A fonte DM Sans é carregada do Google Fonts sob a SIL Open Font License.

Este projeto não tem relação com a Anthropic nem com a OpenAI. Claude e Codex são marcas dos seus donos e aparecem aqui só para dizer com o que a skill é compatível.
