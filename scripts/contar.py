#!/usr/bin/env python3
"""Retrospectiva anual de uso de uma IA a partir do histórico local.

Fontes (--fonte): claude-code (padrão) e codex (rollouts e banco do app). Somente
leitura, sem rede. Grava um JSON no formato descrito no SKILL.md (dados.json).
Apenas biblioteca padrão (Python 3.8+).

Uso:
    python contar.py --saida retro.json [--fonte codex] [--nome Ana] [--ano 2026] [--pasta ...]
    python contar.py --listar [--fonte codex --pasta ...]
"""

import argparse
import datetime as dt
import glob
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import fonte_codex  # noqa: E402
from nucleo import (IAS, Coleta, contar_linhas, ler_data, montar, nome_ferramenta,  # noqa: E402
                    nome_modelo, partes_caminho, periodo_listagem)

# ---------------------------------------------------------------------------
# PREÇOS ESTIMADOS (USD por milhão de tokens): entrada, saída, leitura de cache.
# ESTIMATIVA: valores de referência definidos para a retrospectiva, não uma
# cobrança real. Escrita de cache = 1,25 x entrada. Só valem para o Claude Code;
# o Codex fica com custo_usd null.
# Chave: (família, versão principal, versão menor). Menor None vale para as demais.
# ---------------------------------------------------------------------------
PRECOS_ESTIMADOS = {
    ("opus", 5, 5): (4.00, 20.00, 0.20),    # Opus 5.5
    ("opus", 5, None): (5.00, 25.00, 0.50), # Opus 5
    ("opus", 4, None): (5.00, 25.00, 0.50), # Opus 4.x
    ("sonnet", 5, None): (2.00, 10.00, 0.10),  # Sonnet 5.x
    ("haiku", 5, None): (0.10, 0.50, 0.01),    # Haiku 5.x
    ("fable", 5, 2): (8.00, 40.00, 0.20),   # Fable 5.2
    ("fable", 5, None): (10.00, 50.00, 1.00),  # Fable 5 / 5.1 (cache aproximado)
}
PRECO_PADRAO = PRECOS_ESTIMADOS[("opus", 5, 5)]
FATOR_ESCRITA_CACHE = 1.25

MARCADORES_AUTOMATICOS = (
    "<command-", "<local-command", "<system-reminder", "<task-notification",
    "caveat:", "this session is being continued", "base directory for this skill",
    "<bash-stdout", "<bash-stderr", "[request interrupted by user",
)

COMANDOS_NATIVOS = {
    "add-dir", "agents", "btw", "bug", "clear", "compact", "config", "context",
    "cost", "doctor", "effort", "exit", "export", "fast", "feedback", "help",
    "hooks", "ide", "init", "login", "logout", "mcp", "memory", "model",
    "output-style", "permissions", "plan", "plugin", "plugins", "privacy-settings",
    "quit", "release-notes", "reload-plugins", "resume", "rewind", "sandbox",
    "status", "statusline", "tasks", "terminal-setup", "theme", "todos",
    "upgrade", "usage", "vim", "continue", "remote-control", "insights",
}

RE_COMANDO = re.compile(r"<command-name>\s*/?([^<\s]+)\s*</command-name>")


def preco_de(mid):
    info = nome_modelo(mid)
    if not info:
        return PRECO_PADRAO
    _, familia, maior, menor = info
    return PRECOS_ESTIMADOS.get((familia, maior, menor),
                                PRECOS_ESTIMADOS.get((familia, maior, None), PRECO_PADRAO))


# ---------------------------------------------------------------------------
# fonte Claude Code: ~/.claude/projects/**/*.jsonl
# ---------------------------------------------------------------------------
SUPORTADAS_CLAUDE = ("tokens", "custo", "horas", "projetos", "ferramentas", "skills",
                     "agentes", "modelos", "codigo", "palavras")


def texto_humano(reg):
    """Texto da mensagem se for digitada pela pessoa; None caso contrário."""
    if reg.get("isMeta") or reg.get("isCompactSummary") or reg.get("isSidechain"):
        return None
    msg = reg.get("message")
    if not isinstance(msg, dict):
        return None
    cont = msg.get("content")
    if isinstance(cont, str):
        txt, tem_imagem = cont, False
    elif isinstance(cont, list):
        pedacos, tem_imagem = [], False
        for b in cont:
            if not isinstance(b, dict):
                continue
            t = b.get("type")
            if t == "tool_result":
                return None
            if t == "text" and isinstance(b.get("text"), str):
                pedacos.append(b["text"])
            elif t == "image":
                tem_imagem = True
        txt = "\n".join(pedacos)
    else:
        return None
    limpo = txt.strip()
    if not limpo and not tem_imagem:
        return None
    if limpo.lower().startswith(MARCADORES_AUTOMATICOS):
        return None
    return limpo


def arquivos_historico(pasta):
    return sorted(glob.glob(os.path.join(pasta, "**", "*.jsonl"), recursive=True))


class ColetaClaude(Coleta):
    def __init__(self, ano, home_partes):
        Coleta.__init__(self, ano, home_partes)
        self.vistos_uuid = set()
        self.vistos_uso = set()
        self.vistas_ferramentas = set()

    def processar(self, reg, sessao_arquivo):
        tipo = reg.get("type")
        if tipo not in ("user", "assistant"):
            return
        d = ler_data(reg.get("timestamp"))
        if not self.no_ano(d):
            return
        uid = reg.get("uuid")
        if uid:
            if uid in self.vistos_uuid:
                return
            self.vistos_uuid.add(uid)
        sessao = reg.get("sessionId") or sessao_arquivo
        proj = self.projeto(reg.get("cwd"))
        if not reg.get("isSidechain"):
            # horas contam só a conversa principal; subagentes não somam tempo
            self.evento(sessao, d, proj)
        msg = reg.get("message") if isinstance(reg.get("message"), dict) else {}

        if tipo == "user":
            txt = texto_humano(reg)
            if txt is not None:
                self.humana(d, sessao, proj, txt)
            cont = msg.get("content")
            bruto = cont if isinstance(cont, str) else " ".join(
                b.get("text", "") for b in (cont or []) if isinstance(b, dict) and b.get("type") == "text")
            if isinstance(bruto, str) and "<command-name>" in bruto:
                for nome in RE_COMANDO.findall(bruto):
                    nome = nome.strip().lstrip("/").split(":")[-1]
                    if nome and nome.lower() not in COMANDOS_NATIVOS:
                        self.skills[nome] += 1
            return

        # assistente
        chave = (msg.get("id"), reg.get("requestId"))
        uso = msg.get("usage")
        modelo = msg.get("model")
        if isinstance(uso, dict) and (chave[0] or chave[1]) and chave not in self.vistos_uso:
            self.vistos_uso.add(chave)
            if modelo != "<synthetic>":
                ent = int(uso.get("input_tokens") or 0)
                sai = int(uso.get("output_tokens") or 0)
                cl = int(uso.get("cache_read_input_tokens") or 0)
                ce = int(uso.get("cache_creation_input_tokens") or 0)
                self.tokens["entrada"] += ent
                self.tokens["saida"] += sai
                self.tokens["cache_leitura"] += cl
                self.tokens["cache_escrita"] += ce
                p_ent, p_sai, p_cl = preco_de(modelo)
                self.custo += (ent * p_ent + sai * p_sai + cl * p_cl
                               + ce * p_ent * FATOR_ESCRITA_CACHE) / 1e6
                info = nome_modelo(modelo)
                if info:
                    self.saida_modelo[info[0]] += sai
        cont = msg.get("content")
        if not isinstance(cont, list):
            return
        for b in cont:
            if not isinstance(b, dict):
                continue
            if b.get("type") == "text" and isinstance(b.get("text"), str):
                self.palavras_claude += len(b["text"].split())
            elif b.get("type") == "tool_use":
                tid = b.get("id")
                if tid:
                    if tid in self.vistas_ferramentas:
                        continue
                    self.vistas_ferramentas.add(tid)
                self.ferramenta(b.get("name"), b.get("input") if isinstance(b.get("input"), dict) else {})

    def ferramenta(self, nome, ent):
        self.ferramentas[nome_ferramenta(nome)] += 1
        if nome in ("Bash", "PowerShell"):
            self.comandos += 1
        elif nome == "Write":
            self.linhas += contar_linhas(ent.get("content"))
            self.arquivo(ent.get("file_path"))
        elif nome == "Edit":
            self.linhas += contar_linhas(ent.get("new_string"))
            self.arquivo(ent.get("file_path"))
        elif nome == "MultiEdit":
            for e in ent.get("edits") or []:
                if isinstance(e, dict):
                    self.linhas += contar_linhas(e.get("new_string"))
            self.arquivo(ent.get("file_path"))
        elif nome == "Skill":
            s = ent.get("skill") or ent.get("name")
            if isinstance(s, str) and s.strip():
                s = s.strip().lstrip("/").split(":")[-1]  # "plugin:skill" -> "skill"
                if s.lower() not in COMANDOS_NATIVOS:
                    self.skills[s] += 1
        elif nome in ("Agent", "Task"):
            a = ent.get("subagent_type") or "general-purpose"
            if isinstance(a, str):
                self.agentes[a] += 1


def ler_claude(pasta, coleta):
    lidos = 0
    for caminho in arquivos_historico(pasta):
        sessao_arquivo = os.path.splitext(os.path.basename(caminho))[0]
        try:
            fh = open(caminho, "r", encoding="utf-8", errors="replace")
        except OSError:
            continue
        with fh:
            for linha in fh:
                # filtro barato antes do parse: só user/assistant interessam
                if '"user"' not in linha and '"assistant"' not in linha:
                    continue
                try:
                    reg = json.loads(linha)
                except ValueError:
                    continue
                if isinstance(reg, dict):
                    coleta.processar(reg, sessao_arquivo)
        lidos += 1
    coleta.arquivos_lidos = lidos
    return lidos


# ---------------------------------------------------------------------------
# registro das fontes
# ---------------------------------------------------------------------------
FONTES = {
    "claude-code": {
        "pasta": lambda: os.path.join(os.path.expanduser("~"), ".claude", "projects"),
        "suportadas": SUPORTADAS_CLAUDE, "coleta": ColetaClaude, "ler": ler_claude,
        "custo": True, "arquivos": arquivos_historico,
    },
    "codex": {
        "pasta": fonte_codex.pasta_padrao, "suportadas": fonte_codex.SUPORTADAS,
        "coleta": Coleta, "ler": fonte_codex.ler, "arquivos": fonte_codex.arquivos,
        "detalhe": fonte_codex.origens,
    },
}


def gerar(fonte, ano, nome, hoje, pasta=None, home=None):
    """Lê a fonte e devolve (dados, arquivos_lidos). Usado pela linha de comando e pelos testes."""
    cfg = FONTES[fonte]
    home_partes = partes_caminho(home if home is not None else os.path.expanduser("~"))
    coleta = cfg["coleta"](ano, home_partes)
    cfg["ler"](os.path.abspath(os.path.expanduser(pasta or cfg["pasta"]())), coleta)
    dados = montar(coleta, nome, hoje, fonte, cfg["suportadas"], custo_confiavel=cfg.get("custo", False))
    return dados, coleta.arquivos_lidos


def listar(pastas=None):
    """Imprime as fontes encontradas neste computador, sem gerar JSON."""
    pastas = pastas or {}
    print("Fontes encontradas (todas as datas):")
    achou = False
    for fonte, cfg in FONTES.items():
        rotulo = "%-12s %-8s" % (fonte, IAS[fonte])
        origem = pastas.get(fonte) or cfg["pasta"]()
        if not (os.path.isdir(origem) and cfg["arquivos"](origem)):
            print("  %s nada encontrado" % rotulo)
            continue
        coleta = cfg["coleta"](None, partes_caminho(os.path.expanduser("~")))
        try:
            cfg["ler"](os.path.abspath(os.path.expanduser(origem)), coleta)
        except (OSError, ValueError) as erro:
            print("  %s erro ao ler: %s" % (rotulo, erro))
            continue
        sessoes, msgs, ini, fim = periodo_listagem(coleta)
        detalhe = " (%s)" % cfg["detalhe"](coleta) if cfg.get("detalhe") else ""
        if sessoes:
            achou = True
            print("  %s %d sessões, %d mensagens, de %s a %s%s" % (
                rotulo, sessoes, msgs, ini.isoformat(), fim.isoformat(), detalhe))
        else:
            print("  %s %d arquivo(s), nenhuma mensagem digitada" % (rotulo, coleta.arquivos_lidos))
    return 0 if achou else 1


def _fmt(n):
    return "-" if n is None else format(n, ",").replace(",", ".")


def resumo(dados, arquivos_lidos, segundos, saida):
    b = dados["base"]
    ia = dados["ia"]["nome"]
    linhas = [
        "Retrospectiva %s %d de %s (%d arquivos lidos em %.1f s)" % (
            ia, dados["ano"], dados["nome"], arquivos_lidos, segundos),
        "  %d mensagens em %d conversas, %d dias ativos de %d" % (b["mensagens"], b["conversas"], b["dias_ativos"], b["dias_periodo"]),
        "  %s tokens (%s escritos pelo %s), custo estimado %s" % (
            _fmt(b["tokens_total"]), _fmt(b["tokens_ia"]), ia,
            "US$ %d" % b["custo_usd"] if b["custo_usd"] is not None else "-"),
        "  %d h de conversa, a mais longa com %.1f h, sequência de %d dias" % (b["horas"], b["conversa_mais_longa_h"], b["sequencia_dias"]),
        "  %s linhas escritas, %s comandos, %s arquivos" % (_fmt(b["linhas"]), _fmt(b["comandos"]), _fmt(b["arquivos"])),
        "  palavra do ano: %s (%d), bordão: \"%s\" (%d)" % (b["palavra1"] or "-", b["palavra1_n"], b["bordao"] or "-", b["bordao_n"]),
        "  projeto nº 1: %s" % (dados["top_projetos"][0]["nome"] if dados["top_projetos"] else "-"),
        "  capacidades: %s" % (", ".join(dados["capacidades"]) or "-"),
        "JSON salvo em %s" % saida,
    ]
    print("\n".join(linhas))


def _utf8():
    # o console do Windows usa cp1252 por padrão e quebra os acentos
    for fluxo in (sys.stdout, sys.stderr):
        if hasattr(fluxo, "reconfigure"):
            try:
                fluxo.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass


def main(argv=None):
    _utf8()
    hoje = dt.date.today()
    ap = argparse.ArgumentParser(description="Gera a retrospectiva anual de uso de uma IA.")
    ap.add_argument("--fonte", choices=list(FONTES), default="claude-code", help="de qual IA ler o histórico")
    ap.add_argument("--saida", help="arquivo JSON de saída")
    ap.add_argument("--nome", default="Você", help="nome exibido na retrospectiva")
    ap.add_argument("--ano", type=int, default=hoje.year, help="ano da retrospectiva (padrão: atual)")
    ap.add_argument("--pasta", help="pasta do histórico (padrão depende da fonte)")
    ap.add_argument("--listar", action="store_true", help="lista as fontes encontradas e sai")
    args = ap.parse_args(argv)

    if args.listar:
        pastas = {args.fonte: os.path.expanduser(args.pasta)} if args.pasta else {}
        return listar(pastas)
    if not args.saida:
        ap.error("--saida é obrigatório (ou use --listar)")

    cfg = FONTES[args.fonte]
    pasta = os.path.abspath(os.path.expanduser(args.pasta or cfg["pasta"]()))
    if not os.path.isdir(pasta):
        print("Pasta de histórico não encontrada: %s" % pasta, file=sys.stderr)
        return 1

    inicio = dt.datetime.now()
    dados, lidos = gerar(args.fonte, args.ano, args.nome, hoje, pasta=pasta)

    saida = os.path.abspath(os.path.expanduser(args.saida))
    pasta_saida = os.path.dirname(saida)
    if pasta_saida:
        os.makedirs(pasta_saida, exist_ok=True)
    with open(saida, "w", encoding="utf-8") as fh:
        json.dump(dados, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    resumo(dados, lidos, (dt.datetime.now() - inicio).total_seconds(), saida)
    if dados["base"]["mensagens"] == 0:
        print("Aviso: nenhuma mensagem de %d encontrada nesta fonte." % args.ano, file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
