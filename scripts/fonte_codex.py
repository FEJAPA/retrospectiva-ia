"""Fonte Codex: rollouts em ~/.codex/sessions e archived_sessions, mais o banco do app.

Rollout (rollout-*.jsonl, preferido por ser mais rico). Cada linha é {timestamp, type, payload}:
- session_meta: id da sessão e cwd;
- turn_context: modelo e cwd de cada turno;
- response_item/message: mensagens (user/assistant);
- response_item/custom_tool_call, function_call, local_shell_call: ferramentas;
- token_usage_record (preferido) ou event_msg/token_count: tokens.

Banco do app (state_N.sqlite + thread_history_N.sqlite, maior N). Só entram as conversas
sem rollout legível, deduplicadas pelo id. Lido sempre de uma cópia temporária:
- threads: cwd, modelo e marcas de subagente (subagentes ficam de fora);
- thread_spawn_edges: conversas filhas (subagentes);
- thread_items: userMessage, agentMessage, commandExecution, fileChange, mcpToolCall,
  dynamicToolCall, collabAgentToolCall, webSearch, imageView.
O banco não detalha tokens; se alguma conversa do ano vier só dele, tokens ficam null.

Subagentes ficam de fora nas duas origens (mensagens, horas e tokens), pelo mesmo critério
(`_subagente`); um id que o banco marca como subagente também exclui o rollout de mesmo id.
Nomes de ferramenta passam por CANONICOS, iguais nas duas origens.
"""

import glob
import json
import os
import re
import shutil
import sqlite3
import sys
import tempfile

from nucleo import AVULSAS, contar_linhas, ler_data, modelo_legivel, nome_ferramenta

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


def rollouts(pasta):
    achados = []
    for sub in ("sessions", "archived_sessions"):
        achados += glob.glob(os.path.join(pasta, sub, "**", "rollout-*.jsonl"), recursive=True)
    return sorted(set(achados))


def _banco_mais_novo(pasta, prefixo):
    """Caminho de <prefixo>_<N>.sqlite com o maior N; None se não houver."""
    melhor, num = None, -1
    for caminho in glob.glob(os.path.join(pasta, prefixo + "_*.sqlite")):
        m = re.match(r"^%s_(\d+)\.sqlite$" % prefixo, os.path.basename(caminho))
        if m and int(m.group(1)) > num:
            melhor, num = caminho, int(m.group(1))
    return melhor


def bancos(pasta):
    """(state, thread_history) mais novos, ou None se faltar algum dos dois."""
    estado = _banco_mais_novo(pasta, "state")
    historico = _banco_mais_novo(pasta, "thread_history")
    return (estado, historico) if estado and historico else None


def arquivos(pasta):
    """Rollouts e bancos encontrados (o --listar usa para saber se há histórico)."""
    return rollouts(pasta) + list(bancos(pasta) or ())


# Nome canônico de cada ferramenta, igual no rollout e no banco, para o top não dividir
# a mesma ferramenta em vários nomes (o nome muda com o modelo e a versão do Codex)
CANONICOS = dict(
    [(n, "shell") for n in NOMES_SHELL]
    + [(n, "web_search") for n in ("web.run", "web_search", "web.search", "web_search_call")]
    + [(n, "view_image") for n in ("view_image", "image_view")]
)


def _nome_ferramenta(nome):
    if not isinstance(nome, str) or not nome:
        return None
    if nome.startswith("mcp__"):
        return nome_ferramenta(nome)
    nome = nome.replace("__", ".")
    return CANONICOS.get(nome, nome)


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


def _limpar_texto(txt):
    """Texto digitado sem o contexto injetado; None se for só contexto ou marcador de imagem."""
    if not isinstance(txt, str):
        return None
    limpo = txt.strip()
    if not limpo or limpo.lower().startswith(MARCADORES_CONTEXTO):
        return None
    if re.match(r"^</?image\b[^>]*>$", limpo):
        return None
    # anexos chegam como "# Files mentioned by the user: ... ## My request: <texto>"
    if "## My request:" in limpo:
        limpo = limpo.split("## My request:", 1)[1].strip()
    return limpo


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
        limpo = _limpar_texto(item.get("text"))
        if limpo is None:
            continue
        algum_humano = True
        if limpo:
            pedacos.append(limpo)
    if not algum_humano:
        return None
    # só anexo ou imagem, sem pedido escrito, ainda é mensagem da pessoa
    return "\n".join(pedacos).strip()


def ler_arquivo(caminho, coleta, sessoes_vistas, subagentes):
    """Soma um rollout. Pula sessões repetidas e de subagente (o id entra em `subagentes`)."""
    meta = {}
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
            meta.update(p)
        elif tipo == "turn_context" and p.get("turn_id") and p.get("model"):
            modelo_turno[p["turn_id"]] = p["model"]
        elif tipo == "token_usage_record":
            usou_registro = True
    if sessao in subagentes or _subagente(dict(meta, id=sessao), ()):
        subagentes.add(sessao)
        return False  # subagente: nem mensagens, nem horas, nem tokens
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


# ---------------------------------------------------------------------------
# banco do app (state_N.sqlite + thread_history_N.sqlite)
# ---------------------------------------------------------------------------
COLUNAS_THREADS = {"id", "cwd"}
COLUNAS_ITENS = {"thread_id", "item_id", "item_json", "item_type", "created_at_ms"}
# campos (colunas de threads ou chaves do session_meta) que, preenchidos, indicam subagente
MARCAS_SUBAGENTE = ("agent_role", "agent_path", "agent_nickname", "attached_thread_parent_id",
                    "parent_thread_id")


def _aviso(msg):
    print("Aviso (Codex): %s" % msg, file=sys.stderr)


def _copiar(caminho, destino):
    """Copia o banco e seus -wal/-shm; devolve o caminho da cópia."""
    copia = os.path.join(destino, os.path.basename(caminho))
    for sufixo in ("", "-wal", "-shm"):
        if os.path.exists(caminho + sufixo):
            shutil.copyfile(caminho + sufixo, copia + sufixo)
    return copia


def _colunas(con, tabela):
    return {r[1] for r in con.execute("PRAGMA table_info(\"%s\")" % tabela)}


def _subagente(thread, filhos):
    """Mesmo critério para linha de threads (banco) e session_meta (rollout)."""
    if thread.get("id") in filhos or any(thread.get(c) for c in MARCAS_SUBAGENTE):
        return True
    # source vem como {"subagent": ...} (objeto no rollout, JSON em texto no banco)
    origem = json.dumps([thread.get("source"), thread.get("thread_source")])
    return "subagent" in origem.lower()


def _texto_usuario_banco(conteudo):
    """Texto digitado num item userMessage; None se for só contexto injetado."""
    pedacos, algum_humano = [], False
    for parte in conteudo if isinstance(conteudo, list) else []:
        if not isinstance(parte, dict):
            continue
        if parte.get("type") in ("image", "localImage"):
            algum_humano = True
            continue
        if parte.get("type") != "text":
            continue
        limpo = _limpar_texto(parte.get("text"))
        if limpo is None:
            continue
        algum_humano = True
        if limpo:
            pedacos.append(limpo)
    return "\n".join(pedacos).strip() if algum_humano else None


def _mudanca(coleta, mudanca):
    """Linhas acrescentadas e arquivo tocado num item fileChange."""
    if not isinstance(mudanca, dict):
        return
    tipo = mudanca.get("kind")
    tipo = tipo.get("type") if isinstance(tipo, dict) else tipo
    if tipo == "delete":
        return
    coleta.arquivo(mudanca.get("path"))
    diff = mudanca.get("diff")
    if tipo == "add":
        coleta.linhas += contar_linhas(diff)  # arquivo novo: diff é o conteúdo
    elif isinstance(diff, str):
        coleta.linhas += sum(1 for ln in diff.splitlines()
                             if ln.startswith("+") and not ln.startswith("+++"))


def _ferramenta_item(item, tipo):
    """Nome da ferramenta de um item do banco; None se o item não for ferramenta."""
    if tipo == "commandExecution":
        return "shell"
    if tipo == "fileChange":
        return "apply_patch"
    if tipo == "mcpToolCall":
        return nome_ferramenta("mcp__%s__%s" % (item.get("server") or "", item.get("tool") or ""))
    if tipo == "dynamicToolCall":
        return _nome_ferramenta(item.get("tool"))
    if tipo == "collabAgentToolCall":
        tool = item.get("tool")
        return re.sub(r"(?<!^)(?=[A-Z])", "_", tool).lower() if isinstance(tool, str) and tool else None
    if tipo == "webSearch":
        return "web_search"
    if tipo == "imageView":
        return "view_image"
    return None


def _ler_threads(estado, subagentes):
    """{id: thread} das conversas principais; None se o esquema for outro.
    Os ids de subagente vão para `subagentes` (também valem para os rollouts)."""
    cols = _colunas(estado, "threads")
    if not COLUNAS_THREADS <= cols:
        return None
    pedidas = ["id", "cwd"] + [c for c in ("model", "source", "thread_source") + MARCAS_SUBAGENTE
                               if c in cols]
    filhos = set()
    if "child_thread_id" in _colunas(estado, "thread_spawn_edges"):
        filhos = {r[0] for r in estado.execute("SELECT child_thread_id FROM thread_spawn_edges")}
    threads = {}
    for linha in estado.execute("SELECT %s FROM threads" % ", ".join(pedidas)):
        t = dict(zip(pedidas, linha))
        if not t["id"]:
            continue
        if _subagente(t, filhos):
            subagentes.add(t["id"])
        else:
            threads[t["id"]] = t
    return threads


def _ler_itens(historico, threads, coleta):
    """Soma os itens das conversas em `threads`; devolve os ids com atividade no ano."""
    ativas = set()
    vistos = set()
    consulta = ("SELECT thread_id, item_id, item_type, item_json, created_at_ms FROM thread_items "
                "ORDER BY thread_id, created_at_ms")
    for tid, iid, tipo, bruto, criado in historico.execute(consulta):
        thread = threads.get(tid)
        if thread is None or (tid, iid) in vistos:
            continue
        vistos.add((tid, iid))
        d = ler_data(criado)
        if not coleta.no_ano(d):
            continue
        try:
            item = json.loads(bruto)
        except (TypeError, ValueError):
            continue
        if not isinstance(item, dict):
            continue
        tipo = tipo or item.get("type")
        cwd = thread["cwd"]
        proj = AVULSAS if (cwd and RE_PASTA_CONVERSA.search(cwd)) else coleta.projeto(cwd)
        if tipo == "userMessage":
            txt = _texto_usuario_banco(item.get("content"))
            if txt is None:
                continue
            coleta.evento(tid, d, proj)
            coleta.humana(d, tid, proj, txt)
        elif tipo == "agentMessage":
            coleta.evento(tid, d, proj)
            nome_mod = modelo_legivel(thread.get("model"))
            if nome_mod:
                coleta.msgs_modelo[nome_mod] += 1
            if isinstance(item.get("text"), str):
                coleta.palavras_claude += len(item["text"].split())
        else:
            rot = _ferramenta_item(item, tipo)
            if not rot:
                continue
            coleta.evento(tid, d, proj)
            coleta.ferramentas[rot] += 1
            if tipo == "commandExecution":
                coleta.comandos += 1
            elif tipo == "fileChange":
                for mudanca in item.get("changes") or []:
                    _mudanca(coleta, mudanca)
        ativas.add(tid)
    return ativas


def _abrir_banco(par, tmp, conexoes, subagentes):
    """Abre cópias do banco em `tmp`; devolve {id: thread} das principais ou None se não der."""
    try:
        for caminho in par:
            conexoes.append(sqlite3.connect(_copiar(caminho, tmp)))
        threads = _ler_threads(conexoes[0], subagentes)
        if threads is not None and COLUNAS_ITENS <= _colunas(conexoes[1], "thread_items"):
            return threads
        _aviso("banco com formato desconhecido (%s, %s); só os rollouts foram lidos."
               % (os.path.basename(par[0]), os.path.basename(par[1])))
    except (OSError, sqlite3.Error) as erro:
        _aviso("não foi possível ler o banco (%s); só os rollouts foram lidos." % erro)
    subagentes.clear()  # banco ilegível: nada dele vale
    return None


def ler(pasta, coleta):
    """Rollouts primeiro; depois, do banco, as conversas principais sem rollout legível.

    O banco é lido de uma cópia temporária (o original nunca é aberto) e antes dos rollouts,
    para que os subagentes que ele marca também fiquem de fora dos rollouts."""
    vistas, subagentes, conexoes = set(), set(), []
    par = bancos(pasta)
    tmp = tempfile.mkdtemp(prefix="retro-codex-") if par else None
    try:
        threads = _abrir_banco(par, tmp, conexoes, subagentes) if par else None
        for caminho in rollouts(pasta):
            if ler_arquivo(caminho, coleta, vistas, subagentes):
                coleta.arquivos_lidos += 1
        coleta.origem_conversa = dict.fromkeys(vistas, "rollout")
        if threads is None:
            return coleta.arquivos_lidos
        novas = {k: v for k, v in threads.items() if k not in vistas and k not in subagentes}
        try:
            ativas = _ler_itens(conexoes[1], novas, coleta)
        except sqlite3.Error as erro:
            _aviso("não foi possível ler o banco (%s); só os rollouts foram lidos." % erro)
            return coleta.arquivos_lidos
        coleta.arquivos_lidos += len(par)
        coleta.origem_conversa.update(dict.fromkeys(novas, "banco"))
        if ativas:
            # o banco só tem o total de tokens por conversa: não dá para misturar
            coleta.tokens_parciais = True
        return coleta.arquivos_lidos
    finally:
        for con in conexoes:
            con.close()
        if tmp:
            shutil.rmtree(tmp, ignore_errors=True)


def origens(coleta):
    """Resumo de onde vieram as conversas com mensagem digitada (para o --listar)."""
    origem = getattr(coleta, "origem_conversa", {})
    conversas = {h[1] for h in coleta.humanas}
    n_rollout = sum(1 for s in conversas if origem.get(s) == "rollout")
    n_banco = sum(1 for s in conversas if origem.get(s) == "banco")
    return "rollout: %d, só no banco do app: %d" % (n_rollout, n_banco)
