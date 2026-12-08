---
name: retrospectiva-ia
description: Gera a retrospectiva anual de uso de uma IA, um vídeo vertical de até ~76 s no estilo das retrospectivas anuais de apps de música, com trilha original, feito com Remotion e os números reais do histórico. Lê Claude Code, Codex, Copilot CLI, Gemini CLI e a exportação do ChatGPT, com um vídeo por IA. Mostra tokens, horas, Top 5 projetos, ritmo por hora e dia, dia recorde, ferramentas, skills, agentes, modelos, palavras do ano, bordão, linhas de código e um cartão-resumo, conforme o que cada IA registra. Use quando pedirem a retrospectiva do Claude, do Codex, do ChatGPT ou de outra IA, o recap do ano, o "meu wrapped" ou digitarem /retrospectiva-ia.
---

# Retrospectiva de IA

Gera um vídeo vertical (1080x1920, 30 fps, com música) a partir do histórico de uma IA. É um vídeo por IA:
"Sua Retrospectiva Codex 2026", "Sua Retrospectiva ChatGPT 2026" e assim por diante.

| Peça | Arquivo | O que faz |
|---|---|---|
| Contagem | `scripts/contar.py` (+ `scripts/fonte_*.py`) | Lê o histórico e gera `dados.json`. Só leitura, sem rede. |
| Trilha | `scripts/gerar_trilha.py` | Sintetiza uma música original de 76 s, 120 BPM (numpy). |
| Vídeo | `video/` | Projeto Remotion. Cenas sem dado são puladas e o vídeo encurta sozinho. |

`PASTA_DA_SKILL` é a pasta deste SKILL.md. `BASE` é `~/Retrospectiva IA` (no Windows, `%USERPROFILE%\Retrospectiva IA`)
e `PROJETO` é `BASE/projeto`. Passe caminhos já expandidos. Use `python3` no macOS/Linux e `python` no Windows.

Fale com a pessoa no idioma dela, de forma curta. Não mostre código sem necessidade.

Esta skill segue o padrão aberto Agent Skills e funciona em qualquer agente que rode comandos no computador da
pessoa (Claude Code, Codex, Copilot CLI, Gemini CLI, Cursor). Se o agente roda em sandbox, talvez seja preciso
liberar a leitura fora da pasta de trabalho (`~/.claude`, `~/.codex`, `~/.copilot`, `~/.gemini`) e o acesso à rede
para o `npm ci`. Peça essa liberação à pessoa; não tente contorná-la.

## 1. Conferir o ambiente

`python --version` (3.8+, com `numpy`) e `node --version` (18+). Se faltar algo, diga o que falta e
**pergunte antes de instalar** (`pip install numpy`, `winget install OpenJS.NodeJS.LTS`, `brew install node`).
O Remotion baixa sozinho o próprio navegador e o FFmpeg no primeiro render. Precisa de ~1,5 GB livres e de
internet para o `npm ci` e para a fonte (Google Fonts).

## 2. Escolher a IA

Rode `python "PASTA_DA_SKILL/scripts/contar.py" --listar` e mostre as fontes encontradas. Pergunte de qual IA
é a retrospectiva (uma por vez; para várias, repita os passos 4 a 9 para cada uma).

| `--fonte` | Onde lê | Observação |
|---|---|---|
| `claude-code` | `~/.claude/projects` | Completo, inclusive custo estimado. |
| `codex` | `~/.codex/sessions` e `archived_sessions` | Sem custo. |
| `copilot-cli` | `~/.copilot/session-state` | Experimental. Sem custo. |
| `gemini-cli` | `~/.gemini/tmp/*/chats` | Experimental. Sem custo; projetos só com nome legível. |
| `chatgpt` | arquivo de exportação (`--arquivo`) | Sem tokens, custo, código e projetos. |

ChatGPT: o histórico não fica no computador. Peça para a pessoa exportar em ChatGPT → Configurações →
Controles de dados → Exportar dados. O link chega por e-mail; ela baixa o `.zip` e diz onde ele está. Passe o
`.zip`, a pasta extraída ou o `conversations.json` em `--arquivo`. Não peça senha nem login.

## 3. Preparar o projeto

Se `PROJETO` não existir, copie `PASTA_DA_SKILL/video` para lá e rode `npm ci` dentro dele, em segundo plano
(1–3 min na primeira vez). Se já existir, reaproveite e pule o `npm ci`.

## 4. Perguntar o nome

Pergunte como o nome aparece na abertura e no encerramento. O primeiro nome costuma ficar melhor.

## 5. Contar os números

```
python "PASTA_DA_SKILL/scripts/contar.py" --fonte FONTE --nome "NOME" --saida "PROJETO/public/dados.json"
```

Opções: `--ano 2026` (padrão: o ano atual), `--pasta <histórico>` (outra pasta de origem) e `--arquivo <export>`
(ChatGPT). Se não houver conversas no ano, diga isso e pare. O resumo no console mostra as capacidades
encontradas; cenas fora delas não aparecem.

## 6. Revisar privacidade (obrigatório)

A pessoa pode postar o vídeo. Mostre em uma lista curta o que vai aparecer:
- `top_projetos` (nomes de projetos podem ser privados: trabalho, faculdade, clientes);
- `top_agentes` e `top_skills` (podem revelar configuração pessoal);
- `top_palavras`, `base.palavra1` e `base.bordao` (vêm do que a pessoa digitou);
- `base.custo_usd`, quando existir (estimativa pela tabela de preços, não cobrança).

Pergunte o que esconder. Para esconder, edite `PROJETO/public/dados.json`:
- renomeie para "Projeto 1", "Projeto 2"…;
- ou troque a palavra pela próxima da lista;
- ou esvazie a lista (`[]`). A cena correspondente é pulada e o vídeo encurta sozinho.

Corrija acentos que faltarem ("video" → "vídeo"). Não invente nem altere números.

## 7. Gerar a trilha

```
python "PASTA_DA_SKILL/scripts/gerar_trilha.py" "PROJETO/public/trilha.wav"
```

Leva poucos segundos e gera sempre a mesma música (seed fixa). Se o arquivo já existir, pule.

## 8. Conferir os quadros

Dentro de `PROJETO`, rode `npm run stills` (um PNG por cena em `out/stills/`). Abra cada PNG e confira:
- texto cortado ou sobreposto;
- nome longo demais;
- cena vazia.
Ajuste os textos das cenas em `src/cenas/*.tsx` só se algo quebrar. Mantenha as durações em múltiplos de 60 frames.

## 9. Renderizar

Dentro de `PROJETO`, rode `npm run render` em segundo plano (3–8 min). Depois mova `out/retrospectiva.mp4`
para `BASE/Retrospectiva NOME_DA_IA ANO.mp4` (ex.: `Retrospectiva Codex 2026.mp4`). Extraia 2 ou 3 quadros com
`ffmpeg -ss <s> -i <mp4> -frames:v 1 <png>` (ou com o FFmpeg que o Remotion baixou) e confira antes de entregar.

## 10. Entregar

Diga onde ficou o vídeo e lembre que:
- Claude Code e Gemini CLI apagam conversas com mais de 30 dias por padrão; o período real aparece no vídeo;
- o custo, quando aparece, é uma estimativa pela tabela de preços no topo de `contar.py`;
- para mudar algo: edite `public/dados.json` e rode `npm run render` de novo.

## Contrato de `dados.json`

`ano`, `nome`, `ia{id,nome}`, `capacidades[]`, `periodo{inicio,fim}`, `base{...}`,
`top_projetos[{nome,mensagens,horas}]`, `top_ferramentas[{nome,usos}]`, `top_skills[{nome,usos}]`,
`top_agentes[{nome,usos}]`, `modelos[{nome,tokens_saida,pct,respostas?}]`, `dia_recorde{data,mensagens,horas}`,
`por_hora[24]`, `por_dia_semana[7]` (começa no domingo) e `top_palavras[{palavra,n}]`.

- `ia.id`: `claude-code`, `codex`, `copilot-cli`, `gemini-cli` ou `chatgpt`. Sem `ia`, o vídeo assume Claude.
- `capacidades`: blocos com dado, entre `tokens`, `custo`, `horas`, `projetos`, `ferramentas`, `skills`,
  `agentes`, `modelos`, `codigo` e `palavras`. Sem `capacidades`, o vídeo assume todas.
- Em `base`, o que a fonte não registra vem `null` (não 0): `tokens_total`, `tokens_ia`, `tokens{}`,
  `custo_usd`, `linhas`, `comandos`, `arquivos`. `tokens_claude` e `palavras_claude` repetem `tokens_ia` e
  `palavras_ia` por compatibilidade.
- Sem tokens (ChatGPT), `modelos[].tokens_saida` é `null` e `pct` vem do número de respostas.
- Listas `top_*` têm até 5 itens, em ordem decrescente. `video/src/dados-exemplo.json` é um exemplo fictício usado
  quando `public/dados.json` não existe.

## Cenas

Abertura (4 s) · Tokens e custo (6) · Horas (6) · Top projetos (8) · Ritmo por hora e dia (6) ·
Dia recorde e sequência (6) · Top ferramentas (6) · Skills e agentes (6) · Modelos (6) · Palavras e bordão (6) ·
Código (4) · Resumo (8) · Encerramento (4). Abertura, Resumo e Encerramento sempre aparecem; as outras só com
dado. O plano fica em `video/src/plano.ts`, as cores e a tipografia em `video/src/tema.ts` (cada IA tem um acento).
Sem logos ou marcas de terceiros: só formas geométricas próprias.
