"""Fonte Codex: ~/.codex/sessions/**/rollout-*.jsonl e ~/.codex/archived_sessions.

Cada linha é {timestamp, type, payload}. Usados:
- session_meta: id da sessão e cwd;
- turn_context: modelo e cwd de cada turno;
- response_item/message: mensagens (user/assistant);
- response_item/custom_tool_call, function_call, local_shell_call: ferramentas;
- token_usage_record (preferido) ou event_msg/token_count: tokens.
"""

import glob
import json
import os
import re

from nucleo import AVULSAS, ler_data, modelo_legivel, nome_ferramenta

ID = "codex"
SUPORTADAS = ("tokens", "horas", "projetos", "ferramentas", "modelos", "codigo", "palavras")

# Prefixos de mensagens "user" que são contexto injetado pelo ambiente, não digitação
MARCADORES_CONTEXTO = (
    "<environment_context", "<user_instructions", "<instructions", "# agents.md instructions",
    "<permissions instructions", "<turn_aborted", "<user_shell_command", "<subagent",
    "<skill", "<collaboration_mode", "<developer", "<system",
)
NOMES_SHELL = {"shell", "exec_command", "shell_command", "local_shell", "local_shell_call",
               "container.exec", "unified_exec"}
RE_TOOLS_CODIGO = re.compile(r"\btools\.([A-Za-z_][\w]*)\s*\(")
RE_PATCH = re.compile(r"\*\*\* Begin Patch(.*?)\*\*\* End Patch", re.S)
RE_PATCH_ARQ = re.compile(r"^\*\*\* (?:Add|Update) File:\s*(.+?)\s*$", re.M)
# o app do Codex cria uma pasta por conversa em Documents/Codex/<data>/<nome>
RE_PASTA_CONVERSA = re.compile(r"[\\/]codex[\\/]\d{4}-\d{2}-\d{2}([\\/]|$)", re.I)
RE_UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", re.I)


def pasta_padrao():
    return os.environ.get("CODEX_HOME") or os.path.join(os.path.expanduser("~"), ".codex")


def arquivos(pasta):
    achados = []
    for sub in ("sessions", "archived_sessions"):
        achados += glob.glob(os.path.join(pasta, sub, "**", "rollout-*.jsonl"), recursive=True)
    return sorted(set(achados))


def _nome_ferramenta(nome):
    if not isinstance(nome, str) or not nome:
        return None
    if nome.startswith("mcp__"):
        return nome_ferramenta(nome)
    return nome.replace("__", ".")


def _patch(coleta, texto):
    """Linhas acrescentadas e arquivos tocados em blocos apply_patch."""
    if not isinstance(texto, str) or "*** Begin Patch" not in texto:
        return
    for bloco in RE_PATCH.findall(texto):
        if "\n" not in bloco and "\\n" in bloco:
            bloco = bloco.replace("\\n", "\n")
        for arq in RE_PATCH_ARQ.findall(bloco):
            coleta.arquivo(arq)
        for ln in bloco.splitlines():
            if ln.startswith("+") and not ln.startswith("+++"):
                coleta.linhas += 1


def _texto_usuario(payload):
    """Texto digitado pela pessoa ou None se a mensagem for só contexto injetado."""
    meta = payload.get("internal_chat_message_metadata_passthrough") or {}
    kinds = meta.get("content_item_kinds") or []
    proven = meta.get("content_item_metadata") or []
    pedacos, algum_humano = [], False
    for i, item in enumerate(payload.get("content") or []):
        if not isinstance(item, dict):
            continue
        kind = kinds[i] if i < len(kinds) and isinstance(kinds[i], str) else ""
        prov = proven[i].get("provenance") if i < len(proven) and isinstance(proven[i], dict) else None
        if isinstance(prov, dict) and prov.get("type") not in (None, "user"):
            continue  # gerado pelo ambiente (harness, hooks)
        if kind and not kind.startswith("user."):
            continue
        t = item.get("type")
        if t in ("input_image", "image"):
            algum_humano = True
            continue
        txt = item.get("text")
        if not isinstance(txt, str):
            continue
        limpo = txt.strip()
        if not limpo or limpo.lower().startswith(MARCADORES_CONTEXTO):
            continue
        if re.match(r"^</?image\b[^>]*>$", limpo):
            continue
        algum_humano = True
        # anexos chegam como "# Files mentioned by the user: ... ## My request: <texto>"
        if "## My request:" in limpo:
            limpo = limpo.split("## My request:", 1)[1].strip()
        if limpo:
            pedacos.append(limpo)
    if not algum_humano:
        return None
    # só anexo ou imagem, sem pedido escrito, ainda é mensagem da pessoa
    return "\n".join(pedacos).strip()


def ler_arquivo(caminho, coleta, sessoes_vistas):
    m = RE_UUID.findall(os.path.basename(caminho))
    sessao = m[-1] if m else os.path.basename(caminho)
    cwd = None
    modelo = None
    modelo_turno = {}
    vistos_msg, vistos_call, vistos_resp, vistos_cmd = set(), set(), set(), set()
    usou_registro = False
    contagens = []          # (datetime, total cumulativo) dos token_count
    cmds_itens = cmds_chamadas = 0
    try:
        fh = open(caminho, "r", encoding="utf-8", errors="replace")
    except OSError:
        return False
    regs = []
    with fh:
        for linha in fh:
            try:
                reg = json.loads(linha)
            except ValueError:
                continue
            if isinstance(reg, dict):
                regs.append(reg)

    # primeiro passe: metadados (id da sessão, modelos por turno)
    for reg in regs:
        tipo = reg.get("type")
        p = reg.get("payload") if isinstance(reg.get("payload"), dict) else {}
        if tipo == "session_meta":
            sessao = p.get("id") or p.get("session_id") or sessao
        elif tipo == "turn_context" and p.get("turn_id") and p.get("model"):
            modelo_turno[p["turn_id"]] = p["model"]
        elif tipo == "token_usage_record":
            usou_registro = True
    if sessao in sessoes_vistas:
        return False  # mesma sessão em sessions/ e archived_sessions/
    sessoes_vistas.add(sessao)

    for reg in regs:
        tipo = reg.get("type")
        p = reg.get("payload") if isinstance(reg.get("payload"), dict) else {}
        if tipo in ("message", "function_call", "custom_tool_call", "local_shell_call"):
            p, tipo = reg, "response_item"  # formato antigo, sem envelope
        d = ler_data(reg.get("timestamp"))
        if tipo == "session_meta":
            cwd = p.get("cwd") or cwd
            continue
        if tipo == "turn_context":
            cwd = p.get("cwd") or cwd
            modelo = p.get("model") or modelo
            continue
        if tipo == "event_msg" and p.get("type") == "token_count":
            info = p.get("info") or {}
            if not usou_registro and isinstance(info.get("total_token_usage"), dict) and d:
                contagens.append((d, info["total_token_usage"], modelo))
            continue
        if not coleta.no_ano(d):
            continue
        proj = AVULSAS if (cwd and RE_PASTA_CONVERSA.search(cwd)) else coleta.projeto(cwd)

        if tipo == "token_usage_record":
            rid = p.get("response_id") or reg.get("timestamp")
            if rid in vistos_resp:
                continue
            vistos_resp.add(rid)
            u = p.get("usage") or {}
            _somar(coleta, u, modelo_turno.get(p.get("turn_id"), modelo))
            continue
        if tipo == "event_msg":
            et = p.get("type")
            if et == "item_completed":
                item = p.get("item") or {}
                if item.get("type") == "CommandExecution" and item.get("id") not in vistos_cmd:
                    vistos_cmd.add(item.get("id"))
                    cmds_itens += 1
            continue
        if tipo != "response_item":
            continue

        pt = p.get("type")
        if pt == "message":
            role = p.get("role")
            if role not in ("user", "assistant"):
                continue
            chave = p.get("id") or (reg.get("timestamp"), role, json.dumps(p.get("content"))[:200])
            if chave in vistos_msg:
                continue
            vistos_msg.add(chave)
            if role == "user":
                txt = _texto_usuario(p)
                if txt is None:
                    continue
                coleta.evento(sessao, d, proj)
                coleta.humana(d, sessao, proj, txt)
            else:
                coleta.evento(sessao, d, proj)
                nome_mod = modelo_legivel(modelo)
                if nome_mod:
                    coleta.msgs_modelo[nome_mod] += 1
                for item in p.get("content") or []:
                    if isinstance(item, dict) and isinstance(item.get("text"), str):
                        coleta.palavras_claude += len(item["text"].split())
        elif pt in ("custom_tool_call", "function_call", "local_shell_call", "web_search_call"):
            cid = p.get("call_id") or p.get("id")
            if cid:
                if cid in vistos_call:
                    continue
                vistos_call.add(cid)
            coleta.evento(sessao, d, proj)
            nome = p.get("name") or ("web_search" if pt == "web_search_call" else
                                     "shell" if pt == "local_shell_call" else None)
            entrada = p.get("input") if isinstance(p.get("input"), str) else p.get("arguments")
            if not isinstance(entrada, str):
                entrada = json.dumps(entrada) if entrada is not None else ""
            internos = RE_TOOLS_CODIGO.findall(entrada) if nome == "exec" else []
            # no modo código, "exec" roda um script que chama as ferramentas de verdade
            for n in (internos or [nome]):
                rot = _nome_ferramenta(n)
                if not rot:
                    continue
                coleta.ferramentas[rot] += 1
                if n in NOMES_SHELL:
                    cmds_chamadas += 1
            _patch(coleta, entrada)

    # token_count traz o total acumulado; soma só os aumentos (repetições somam zero)
    anterior = {}
    for d, tot, mod in contagens:
        delta = {k: int(tot.get(k) or 0) - int(anterior.get(k) or 0) for k in tot}
        if coleta.no_ano(d) and any(v > 0 for v in delta.values()):
            _somar(coleta, {k: max(0, v) for k, v in delta.items()}, mod)
        anterior = tot
    coleta.comandos += cmds_itens if cmds_itens else cmds_chamadas
    return True


def _somar(coleta, u, modelo):
    """input_tokens já inclui o cache lido (convenção da OpenAI); separa as partes."""
    ent = int(u.get("input_tokens") or 0)
    cl = int(u.get("cached_input_tokens") or 0)
    ce = int(u.get("cache_write_input_tokens") or 0)
    sai = int(u.get("output_tokens") or 0)  # já inclui reasoning_output_tokens
    coleta.somar_tokens(entrada=ent - cl - ce, saida=sai, cache_leitura=cl,
                        cache_escrita=ce, modelo=modelo)


def ler(pasta, coleta):
    vistas = set()
    for caminho in arquivos(pasta):
        if ler_arquivo(caminho, coleta, vistas):
            coleta.arquivos_lidos += 1
    return coleta.arquivos_lidos
