#!/usr/bin/env python3
"""Retrospectiva anual do uso do Claude Code a partir do histórico local.

Lê ~/.claude/projects/**/*.jsonl (somente leitura, sem rede) e grava um JSON
no formato descrito no SKILL.md (dados.json). Apenas biblioteca padrão (Python 3.8+).

Uso:
    python contar.py --saida retro.json [--nome Ana] [--ano 2026] [--pasta ~/.claude/projects]
"""

import argparse
import datetime as dt
import glob
import json
import os
import re
import sys
import unicodedata
from collections import Counter, defaultdict

# ---------------------------------------------------------------------------
# PREÇOS ESTIMADOS (USD por milhão de tokens): entrada, saída, leitura de cache.
# ESTIMATIVA: valores de referência definidos para a retrospectiva, não uma
# cobrança real. Escrita de cache = 1,25 x entrada.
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

PAUSA_MAX_S = 15 * 60  # intervalos maiores que isso não contam como tempo ativo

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

PALAVRAS_VAZIAS = set("""
para pelo pela pelos pelas como mais mas porque porquê pois quando onde qual quais
quem cujo cuja isso isto aquilo esse essa esses essas este esta estes estas aquele
aquela aqueles aquelas sobre entre ainda também tambem muito muita muitos muitas
pouco pouca todo toda todos todas tudo nada algo alguma algum alguns algumas cada
outro outra outros outras mesmo mesma mesmos mesmas então entao assim agora aqui
depois antes sempre nunca apenas só somente cada dela dele delas deles nela nele
nelas neles nossa nosso nossas nossos minha minhas meus seus suas sua seu você voce
vocês voces eles elas ele ela nós gente tenho tens temos tinha tenha tenham ter tem
têm estou está estão esta estava estavam estar ser sendo sido foram fosse seria
seriam será serão sera serao fazer faça faz fazendo feito feita fiz pode podem
poder podia possa possam posso deve devem deveria preciso precisa precisam quero
quer queria vamos vai vão vou ficar fica fique ficou acho acha achei tipo coisa
coisas bem bom boa sim não nao lado vez vezes dentro fora através atraves sem com
qualquer quanto quanta quantos quantas daqui dali desse dessa deste desta disso
disto nesse nessa neste nesta nisso nisto num numa pra pras pros essa ok okay
favor obrigado obrigada valeu certo certeza talvez parte forma jeito caso
that this with from have your what when where which there their they them then
than these those will would should could about into just only also some such
very more most much many other each been being were does done doing make made
like want need please thanks thank sure here okay yeah well even still back
over under after before again same both because while what's it's don't can't
para, uma, umas, uns, das, dos, nas, nos, aos, que, por, ele, ela
""".replace(",", " ").split())

RE_URL = re.compile(r"(https?://|www\.)\S+", re.I)
RE_SEM_PALAVRA = re.compile(r"\S*[\\/@]\S*|\S+\.\w{1,6}\b")
RE_PALAVRA = re.compile(r"[^\W\d_]{4,}", re.U)
RE_MODELO = re.compile(r"claude-([a-z]+)-(\d+)(?:-(\d{1,2}))?(?!\d)")
RE_COMANDO = re.compile(r"<command-name>\s*/?([^<\s]+)\s*</command-name>")
RE_TIMESTAMP_ORCA = re.compile(r"-?\d{8}T\d{4,6}.*$")
RE_UUIDISH = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-", re.I)


# ---------------------------------------------------------------------------
# utilidades
# ---------------------------------------------------------------------------
def ler_data(ts):
    """ISO UTC -> datetime no fuso local. None se inválido."""
    if not isinstance(ts, str) or not ts:
        return None
    s = ts.strip().replace("Z", "+00:00")
    m = re.match(r"^(.*T\d\d:\d\d:\d\d)(\.\d+)?(.*)$", s)
    if m:
        frac = (m.group(2) or "")[:7].ljust(7, "0") if m.group(2) else ""
        s = m.group(1) + frac + m.group(3)
    try:
        d = dt.datetime.fromisoformat(s)
    except ValueError:
        return None
    if d.tzinfo is None:
        d = d.replace(tzinfo=dt.timezone.utc)
    return d.astimezone()


def sem_acento(txt):
    return "".join(c for c in unicodedata.normalize("NFD", txt) if unicodedata.category(c) != "Mn")


def contar_linhas(txt):
    if not isinstance(txt, str) or not txt:
        return 0
    return len(txt.splitlines()) or 1


def nome_modelo(mid):
    """'claude-opus-5-5' -> ('Opus 5.5', 'opus', 5, 5). None para ids não reconhecidos."""
    if not isinstance(mid, str):
        return None
    m = RE_MODELO.search(mid)
    if not m:
        return None
    familia, maior, menor = m.group(1), int(m.group(2)), m.group(3)
    versao = "%d.%s" % (maior, menor) if menor is not None else str(maior)
    return ("%s %s" % (familia.capitalize(), versao), familia, maior,
            int(menor) if menor is not None else None)


def preco_de(mid):
    info = nome_modelo(mid)
    if not info:
        return PRECO_PADRAO
    _, familia, maior, menor = info
    return PRECOS_ESTIMADOS.get((familia, maior, menor),
                                PRECOS_ESTIMADOS.get((familia, maior, None), PRECO_PADRAO))


def nome_ferramenta(nome):
    if not isinstance(nome, str):
        return "?"
    if nome.startswith("mcp__"):
        partes = nome.split("__")
        servidor = partes[1] if len(partes) > 1 else ""
        acao = partes[-1] if len(partes) > 2 else servidor
        servidor = servidor.replace("_", " ").strip()
        if not servidor or RE_UUIDISH.match(servidor) or "@" in servidor:
            return acao
        if acao.endswith("_tool"):
            acao = acao[:-5]
        rotulo = "%s (%s)" % (acao, servidor)
        return rotulo if len(rotulo) <= 24 else acao
    return nome


# ---------------------------------------------------------------------------
# agrupamento de projetos
# ---------------------------------------------------------------------------
AVULSAS = "Sessões avulsas"
PESSOAL = "Pasta pessoal"
CONTEINERES = {"inteli", "downloads", "documentos", "documents", "desktop", "onedrive",
               "área de trabalho", "area de trabalho", "projetos", "projects", "repos",
               "src", "code", "dev", "git", "github", "workspace", "workspaces"}


def _partes(caminho):
    return [p for p in re.split(r"[\\/]+", caminho) if p and not re.match(r"^[A-Za-z]:$", p)]


def _limpar_orca(nome):
    corte = nome.lower().find("-auto")
    if corte > 0:
        nome = nome[:corte]
    nome = RE_TIMESTAMP_ORCA.sub("", nome)
    return nome.strip("-_ ") or "orca"


def legivel(nome):
    nome = nome.strip()
    if "@" in nome:
        nome = nome.split("@")[0]
    return nome or "Projeto"


def projeto_de(cwd, home_partes):
    if not isinstance(cwd, str) or not cwd.strip():
        return AVULSAS
    partes = _partes(cwd)
    baixo = [p.lower() for p in partes]
    hb = [p.lower() for p in home_partes]
    if baixo == hb:
        return PESSOAL
    if hb and baixo[: len(hb)] == hb:
        rel, rel_b = partes[len(hb):], baixo[len(hb):]
    else:
        # fora da home: usa só a última parte (sem worktrees nem .claude)
        if ".claude" in baixo:
            partes = partes[: baixo.index(".claude")]
        if any(p.startswith("scratch") or p in ("tmp", "temp") for p in baixo) or not partes:
            return AVULSAS
        return legivel(partes[-1])
    if not rel:
        return PESSOAL
    # descartes
    if rel_b[0] in ("appdata", "tmp", "temp", "library") or rel_b[0].startswith("."):
        return AVULSAS  # AppData, .codex, .claude (spares) e afins
    if any(p.startswith("scratch") for p in rel_b) or any(p in ("temp", "tmp") for p in rel_b):
        return AVULSAS
    for i in range(len(rel_b) - 1):
        if rel_b[i] == ".claude" and rel_b[i + 1] == "spares":
            return AVULSAS
    # worktrees e pasta .claude do repositório: volta para o pai
    if ".claude" in rel_b:
        i = rel_b.index(".claude")
        rel, rel_b = rel[:i], rel_b[:i]
        if not rel:
            return AVULSAS
    # orca/workspaces/<nome>...
    if rel_b[0] == "orca":
        if len(rel) >= 3 and rel_b[1] == "workspaces":
            return legivel(_limpar_orca(rel[2]))
        return AVULSAS
    # contêineres genéricos: pula enquanto for contêiner
    i = 0
    while i < len(rel) - 1 and rel_b[i] in CONTEINERES:
        i += 1
    return legivel(rel[i])


# ---------------------------------------------------------------------------
# leitura do histórico
# ---------------------------------------------------------------------------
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


class Coleta:
    def __init__(self, ano, home_partes):
        self.ano = ano
        self.home_partes = home_partes
        self.vistos_uuid = set()
        self.vistos_uso = set()
        self.vistas_ferramentas = set()
        self.eventos = defaultdict(list)       # sessão -> [(datetime, projeto)]
        self.humanas = []                      # (datetime, sessão, projeto, texto)
        self.tokens = Counter()
        self.custo = 0.0
        self.saida_modelo = Counter()
        self.ferramentas = Counter()
        self.skills = Counter()
        self.agentes = Counter()
        self.linhas = 0
        self.comandos = 0
        self.arquivos = set()
        self.palavras_claude = 0

    def no_ano(self, d):
        return d is not None and d.year == self.ano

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
        proj = projeto_de(reg.get("cwd"), self.home_partes)
        if not reg.get("isSidechain"):
            # horas contam só a conversa principal; subagentes não somam tempo
            self.eventos[sessao].append((d, proj))
        msg = reg.get("message") if isinstance(reg.get("message"), dict) else {}

        if tipo == "user":
            txt = texto_humano(reg)
            if txt is not None:
                self.humanas.append((d, sessao, proj, txt))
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
            self._arquivo(ent.get("file_path"))
        elif nome == "Edit":
            self.linhas += contar_linhas(ent.get("new_string"))
            self._arquivo(ent.get("file_path"))
        elif nome == "MultiEdit":
            for e in ent.get("edits") or []:
                if isinstance(e, dict):
                    self.linhas += contar_linhas(e.get("new_string"))
            self._arquivo(ent.get("file_path"))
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

    def _arquivo(self, fp):
        if isinstance(fp, str) and fp.strip():
            n = fp.strip().replace("\\", "/")
            if re.match(r"^[A-Za-z]:/", n):
                n = n.lower()
            self.arquivos.add(n)


def ler_tudo(pasta, coleta):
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
    return lidos


# ---------------------------------------------------------------------------
# cálculos
# ---------------------------------------------------------------------------
def calcular_tempo(eventos):
    """Soma intervalos <= 15 min entre eventos consecutivos de cada sessão.
    O intervalo é creditado ao projeto e ao dia do evento que o encerra."""
    por_sessao, por_projeto, por_dia = {}, Counter(), Counter()
    for sessao, evs in eventos.items():
        evs.sort(key=lambda x: x[0])
        total = 0.0
        for (a, _), (b, proj) in zip(evs, evs[1:]):
            delta = (b - a).total_seconds()
            if 0 < delta <= PAUSA_MAX_S:
                total += delta
                por_projeto[proj] += delta
                por_dia[b.date()] += delta
        por_sessao[sessao] = total
    return por_sessao, por_projeto, por_dia


def maior_sequencia(dias):
    melhor, ini, fim = 0, None, None
    ordenados = sorted(dias)
    i = 0
    while i < len(ordenados):
        j = i
        while j + 1 < len(ordenados) and ordenados[j + 1] - ordenados[j] == dt.timedelta(days=1):
            j += 1
        if j - i + 1 > melhor:
            melhor, ini, fim = j - i + 1, ordenados[i], ordenados[j]
        i = j + 1
    return melhor, ini, fim


def palavras_do_ano(textos):
    contagem, grafias = Counter(), defaultdict(Counter)
    for t in textos:
        if len(t) > 3000:
            continue
        t = RE_URL.sub(" ", t)
        t = RE_SEM_PALAVRA.sub(" ", t)
        for w in RE_PALAVRA.findall(t):
            baixa = w.lower()
            chave = sem_acento(baixa)
            if baixa in PALAVRAS_VAZIAS or chave in PALAVRAS_VAZIAS:
                continue
            contagem[chave] += 1
            grafias[chave][baixa] += 1
    return [(grafias[k].most_common(1)[0][0], n) for k, n in contagem.most_common()]


def bordoes(textos):
    contagem, grafias = Counter(), defaultdict(Counter)
    for t in textos:
        s = " ".join(t.split())
        if not (2 <= len(s) <= 24) or s.startswith("/") or s[-1] in ".!?…;:,":
            continue
        chave = s.lower()
        contagem[chave] += 1
        grafias[chave][s] += 1
    return [(grafias[k].most_common(1)[0][0], n) for k, n in contagem.most_common()]


def horas(seg, casas=1):
    return round(seg / 3600.0, casas)


def montar(coleta, nome, hoje):
    ano = coleta.ano
    humanas = sorted(coleta.humanas, key=lambda x: x[0])
    textos = [h[3] for h in humanas]
    por_sessao, seg_projeto, seg_dia = calcular_tempo(coleta.eventos)

    msgs_dia = Counter(h[0].date() for h in humanas)
    msgs_proj = Counter(h[2] for h in humanas)
    por_hora = [0] * 24
    por_semana = [0] * 7
    for h in humanas:
        por_hora[h[0].hour] += 1
        por_semana[(h[0].weekday() + 1) % 7] += 1  # domingo = 0

    dias = set(msgs_dia)
    primeiro = min(dias) if dias else None
    fim = min(hoje, dt.date(ano, 12, 31))
    seq, seq_ini, seq_fim = maior_sequencia(dias)
    conversas = {h[1] for h in humanas}

    tok = coleta.tokens
    total_tokens = sum(tok[k] for k in ("entrada", "saida", "cache_leitura", "cache_escrita"))
    palavras = palavras_do_ano(textos)
    frases = bordoes(textos)

    def pos(lista, i):
        return lista[i] if len(lista) > i else ("", 0)

    base = {
        "ano": ano,
        "hoje": hoje.isoformat(),
        "mensagens": len(humanas),
        "conversas": len(conversas),
        "tokens_total": total_tokens,
        "tokens_claude": tok["saida"],
        "tokens": {k: tok[k] for k in ("entrada", "saida", "cache_leitura", "cache_escrita")},
        "custo_usd": int(round(coleta.custo)),
        "horas": int(round(sum(por_sessao.values()) / 3600.0)),
        "conversa_mais_longa_h": horas(max([por_sessao[s] for s in conversas] or [0])),
        "sequencia_dias": seq,
        "sequencia_inicio": seq_ini.isoformat() if seq_ini else "",
        "sequencia_fim": seq_fim.isoformat() if seq_fim else "",
        "dias_ativos": len(dias),
        "dias_periodo": ((fim - primeiro).days + 1) if primeiro else 0,
        "primeiro_dia": primeiro.isoformat() if primeiro else "",
        "hora_pico": max(range(24), key=lambda i: por_hora[i]) if humanas else 0,
        "madrugada": sum(por_hora[0:5]),
        "palavras_voce": sum(len(t.split()) for t in textos),
        "palavras_claude": coleta.palavras_claude,
        "palavra1": pos(palavras, 0)[0],
        "palavra1_n": pos(palavras, 0)[1],
        "palavra2": pos(palavras, 1)[0],
        "palavra2_n": pos(palavras, 1)[1],
        "bordao": pos(frases, 0)[0],
        "bordao_n": pos(frases, 0)[1],
        "bordao2": pos(frases, 1)[0],
        "bordao2_n": pos(frases, 1)[1],
        "linhas": coleta.linhas,
        "comandos": coleta.comandos,
        "arquivos": len(coleta.arquivos),
    }

    projetos = [
        {"nome": p, "mensagens": n, "horas": horas(seg_projeto.get(p, 0))}
        for p, n in msgs_proj.most_common() if p != AVULSAS
    ][:5]

    def top(cont):
        return [{"nome": k, "usos": v} for k, v in cont.most_common(5)]

    total_saida = sum(coleta.saida_modelo.values())
    modelos = [
        {"nome": k, "tokens_saida": v, "pct": round(100.0 * v / total_saida, 1) if total_saida else 0.0}
        for k, v in coleta.saida_modelo.most_common() if v > 0
    ]

    recorde = {"data": "", "mensagens": 0, "horas": 0.0}
    if msgs_dia:
        dia, n = max(msgs_dia.items(), key=lambda kv: (kv[1], seg_dia.get(kv[0], 0)))
        recorde = {"data": dia.isoformat(), "mensagens": n, "horas": horas(seg_dia.get(dia, 0))}

    return {
        "ano": ano,
        "nome": nome,
        "periodo": {"inicio": base["primeiro_dia"], "fim": fim.isoformat() if primeiro else ""},
        "base": base,
        "top_projetos": projetos,
        "top_ferramentas": top(coleta.ferramentas),
        "top_skills": top(coleta.skills),
        "top_agentes": top(coleta.agentes),
        "modelos": modelos,
        "dia_recorde": recorde,
        "por_hora": por_hora,
        "por_dia_semana": por_semana,
        "top_palavras": [{"palavra": p, "n": n} for p, n in palavras[:5]],
    }


def resumo(dados, arquivos_lidos, segundos, saida):
    b = dados["base"]
    linhas = [
        "Retrospectiva %d de %s (%d arquivos lidos em %.1f s)" % (dados["ano"], dados["nome"], arquivos_lidos, segundos),
        "  %d mensagens em %d conversas, %d dias ativos de %d" % (b["mensagens"], b["conversas"], b["dias_ativos"], b["dias_periodo"]),
        "  %s tokens (%s escritos pelo Claude), custo estimado US$ %d" % (
            format(b["tokens_total"], ",").replace(",", "."), format(b["tokens_claude"], ",").replace(",", "."), b["custo_usd"]),
        "  %d h de conversa, a mais longa com %.1f h, sequência de %d dias" % (b["horas"], b["conversa_mais_longa_h"], b["sequencia_dias"]),
        "  %d linhas escritas, %d comandos, %d arquivos" % (b["linhas"], b["comandos"], b["arquivos"]),
        "  palavra do ano: %s (%d), bordão: \"%s\" (%d)" % (b["palavra1"] or "-", b["palavra1_n"], b["bordao"] or "-", b["bordao_n"]),
        "  projeto nº 1: %s" % (dados["top_projetos"][0]["nome"] if dados["top_projetos"] else "-"),
        "JSON salvo em %s" % saida,
    ]
    print("\n".join(linhas))


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(errors="replace")
        except Exception:
            pass
    hoje = dt.date.today()
    ap = argparse.ArgumentParser(description="Gera a retrospectiva anual do Claude Code.")
    ap.add_argument("--saida", required=True, help="arquivo JSON de saída")
    ap.add_argument("--nome", default="Você", help="nome exibido na retrospectiva")
    ap.add_argument("--ano", type=int, default=hoje.year, help="ano da retrospectiva (padrão: atual)")
    ap.add_argument("--pasta", default=os.path.join("~", ".claude", "projects"), help="pasta do histórico")
    args = ap.parse_args(argv)

    pasta = os.path.abspath(os.path.expanduser(args.pasta))
    if not os.path.isdir(pasta):
        print("Pasta de histórico não encontrada: %s" % pasta, file=sys.stderr)
        return 1

    inicio = dt.datetime.now()
    coleta = Coleta(args.ano, _partes(os.path.expanduser("~")))
    lidos = ler_tudo(pasta, coleta)
    dados = montar(coleta, args.nome, hoje)

    saida = os.path.abspath(os.path.expanduser(args.saida))
    pasta_saida = os.path.dirname(saida)
    if pasta_saida:
        os.makedirs(pasta_saida, exist_ok=True)
    with open(saida, "w", encoding="utf-8") as fh:
        json.dump(dados, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    resumo(dados, lidos, (dt.datetime.now() - inicio).total_seconds(), saida)
    return 0


if __name__ == "__main__":
    sys.exit(main())
