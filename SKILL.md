---
name: retrospectiva-claude
description: Gera a retrospectiva anual do Claude Code da pessoa, um vídeo vertical de ~76 s no estilo das retrospectivas anuais de apps de música, com trilha original, feito com Remotion e os números reais do histórico local. Tem tokens, custo estimado, horas, Top 5 projetos, ritmo por hora e dia da semana, dia recorde, Top ferramentas, skills, agentes e modelos, palavras do ano, bordão, linhas de código e um cartão-resumo. Use quando pedirem a retrospectiva do Claude, o recap estendido, o "meu wrapped completo" ou digitarem /retrospectiva-claude.
---

# Retrospectiva do Claude

Gera um vídeo vertical (1080x1920, 30 fps, ~76 s, com música) a partir do histórico local do Claude Code.
Três peças fazem o trabalho:

| Peça | Arquivo | O que faz |
|---|---|---|
| Contagem | `scripts/contar.py` | Lê `~/.claude/projects/**/*.jsonl` e gera `dados.json`. Só leitura, nada sai do computador. |
| Trilha | `scripts/gerar_trilha.py` | Sintetiza uma música original de 76 s, 120 BPM (numpy). Sem samples de terceiros. |
| Vídeo | `video/` | Projeto Remotion com 13 cenas que cortam nas batidas (múltiplos de 2 s). |

`PASTA_DA_SKILL` é a pasta deste SKILL.md. `PROJETO` é `~/Retrospectiva Claude/ANO`
(no Windows, `%USERPROFILE%\Retrospectiva Claude\ANO`). Passe caminhos já expandidos.
Use `python3` no macOS/Linux e `python` no Windows.

Fale com a pessoa em português, de forma curta. Não mostre código sem necessidade.

## 1. Conferir o ambiente

`python --version` (3.8+, com `numpy`) e `node --version` (18+). Se faltar algo, diga o que falta e
**pergunte antes de instalar** (`pip install numpy`, `winget install OpenJS.NodeJS.LTS`, `brew install node`).
O Remotion baixa sozinho o próprio navegador e o FFmpeg no primeiro render. Precisa de ~1,5 GB livres e de
internet para o `npm ci` e para a fonte (Google Fonts).

## 2. Preparar o projeto

Se `PROJETO` não existir, copie `PASTA_DA_SKILL/video` para lá e rode `npm ci` dentro dele, em segundo plano
(1–3 min na primeira vez). Se já existir, reaproveite e pule o `npm ci`.

## 3. Perguntar o nome

Pergunte como o nome aparece na abertura e no encerramento. O primeiro nome costuma ficar melhor.

## 4. Contar os números

```
python "PASTA_DA_SKILL/scripts/contar.py" --nome "NOME" --saida "PROJETO/public/dados.json"
```

Opções: `--ano 2026` (padrão: o ano atual) e `--pasta <histórico>`. Se não achar conversas, explique que a
retrospectiva usa o histórico do Claude Code (terminal, desktop ou extensão), não o site claude.ai.

## 5. Revisar privacidade (obrigatório)

A pessoa pode postar o vídeo. Mostre em uma lista curta o que vai aparecer:
- `top_projetos` (nomes de projetos podem ser privados: trabalho, faculdade, clientes);
- `top_agentes` e `top_skills` (podem revelar configuração pessoal);
- `top_palavras`, `base.palavra1` e `base.bordao` (vêm do que a pessoa digitou);
- `base.custo_usd` (estimativa pela tabela de preços, não cobrança).

Pergunte o que esconder. Para esconder, edite `PROJETO/public/dados.json`:
- renomeie para "Projeto 1", "Projeto 2"…;
- ou troque a palavra pela próxima da lista;
- ou esvazie a lista (`[]`). A cena correspondente é pulada e o vídeo encurta sozinho.

Corrija acentos que faltarem ("video" → "vídeo"). Não invente nem altere números.

## 6. Gerar a trilha

```
python "PASTA_DA_SKILL/scripts/gerar_trilha.py" "PROJETO/public/trilha.wav"
```

Leva poucos segundos e gera sempre a mesma música (seed fixa). Para uma variação, mude `rng`/seed no script.

## 7. Conferir os quadros

Dentro de `PROJETO`, rode `npm run stills` (um PNG por cena em `out/stills/`). Abra cada PNG e confira:
- texto cortado ou sobreposto;
- nome longo demais;
- cena vazia.
Ajuste os textos das cenas em `src/cenas/*.tsx` só se algo quebrar. Mantenha as durações em múltiplos de 60 frames.

## 8. Renderizar

Dentro de `PROJETO`, rode `npm run render` em segundo plano (3–8 min). Depois mova `out/retrospectiva.mp4`
para `~/Retrospectiva Claude/Retrospectiva Claude ANO.mp4`. Extraia 2 ou 3 quadros com
`ffmpeg -ss <s> -i <mp4> -frames:v 1 <png>` (ou com o FFmpeg que o Remotion baixou) e confira antes de entregar.

## 9. Entregar

Diga onde ficou o vídeo e lembre que:
- o Claude Code guarda conversas por 30 dias por padrão. Quem não mudou isso vê só o último mês, e o
  período real aparece na abertura;
- o custo é uma estimativa pela tabela de preços no topo de `contar.py`;
- para mudar algo: edite `public/dados.json` e rode `npm run render` de novo.

## Contrato de `dados.json`

`ano`, `nome`, `periodo{inicio,fim}`, `base{...}`, `top_projetos[{nome,mensagens,horas}]`,
`top_ferramentas[{nome,usos}]`, `top_skills[{nome,usos}]`, `top_agentes[{nome,usos}]`,
`modelos[{nome,tokens_saida,pct}]`, `dia_recorde{data,mensagens,horas}`, `por_hora[24]`,
`por_dia_semana[7]` (começa no domingo) e `top_palavras[{palavra,n}]`.
As listas `top_*` têm até 5 itens, em ordem decrescente. O vídeo tolera campos ausentes (`video/src/dados.ts`), e
`video/src/dados-exemplo.json` é um exemplo fictício usado quando `public/dados.json` não existe.

## Cenas

Abertura (4 s) · Tokens e custo (6) · Horas (6) · Top projetos (8) · Ritmo por hora e dia (6) ·
Dia recorde e sequência (6) · Top ferramentas (6) · Skills e agentes (6) · Modelos (6) · Palavras e bordão (6) ·
Código (4) · Resumo (8) · Encerramento (4). O plano fica em `video/src/plano.ts`, as cores e a tipografia em
`video/src/tema.ts`. Sem logos ou marcas de terceiros: só formas geométricas próprias.
