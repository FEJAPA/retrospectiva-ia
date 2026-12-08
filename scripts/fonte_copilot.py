"""Fonte GitHub Copilot CLI (experimental): ~/.copilot/session-state/.

Formato atual: uma pasta por sessão com events.jsonl (ou <id>.jsonl solto), uma linha
por evento {type, id, timestamp, data}. Usados: session.start (cwd, modelo),
session.model_change, user.message, assistant.message (toolRequests),
tool.execution_start e assistant.usage (tokens).
Formato antigo: ~/.copilot/history-session-state/*.json com chatMessages[].
Pastas só com travas (inuse.*.lock) não têm conversa e são ignoradas.
Custo fica null: o Copilot é cobrado por assinatura.
"""

import glob
import json
import os

from nucleo import contar_linhas, ler_data, modelo_legivel, nome_ferramenta

ID = "copilot-cli"
SUPORTADAS = ("tokens", "horas", "projetos", "ferramentas", "skills", "agentes",
              "modelos", "codigo", "palavras")

NOMES_SHELL = {"bash", "powershell", "shell", "run_in_terminal"}
MARCADORES_CONTEXTO = ("<environment_context", "<system", "<reminder", "<current_datetime")


def pasta_padrao():
    return os.path.join(os.path.expanduser("~"), ".copilot")


def arquivos(pasta):
    estado = os.path.join(pasta, "session-state")
    achados = glob.glob(os.path.join(estado, "*", "events.jsonl"))
    achados += glob.glob(os.path.join(estado, "*.jsonl"))
    achados += glob.glob(os.path.join(pasta, "history-session-state", "*.json"))
    return sorted(set(achados))


def sessoes_vazias(pasta):
    """Pastas de sessão sem nenhum arquivo de eventos (só travas)."""
    estado = os.path.join(pasta, "session-state")
    return [p for p in glob.glob(os.path.join(estado, "*"))
            if os.path.isdir(p) and not os.path.basename(p).startswith(".")
            and not os.path.isfile(os.path.join(p, "events.jsonl"))]


def _args(v):
    if isinstance(v, dict):
        return v
    if isinstance(v, str):
        try:
            r = json.loads(v)
            return r if isinstance(r, dict) else {}
        except ValueError:
            return {}
    return {}


def _ferramenta(coleta, nome, args):
    if not isinstance(nome, str) or not nome:
        return
    coleta.ferramentas[nome_ferramenta(nome)] += 1
    base = nome.lower()
    if base in NOMES_SHELL:
        coleta.comandos += 1
    elif base == "create":
        coleta.linhas += contar_linhas(args.get("file_text") or args.get("content"))
        coleta.arquivo(args.get("path") or args.get("file_path"))
    elif base in ("edit", "str_replace", "str_replace_editor"):
        coleta.linhas += contar_linhas(args.get("new_str") or args.get("new_string"))
        coleta.arquivo(args.get("path") or args.get("file_path"))
    elif base == "skill":
        s = args.get("skill") or args.get("name")
        if isinstance(s, str) and s.strip():
            coleta.skills[s.strip()] += 1
    elif base == "task":
        a = args.get("agent_type") or args.get("subagent_type") or "task"
        if isinstance(a, str):
            coleta.agentes[a] += 1


def _texto_usuario(data):
    txt = data.get("content")
    if not isinstance(txt, str):
        return None
    limpo = txt.strip()
    if not limpo or limpo.lower().startswith(MARCADORES_CONTEXTO):
        return None
    if data.get("source") not in (None, "user"):
        return None
    if limpo.startswith("/"):
        return None  # comandos de barra
    return limpo


def _ler_eventos(caminho, coleta, vistas):
    regs = []
    try:
        with open(caminho, "r", encoding="utf-8", errors="replace") as fh:
            for linha in fh:
                try:
                    reg = json.loads(linha)
                except ValueError:
                    continue
                if isinstance(reg, dict):
                    regs.append(reg)
    except OSError:
        return False
    if not regs:
        return False
    sessao = os.path.basename(os.path.dirname(caminho)) if caminho.endswith("events.jsonl") \
        else os.path.splitext(os.path.basename(caminho))[0]
    for reg in regs:
        if reg.get("type") == "session.start":
            sessao = (reg.get("data") or {}).get("sessionId") or sessao
            break
    if sessao in vistas:
        return False
    vistas.add(sessao)
    cwd, modelo = None, None
    vistos_ev, vistos_call = set(), set()
    usou_execucao = any(r.get("type") == "tool.execution_start" for r in regs)
    for reg in regs:
        tipo = reg.get("type") or ""
        data = reg.get("data") if isinstance(reg.get("data"), dict) else {}
        if tipo == "session.start":
            ctx = data.get("context") if isinstance(data.get("context"), dict) else {}
            cwd = ctx.get("cwd") or data.get("cwd") or ctx.get("gitRoot") or cwd
            modelo = data.get("selectedModel") or data.get("model") or modelo
            continue
        if tipo == "session.model_change":
            modelo = data.get("newModel") or data.get("model") or modelo
            continue
        if tipo == "session.info" and data.get("cwd"):
            cwd = data["cwd"]
        eid = reg.get("id")
        if eid:
            if eid in vistos_ev:
                continue
            vistos_ev.add(eid)
        d = ler_data(reg.get("timestamp"))
        if not coleta.no_ano(d):
            continue
        proj = coleta.projeto(cwd)
        if tipo == "user.message":
            txt = _texto_usuario(data)
            coleta.evento(sessao, d, proj)
            if txt is not None:
                coleta.humana(d, sessao, proj, txt)
        elif tipo == "assistant.message":
            coleta.evento(sessao, d, proj)
            txt = data.get("content")
            if isinstance(txt, str) and txt.strip():
                coleta.palavras_claude += len(txt.split())
                nome = modelo_legivel(data.get("model") or modelo)
                if nome:
                    coleta.msgs_modelo[nome] += 1
            if not usou_execucao:
                for req in data.get("toolRequests") or []:
                    if not isinstance(req, dict):
                        continue
                    cid = req.get("toolCallId")
                    if cid and cid in vistos_call:
                        continue
                    vistos_call.add(cid)
                    _ferramenta(coleta, req.get("name"), _args(req.get("arguments")))
        elif tipo == "tool.execution_start":
            coleta.evento(sessao, d, proj)
            cid = data.get("toolCallId")
            if cid and cid in vistos_call:
                continue
            vistos_call.add(cid)
            _ferramenta(coleta, data.get("toolName") or data.get("name"), _args(data.get("arguments")))
        elif tipo == "assistant.usage":
            coleta.somar_tokens(entrada=data.get("inputTokens"), saida=data.get("outputTokens"),
                                cache_leitura=data.get("cacheReadTokens"),
                                cache_escrita=data.get("cacheWriteTokens"),
                                modelo=data.get("model") or modelo)
    return True


def _ler_legado(caminho, coleta, vistas):
    try:
        with open(caminho, "r", encoding="utf-8", errors="replace") as fh:
            dados = json.load(fh)
    except (OSError, ValueError):
        return False
    if not isinstance(dados, dict):
        return False
    sessao = dados.get("sessionId") or os.path.splitext(os.path.basename(caminho))[0]
    if sessao in vistas:
        return False
    vistas.add(sessao)
    d = ler_data(dados.get("startTime"))
    if not coleta.no_ano(d):
        return False
    proj = coleta.projeto(dados.get("cwd"))
    for m in dados.get("chatMessages") or []:
        if not isinstance(m, dict):
            continue
        coleta.evento(sessao, d, proj)
        if m.get("role") == "user":
            txt = _texto_usuario({"content": m.get("content")})
            if txt is not None:
                coleta.humana(d, sessao, proj, txt)
        elif m.get("role") == "assistant":
            if isinstance(m.get("content"), str):
                coleta.palavras_claude += len(m["content"].split())
            for c in m.get("tool_calls") or []:
                f = c.get("function") if isinstance(c, dict) else None
                if isinstance(f, dict):
                    _ferramenta(coleta, f.get("name"), _args(f.get("arguments")))
    return True


def ler(pasta, coleta):
    vistas = set()
    for caminho in arquivos(pasta):
        if caminho.endswith(".jsonl"):
            ok = _ler_eventos(caminho, coleta, vistas)
        else:
            ok = _ler_legado(caminho, coleta, vistas)
        if ok:
            coleta.arquivos_lidos += 1
    return coleta.arquivos_lidos
