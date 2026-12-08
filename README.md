# Retrospectiva Claude

Uma skill para o Claude Code que transforma o seu histórico local de conversas num vídeo vertical de retrospectiva do ano. O vídeo tem 1080x1920, 30 fps, cerca de 76 segundos e música própria.

Os números vêm do que já está no seu computador, em `~/.claude/projects`. Nada é enviado para fora: a contagem é um script Python que só lê arquivos, e o vídeo é renderizado localmente com [Remotion](https://www.remotion.dev/).

![Prévia das cenas com dados de exemplo](docs/previa.png)

## O que aparece no vídeo

| # | Cena | Duração |
|---|---|---|
| 1 | Abertura com o seu nome | 4 s |
| 2 | Tokens processados e custo estimado na API | 6 s |
| 3 | Horas de conversa e a conversa mais longa | 6 s |
| 4 | Top 5 projetos | 8 s |
| 5 | Ritmo: horário de pico e dia da semana favorito | 6 s |
| 6 | Dia recorde e maior sequência de dias seguidos | 6 s |
| 7 | Top 5 ferramentas que o Claude mais usou | 6 s |
| 8 | Skills e agentes mais chamados | 6 s |
| 9 | Divisão por modelo | 6 s |
| 10 | Palavra do ano e bordão | 6 s |
| 11 | Linhas de código, comandos e arquivos | 4 s |
| 12 | Cartão-resumo | 8 s |
| 13 | Encerramento | 4 s |

As cenas cortam nas batidas da trilha (120 BPM). Se uma lista estiver vazia, por exemplo se você nunca usou agentes, a cena some e o vídeo fica mais curto.

## Requisitos

- Claude Code com algum histórico em `~/.claude/projects`
- Python 3.8 ou mais novo, com `numpy` (só para a trilha)
- Node.js 18 ou mais novo
- Cerca de 1,5 GB livres. No primeiro render, o Remotion baixa um navegador headless e o FFmpeg.

## Instalação

Clone o repositório dentro da pasta de skills do Claude Code:

```bash
git clone https://github.com/FEJAPA/retrospectiva-claude ~/.claude/skills/retrospectiva-claude
```

No Windows (PowerShell):

```powershell
git clone https://github.com/FEJAPA/retrospectiva-claude "$env:USERPROFILE\.claude\skills\retrospectiva-claude"
```

## Uso

No Claude Code, digite:

```
/retrospectiva-claude
```

Ou peça com as suas palavras, por exemplo "faz a minha retrospectiva do Claude". A skill confere o ambiente e pergunta como o seu nome deve aparecer. Antes de renderizar, ela mostra o que vai entrar no vídeo para você decidir o que esconder. O resultado fica em `~/Retrospectiva Claude/Retrospectiva Claude ANO.mp4`.

### Sem o Claude Code

Dá para rodar tudo à mão:

```bash
cp -r ~/.claude/skills/retrospectiva-claude/video ~/retrospectiva
cd ~/retrospectiva
npm ci
python ~/.claude/skills/retrospectiva-claude/scripts/contar.py --nome "Ana" --saida public/dados.json
python ~/.claude/skills/retrospectiva-claude/scripts/gerar_trilha.py public/trilha.wav
npm run stills   # um PNG por cena em out/stills/, para conferir
npm run render   # vídeo em out/retrospectiva.mp4
```

Sem `public/dados.json`, o vídeo usa os dados fictícios de `video/src/dados-exemplo.json`.

## Privacidade

O vídeo foi feito para ser postado, então revise antes. Alguns campos podem expor coisas que você não quer mostrar:

- nomes de projetos (trabalho, faculdade, clientes);
- nomes de skills e agentes que você criou;
- palavra do ano e bordão, que vêm do que você digitou;
- o custo estimado.

Para esconder algo, edite `public/dados.json` antes do render. Você pode renomear um item ("Projeto 1"), trocar a palavra ou esvaziar a lista (`[]`) para pular a cena.

## Como os números são calculados

- **Mensagens:** só as que você digitou. Saídas de comandos, avisos do sistema e retomadas de sessão não contam. Registros repetidos de conversas retomadas são contados uma vez só.
- **Horas:** soma dos intervalos de até 15 minutos entre eventos da conversa principal. Pausas maiores não contam, e o tempo de subagentes não é somado.
- **Custo:** estimativa pelo preço de tabela da API por milhão de tokens (entrada, saída e leitura de cache; a escrita de cache vale 1,25x a entrada). A tabela fica no topo de `scripts/contar.py`. Não é o que você pagou: quem usa assinatura paga outro valor.
- **Período:** por padrão, o Claude Code apaga conversas com mais de 30 dias. Se você não mudou o `cleanupPeriodDays`, a retrospectiva cobre só o último mês. O período real aparece no vídeo.

## Personalização

- Cores e tipografia: `video/src/tema.ts`
- Ordem e duração das cenas: `video/src/plano.ts` (mantenha as durações em múltiplos de 60 frames para cortar na batida)
- Textos das cenas: `video/src/cenas/`
- Música: `scripts/gerar_trilha.py`. A seed é fixa, então mude a seed para ter outra variação.
- Prévia interativa: `npm run studio`

## Estrutura

```
SKILL.md                 instruções que o Claude Code segue
scripts/contar.py        lê o histórico e gera dados.json (só biblioteca padrão)
scripts/gerar_trilha.py  sintetiza a trilha de 76 s (numpy)
video/                   projeto Remotion com as 13 cenas
```

## Licença

Código sob a [licença MIT](LICENSE).

O Remotion tem licença própria: é gratuito para pessoas físicas e empresas pequenas, e empresas maiores precisam comprar uma licença. Veja [remotion.dev/license](https://www.remotion.dev/license). A fonte DM Sans é carregada do Google Fonts sob a SIL Open Font License.

Este projeto não tem relação com a Anthropic. Claude e Claude Code são marcas da Anthropic.
