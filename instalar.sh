#!/usr/bin/env sh
# Instala a skill retrospectiva-ia para vários agentes de uma vez (macOS e Linux).
#
# A skill fica numa pasta só: ~/.agents/skills/retrospectiva-ia, que Codex, Gemini CLI e
# Copilot CLI já leem. Para os agentes que não leem essa pasta (Claude Code e Cursor), o script
# cria um link simbólico apontando para ela. Pastas reais nunca são apagadas nem sobrescritas.
#
# Uso:
#   sh instalar.sh                # instala
#   sh instalar.sh --desinstalar  # remove só os links
# A variável CASA troca a pasta pessoal usada como base (padrão: $HOME).
set -eu

NOME=retrospectiva-ia
REPO=https://github.com/FEJAPA/retrospectiva-ia.git
CASA=${CASA:-$HOME}
CANONICA="$CASA/.agents/skills/$NOME"

estado() {
  # ausente, link-nosso, link-outro ou pasta-real
  if [ -L "$1" ]; then
    if [ "$(cd "$1" 2>/dev/null && pwd -P)" = "$(cd "$CANONICA" && pwd -P)" ]; then echo link-nosso; else echo link-outro; fi
  elif [ -e "$1" ]; then echo pasta-real
  else echo ausente
  fi
}

linha() { printf '  %-12s %s\n' "$1" "$2"; }

# Agente|pasta-base|pasta de skills (só os que precisam de link)
ALVOS="Claude Code|.claude|.claude/skills"
# O Cursor também lê ~/.claude/skills; só precisa do próprio link se não houver ~/.claude.
[ -d "$CASA/.claude" ] || ALVOS="$ALVOS
Cursor|.cursor|.cursor/skills"

if [ "${1:-}" = "--desinstalar" ]; then
  echo "Removendo links da skill $NOME..."
  echo "$ALVOS" | while IFS='|' read -r agente base pasta; do
    link="$CASA/$pasta/$NOME"
    if [ "$(estado "$link")" = link-nosso ]; then rm "$link"; linha "$agente" "link removido ($link)"; fi
  done
  echo "A pasta da skill continua em $CANONICA. Apague-a à mão se não quiser mais."
  exit 0
fi

# 1. Pasta única da skill
if [ ! -f "$CANONICA/SKILL.md" ]; then
  if [ -e "$CANONICA" ]; then echo "$CANONICA existe, mas não tem SKILL.md. Confira a pasta e rode de novo." >&2; exit 1; fi
  AQUI=$(cd "$(dirname "$0")" && pwd -P)
  if [ -f "$AQUI/SKILL.md" ]; then
    echo "A skill está em $AQUI, fora da pasta compartilhada."
    echo "Mova a pasta para $CANONICA e rode o instalador de lá."
    exit 1
  fi
  command -v git >/dev/null 2>&1 || { echo "O git não foi encontrado. Instale o git ou clone o repositório à mão." >&2; exit 1; }
  mkdir -p "$(dirname "$CANONICA")"
  git clone --quiet "$REPO" "$CANONICA"
fi
echo "Skill em $CANONICA"
echo

# 2. Links para quem não lê ~/.agents/skills
echo "$ALVOS" | while IFS='|' read -r agente base pasta; do
  if [ ! -d "$CASA/$base" ]; then linha "$agente" "não instalado, pulado"; continue; fi
  link="$CASA/$pasta/$NOME"
  case "$(estado "$link")" in
    link-nosso) linha "$agente" "ok (link já existia)" ;;
    ausente) mkdir -p "$CASA/$pasta"; ln -s "$CANONICA" "$link"; linha "$agente" "ok (link criado em $link)" ;;
    link-outro) linha "$agente" "atenção: $link aponta para outra pasta; deixei como está" ;;
    pasta-real) linha "$agente" "atenção: já existe uma cópia em $link; apague-a se quiser usar a versão compartilhada" ;;
  esac
done

# 3. Agentes que já leem a pasta compartilhada
for par in "Codex|.codex" "Gemini CLI|.gemini" "Copilot CLI|.copilot"; do
  agente=${par%%|*}; base=${par#*|}
  if [ -d "$CASA/$base" ]; then linha "$agente" "ok (lê ~/.agents/skills)"; else linha "$agente" "não instalado (funciona quando instalar)"; fi
done

# 4. Dependências
echo
falta=""
command -v python3 >/dev/null 2>&1 || falta="$falta Python 3.8+ (com numpy);"
command -v node >/dev/null 2>&1 || falta="$falta Node.js 18+;"
[ -z "$falta" ] || echo "Falta instalar:$falta o agente pode ajudar com isso."
echo 'Pronto. Abra o agente e digite /retrospectiva-ia (ou peça "faz a minha retrospectiva").'
