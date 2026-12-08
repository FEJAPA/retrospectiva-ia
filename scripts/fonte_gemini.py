"""Fonte Gemini CLI (experimental): ~/.gemini/tmp/<hash-do-projeto>/chats/.

Um arquivo por sessão. Formato antigo: JSON único (objeto com sessionId, projectHash,
startTime, lastUpdated e messages[], ou só a lista de mensagens). Formato novo: JSONL,
uma mensagem (ou um cabeçalho da sessão) por linha.
Mensagem: type (user/gemini), id, timestamp, content, model, tokens
{input, output, cached, thoughts, tool, total} e toolCalls[{id, name, args}].
O arquivo não traz o caminho do projeto, só o hash: sem nome, sem top_projetos.
"""

import glob
import json
import os
import re

from nucleo import AVULSAS, contar_linhas, ler_data, legivel, modelo_legivel

ID = "gemini-cli"
SUPORTADAS = ("tokens", "horas", "projetos", "ferramentas", "modelos", "codigo", "palavras")

TIPOS_USUARIO = ("user",)
TIPOS_IA = ("gemini", "model", "assistant")
NOMES_SHELL = {"run_shell_command", "shell"}
RE_HASH = re.compile(r"^[0-9a-f]{32,}$", re.I)


def pasta_padrao():
    return os.path.join(os.path.expanduser("~"), ".gemini")


def arquivos(pasta):
    achados = []
    for ext in ("*.json", "*.jsonl"):
        achados += glob.glob(os.path.join(pasta, "tmp", "*", "chats", ext))
    return sorted(set(achados))


def _texto(conteudo):
    if isinstance(conteudo, str):
        return conteudo
    if isinstance(conteudo, dict):
        conteudo = conteudo.get("parts") or [conteudo]
    if isinstance(conteudo, list):
        return "\n".join(p.get("text") for p in conteudo
                         if isinstance(p, dict) and isinstance(p.get("text"), str))
    return ""


def _carregar(caminho):
    """(cabeçalho, mensagens) aceitando JSON único ou JSONL."""
    try:
        with open(caminho, "r", encoding="utf-8", errors="replace") as fh:
            bruto = fh.read()
    except OSError:
        return {}, []
    cab, msgs = {}, []
    try:
        dados = json.loads(bruto)
    except ValueError:
        dados = None
        for linha in bruto.splitlines():
            try:
                reg = json.loads(linha)
            except ValueError:
                continue
            if not isinstance(reg, dict):
                continue
            if isinstance(reg.get("message"), dict):
                reg = reg["message"]
            if isinstance(reg.get("messages"), list):
                cab.update({k: v for k, v in reg.items() if k != "messages"})
                msgs += [m for m in reg["messages"] if isinstance(m, dict)]
            elif reg.get("type") is not None:
                msgs.append(reg)
            else:
                cab.update(reg)
        return cab, msgs
    if isinstance(dados, list):
        return {}, [m for m in dados if isinstance(m, dict)]
    if isinstance(dados, dict):
        cab = {k: v for k, v in dados.items() if k != "messages"}
        return cab, [m for m in (dados.get("messages") or []) if isinstance(m, dict)]
    return {}, []


def _projeto(caminho):
    """Nome do projeto só quando há algo legível: pasta não-hash ou arquivo .project_root."""
    pasta_proj = os.path.dirname(os.path.dirname(caminho))
    raiz = os.path.join(pasta_proj, ".project_root")
    if os.path.isfile(raiz):
        try:
            with open(raiz, "r", encoding="utf-8", errors="replace") as fh:
                return fh.read().strip() or None, True
        except OSError:
            pass
    nome = os.path.basename(pasta_proj)
    if nome and not RE_HASH.match(nome):
        return legivel(nome), False
    return None, False


def ler_arquivo(caminho, coleta, vistas):
    cab, msgs = _carregar(caminho)
    if not msgs:
        return False
    sessao = cab.get("sessionId") or os.path.splitext(os.path.basename(caminho))[0]
    if sessao in vistas:
        return False
    vistas.add(sessao)
    nome_proj, eh_caminho = _projeto(caminho)
    if nome_proj is None:
        proj = AVULSAS
    else:
        proj = coleta.projeto(nome_proj) if eh_caminho else nome_proj
    padrao_ts = cab.get("startTime")
    vistos_msg, vistos_call = set(), set()
    for m in msgs:
        tipo = str(m.get("type") or m.get("role") or "").lower()
        if tipo not in TIPOS_USUARIO + TIPOS_IA:
            continue  # info, error, warning etc.
        d = ler_data(m.get("timestamp") or padrao_ts)
        if not coleta.no_ano(d):
            continue
        mid = m.get("id")
        if mid:
            if mid in vistos_msg:
                continue
            vistos_msg.add(mid)
        txt = _texto(m.get("content")).strip()
        coleta.evento(sessao, d, proj)
        if tipo in TIPOS_USUARIO:
            # comandos de barra (/stats, /chat) não são mensagens para a IA
            if txt and not txt.startswith("/"):
                coleta.humana(d, sessao, proj, txt)
            continue
        coleta.palavras_claude += len(txt.split())
        if modelo_legivel(m.get("model")):
            coleta.msgs_modelo[modelo_legivel(m.get("model"))] += 1
        tok = m.get("tokens") if isinstance(m.get("tokens"), dict) else {}
        if tok:
            ent = int(tok.get("input") or 0)
            cache = int(tok.get("cached") or 0)  # já incluído em input
            ferr = int(tok.get("tool") or 0)
            saida = int(tok.get("output") or 0) + int(tok.get("thoughts") or 0)
            coleta.somar_tokens(entrada=ent - cache + ferr, saida=saida,
                                cache_leitura=cache, modelo=m.get("model"))
        for c in m.get("toolCalls") or []:
            if not isinstance(c, dict):
                continue
            cid = c.get("id")
            if cid:
                if cid in vistos_call:
                    continue
                vistos_call.add(cid)
            nome = c.get("name")
            if not isinstance(nome, str) or not nome:
                continue
            coleta.ferramentas[nome] += 1
            args = c.get("args") if isinstance(c.get("args"), dict) else {}
            if nome in NOMES_SHELL:
                coleta.comandos += 1
            elif nome == "write_file":
                coleta.linhas += contar_linhas(args.get("content"))
                coleta.arquivo(args.get("file_path") or args.get("path"))
            elif nome in ("replace", "edit"):
                coleta.linhas += contar_linhas(args.get("new_string"))
                coleta.arquivo(args.get("file_path") or args.get("path"))
    return True


def ler(pasta, coleta):
    vistas = set()
    for caminho in arquivos(pasta):
        if ler_arquivo(caminho, coleta, vistas):
            coleta.arquivos_lidos += 1
    return coleta.arquivos_lidos
