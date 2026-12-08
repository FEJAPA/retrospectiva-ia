#!/usr/bin/env python3
"""Testes do contar.py com fixtures fictícias (só biblioteca padrão).

Uso: python tests/testar.py
"""

import datetime as dt
import hashlib
import io
import json
import os
import shutil
import sqlite3
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout

AQUI = os.path.dirname(os.path.abspath(__file__))
FIX = os.path.join(AQUI, "fixtures")
sys.path.insert(0, os.path.join(os.path.dirname(AQUI), "scripts"))

import contar  # noqa: E402
from nucleo import modelo_legivel  # noqa: E402

HOJE = dt.date(2026, 12, 31)
HOME = "C:\\Users\\teste"

CHAVES = {"ano", "nome", "ia", "capacidades", "periodo", "base", "top_projetos", "top_ferramentas",
          "top_skills", "top_agentes", "modelos", "dia_recorde", "por_hora", "por_dia_semana", "top_palavras"}
CHAVES_BASE_INT = ("ano", "mensagens", "conversas", "horas", "sequencia_dias", "dias_ativos",
                   "dias_periodo", "hora_pico", "madrugada", "palavras_voce", "palavras_claude",
                   "palavras_ia", "palavra1_n", "palavra2_n", "bordao_n", "bordao2_n")
CHAVES_BASE_STR = ("hoje", "sequencia_inicio", "sequencia_fim", "primeiro_dia",
                   "palavra1", "palavra2", "bordao", "bordao2")
CHAVES_NULAVEIS = ("tokens_total", "tokens_claude", "tokens_ia", "custo_usd", "linhas", "comandos", "arquivos")
BLOCOS = {"tokens", "custo", "horas", "projetos", "ferramentas", "skills", "agentes", "modelos", "codigo", "palavras"}
NOMES = {"claude-code": "Claude", "codex": "Codex"}

# ids das conversas fictícias do banco do Codex (a ...0002 também existe em rollout)
ID_DOS_DOIS = "22222222-bbbb-4ccc-8ddd-000000000002"
ID_SO_BANCO = "44444444-dddd-4eee-8fff-000000000004"
CWD = "C:\\Users\\teste\\projetos\\app-receitas"


def gerar(fonte, pasta=None, ano=2026):
    dados, _ = contar.gerar(fonte, ano, "Pessoa Teste", HOJE, pasta=pasta, home=HOME)
    # o JSON precisa sobreviver a ida e volta
    return json.loads(json.dumps(dados, ensure_ascii=False))


def ms(iso):
    return int(dt.datetime.fromisoformat(iso).replace(tzinfo=dt.timezone.utc).timestamp() * 1000)


def texto(t):
    return {"type": "text", "text": t, "text_elements": []}


def thread(tid, source="vscode", **extra):
    base = {"id": tid, "rollout_path": "C:\\nao\\existe\\rollout-%s.jsonl" % tid, "created_at": 0,
            "updated_at": 0, "source": source, "cwd": CWD, "title": "t", "tokens_used": 999,
            "model": "gpt-5.1-codex", "agent_nickname": None, "agent_role": None, "agent_path": None,
            "thread_source": None}
    base.update(extra)
    return base


# Banco fictício do app do Codex: (thread, itens [(item_id, iso, item)])
CONVERSAS_BANCO = [
    # já existe em rollout: o rollout vence e esta mensagem não pode entrar
    (thread(ID_DOS_DOIS), [("u9", "2026-04-02T10:30:00", {"type": "userMessage", "content": [texto("duplicada")]})]),
    # só no banco
    (thread(ID_SO_BANCO), [
        ("u0", "2026-06-10T14:00:00", {"type": "userMessage",
                                       "content": [texto("<environment_context>\n<cwd>x</cwd>")]}),
        ("u1", "2026-06-10T14:00:05", {"type": "userMessage", "content": [texto("Crie a tela de login")]}),
        ("a1", "2026-06-10T14:00:30", {"type": "agentMessage", "text": "Pronto, tela criada agora"}),
        ("c1", "2026-06-10T14:01:00", {"type": "commandExecution", "command": "ls",
                                       "source": "unifiedExecStartup", "status": "completed"}),
        ("f1", "2026-06-10T14:02:00", {"type": "fileChange", "status": "completed", "changes": [
            {"path": "src/login.py", "kind": {"type": "add"}, "diff": "def entrar():\n    pass\n"},
            {"path": "src/app.py", "kind": {"type": "update", "move_path": None},
             "diff": "@@ -1 +1,2 @@\n import os\n+import login\n"},
            {"path": "src/velho.py", "kind": {"type": "delete"}, "diff": "x\n"}]}),
        ("m1", "2026-06-10T14:03:00", {"type": "mcpToolCall", "server": "docs", "tool": "buscar"}),
        ("w1", "2026-06-10T14:04:00", {"type": "webSearch", "query": "q"}),
        ("u2", "2026-06-10T14:05:00", {"type": "userMessage",
                                       "content": [{"type": "localImage", "path": "C:\\x.png"}]}),
    ]),
    # subagentes: filho em thread_spawn_edges, agent_role preenchido, source de subagente
    (thread("55555555-0000-4000-8000-000000000005"),
     [("u1", "2026-06-11T10:00:00", {"type": "userMessage", "content": [texto("tarefa do filho")]})]),
    (thread("66666666-0000-4000-8000-000000000006", agent_role="worker"),
     [("u1", "2026-06-11T10:00:00", {"type": "userMessage", "content": [texto("tarefa do papel")]})]),
    (thread("77777777-0000-4000-8000-000000000007",
            source='{"subagent":{"thread_spawn":{"parent_thread_id":"x","depth":1}}}'),
     [("u1", "2026-06-11T10:00:00", {"type": "userMessage", "content": [texto("tarefa via source")]})]),
]
ARESTAS = [(ID_SO_BANCO, "55555555-0000-4000-8000-000000000005", "completed")]


def criar_bancos(pasta, conversas, arestas=(), num_estado=5, num_hist=1):
    """Cria state_N.sqlite e thread_history_N.sqlite fictícios (esquema reduzido do app)."""
    estado = sqlite3.connect(os.path.join(pasta, "state_%d.sqlite" % num_estado))
    colunas = list(conversas[0][0]) if conversas else list(thread("x"))
    estado.execute("CREATE TABLE threads (%s)" % ", ".join(colunas))
    estado.execute("CREATE TABLE thread_spawn_edges (parent_thread_id TEXT, child_thread_id TEXT PRIMARY KEY, "
                   "status TEXT)")
    hist = sqlite3.connect(os.path.join(pasta, "thread_history_%d.sqlite" % num_hist))
    hist.execute("CREATE TABLE thread_items (thread_id TEXT, turn_id TEXT, item_id TEXT, rollout_ordinal INTEGER, "
                 "created_at_ms INTEGER, item_json TEXT, item_type TEXT, started_at_ms INTEGER, "
                 "completed_at_ms INTEGER, PRIMARY KEY (thread_id, turn_id, item_id))")
    for t, itens in conversas:
        estado.execute("INSERT INTO threads VALUES (%s)" % ",".join("?" * len(colunas)), [t[c] for c in colunas])
        for ordem, (iid, iso, item) in enumerate(itens):
            item = dict(item, id=iid)
            hist.execute("INSERT INTO thread_items VALUES (?,?,?,?,?,?,?,?,?)",
                         (t["id"], "turno1", iid, ordem, ms(iso), json.dumps(item), item["type"], None, None))
    estado.executemany("INSERT INTO thread_spawn_edges VALUES (?,?,?)", list(arestas))
    for con in (estado, hist):
        con.commit()
        con.close()


def resumo_pasta(pasta):
    """{arquivo: sha256} dos arquivos soltos na pasta."""
    hashes = {}
    for nome in os.listdir(pasta):
        caminho = os.path.join(pasta, nome)
        if os.path.isfile(caminho):
            with open(caminho, "rb") as fh:
                hashes[nome] = hashlib.sha256(fh.read()).hexdigest()
    return hashes


class BancoCodex(object):
    """Pasta temporária com os rollouts da fixture e/ou o banco fictício."""

    def __init__(self, rollouts=True, conversas=CONVERSAS_BANCO, arestas=ARESTAS, extras=()):
        self.rollouts, self.conversas, self.arestas = rollouts, conversas, arestas
        self.extras = extras  # [(nome do rollout, [registros])] a mais em sessions/

    def __enter__(self):
        self.tmp = tempfile.mkdtemp(prefix="teste-codex-")
        self.pasta = os.path.join(self.tmp, "codex")
        if self.rollouts:
            shutil.copytree(os.path.join(FIX, "codex"), self.pasta)
        else:
            os.makedirs(self.pasta)
        if self.conversas is not None:
            criar_bancos(self.pasta, self.conversas, self.arestas)
        for nome, regs in self.extras:
            destino = os.path.join(self.pasta, "sessions", "2026", "07")
            os.makedirs(destino, exist_ok=True)
            with open(os.path.join(destino, nome), "w", encoding="utf-8") as fh:
                fh.write("".join(json.dumps(r) + "\n" for r in regs))
        return self.pasta

    def __exit__(self, *_):
        shutil.rmtree(self.tmp, ignore_errors=True)


def rollout(tid, iso, *payloads):
    """Rollout mínimo: session_meta + response_items, todos no mesmo instante."""
    regs = [{"timestamp": iso, "type": "session_meta", "payload": {"id": tid, "cwd": CWD}}]
    regs += [{"timestamp": iso, "type": "response_item", "payload": p} for p in payloads]
    return ("rollout-2026-07-01T10-00-00-%s.jsonl" % tid, regs)


def fala(txt):
    return {"type": "message", "role": "user", "content": [{"type": "input_text", "text": txt}]}


# ano misto: o mesmo tipo de ferramenta com nomes diferentes no rollout e no banco
ROLLOUT_NOMES = rollout("99999999-0000-4000-8000-000000000009", "2026-07-01T10:00:00Z",
                        fala("Pesquise e rode"),
                        {"type": "custom_tool_call", "name": "exec", "call_id": "x1",
                         "input": "await tools.web__run({}); await tools.exec_command({})"},
                        {"type": "web_search_call", "id": "x2"})
# rollout sem marca de subagente, mas que o banco marca como filho em thread_spawn_edges
ROLLOUT_FILHO = rollout("55555555-0000-4000-8000-000000000005", "2026-07-01T11:00:00Z",
                        fala("tarefa do filho no rollout"))


class Contrato(unittest.TestCase):
    def validar(self, d, fonte):
        self.assertEqual(set(d), CHAVES)
        self.assertEqual(d["ia"], {"id": fonte, "nome": NOMES[fonte]})
        self.assertIsInstance(d["capacidades"], list)
        self.assertTrue(set(d["capacidades"]) <= BLOCOS)
        b = d["base"]
        for k in CHAVES_BASE_INT:
            self.assertIsInstance(b[k], int, k)
        for k in CHAVES_BASE_STR:
            self.assertIsInstance(b[k], str, k)
        self.assertIsInstance(b["conversa_mais_longa_h"], (int, float))
        for k in CHAVES_NULAVEIS:
            self.assertIn(k, b)
            self.assertTrue(b[k] is None or isinstance(b[k], int), k)
        self.assertEqual(b["tokens_claude"], b["tokens_ia"])
        if b["tokens"] is not None:
            self.assertEqual(set(b["tokens"]), {"entrada", "saida", "cache_leitura", "cache_escrita"})
            self.assertEqual(sum(b["tokens"].values()), b["tokens_total"])
        caps = set(d["capacidades"])
        self.assertEqual("tokens" in caps, b["tokens_total"] is not None)
        self.assertEqual("custo" in caps, b["custo_usd"] is not None)
        if "codigo" not in caps:
            self.assertTrue(b["linhas"] in (None, 0))
        for lista in ("top_projetos", "top_ferramentas", "top_skills", "top_agentes", "modelos", "top_palavras"):
            self.assertIsInstance(d[lista], list)
            self.assertLessEqual(len(d[lista]) if lista != "modelos" else 0, 5)
        for item in d["top_ferramentas"] + d["top_skills"] + d["top_agentes"]:
            self.assertEqual(set(item), {"nome", "usos"})
        for p in d["top_projetos"]:
            self.assertEqual(set(p), {"nome", "mensagens", "horas"})
        for m in d["modelos"]:
            self.assertTrue({"nome", "tokens_saida", "pct"} <= set(m))
        self.assertEqual(len(d["por_hora"]), 24)
        self.assertEqual(len(d["por_dia_semana"]), 7)
        self.assertEqual(sum(d["por_hora"]), b["mensagens"])
        self.assertEqual(set(d["periodo"]), {"inicio", "fim"})
        self.assertEqual(set(d["dia_recorde"]), {"data", "mensagens", "horas"})

    def test_claude_code(self):
        d = gerar("claude-code", pasta=os.path.join(FIX, "claude", "projects"))
        self.validar(d, "claude-code")
        b = d["base"]
        self.assertEqual(b["mensagens"], 2)  # o system-reminder não conta
        self.assertEqual(b["tokens_total"], 1350)
        self.assertEqual(b["custo_usd"], 0)
        self.assertEqual((b["linhas"], b["comandos"], b["arquivos"]), (3, 1, 1))
        self.assertEqual(d["top_projetos"][0]["nome"], "loja-virtual")
        self.assertEqual(d["modelos"][0]["nome"], "Opus 5.5")
        self.assertIn("custo", d["capacidades"])

    def test_codex(self):
        d = gerar("codex", pasta=os.path.join(FIX, "codex"))
        self.validar(d, "codex")
        b = d["base"]
        # contexto injetado (environment_context, AGENTS.md) não é mensagem digitada;
        # o rollout de subagente (source {"subagent": ...}) não soma mensagens nem tokens
        self.assertEqual(b["mensagens"], 3)
        self.assertEqual(b["conversas"], 2)  # a cópia em archived_sessions não duplica
        # token_usage_record repetido e token_count do mesmo turno não somam em dobro
        self.assertEqual(b["tokens"], {"entrada": 1100, "saida": 130, "cache_leitura": 700, "cache_escrita": 0})
        self.assertEqual(b["tokens_total"], 1930)
        self.assertIsNone(b["custo_usd"])
        self.assertNotIn("custo", d["capacidades"])
        self.assertEqual((b["linhas"], b["comandos"], b["arquivos"]), (2, 1, 1))
        self.assertEqual({m["nome"]: m["tokens_saida"] for m in d["modelos"]},
                         {"GPT-5.1 Codex": 80, "GPT-5.1": 30, "GPT-5.1 Codex Mini": 20})
        self.assertEqual({f["nome"]: f["usos"] for f in d["top_ferramentas"]}, {"apply_patch": 1, "shell": 1})
        self.assertEqual(d["top_projetos"][0]["nome"], "app-receitas")
        self.assertEqual(d["periodo"]["inicio"][:7], "2026-04")
        self.assertEqual(d["top_skills"], [])

    def test_codex_com_banco(self):
        with BancoCodex() as pasta:
            d = gerar("codex", pasta=pasta)
        self.validar(d, "codex")
        b = d["base"]
        # 3 dos rollouts + 2 da conversa só do banco (texto e imagem); contexto injetado,
        # a cópia no banco da conversa que tem rollout e os subagentes ficam de fora
        self.assertEqual(b["mensagens"], 5)
        self.assertEqual(b["conversas"], 3)
        # conversa só do banco no período: sem detalhe de tokens, nada de total parcial
        for k in ("tokens_total", "tokens_ia", "tokens"):
            self.assertIsNone(b[k], k)
        self.assertNotIn("tokens", d["capacidades"])
        self.assertTrue(all(m["tokens_saida"] is None for m in d["modelos"]))
        self.assertIn("GPT-5.1 Codex", {m["nome"] for m in d["modelos"]})
        # linhas: 2 do rollout + 2 do arquivo novo + 1 do diff; o arquivo apagado não conta
        self.assertEqual((b["linhas"], b["comandos"], b["arquivos"]), (5, 2, 3))
        ferr = {f["nome"]: f["usos"] for f in d["top_ferramentas"]}
        self.assertEqual(ferr["apply_patch"], 2)
        self.assertEqual(ferr["shell"], 2)  # function_call "shell" do rollout + commandExecution
        self.assertEqual(ferr["buscar (docs)"], 1)
        self.assertEqual(b["palavras_ia"] - gerar("codex", pasta=os.path.join(FIX, "codex"))["base"]["palavras_ia"], 4)
        self.assertEqual(d["periodo"]["inicio"][:7], "2026-04")

    def test_codex_nomes_canonicos_ano_misto(self):
        with BancoCodex(extras=[ROLLOUT_NOMES]) as pasta:
            d = gerar("codex", pasta=pasta)
        ferr = {f["nome"]: f["usos"] for f in d["top_ferramentas"]}
        # web.run (modo código) + web_search_call (rollout) + webSearch (banco)
        self.assertEqual(ferr["web_search"], 3)
        # shell (rollout) + exec_command (modo código) + commandExecution (banco)
        self.assertEqual(ferr["shell"], 3)
        self.assertFalse({"web.run", "exec_command"} & set(ferr))
        self.assertEqual(d["base"]["comandos"], 3)  # os três são comandos de shell

    def test_codex_subagente_marcado_no_banco_sai_do_rollout(self):
        with BancoCodex(extras=[ROLLOUT_FILHO]) as pasta:
            d = gerar("codex", pasta=pasta)
        self.assertEqual((d["base"]["mensagens"], d["base"]["conversas"]), (5, 3))
        # sem o banco, nada indica que o rollout é de subagente: ele conta
        with BancoCodex(conversas=None, extras=[ROLLOUT_FILHO]) as pasta:
            d = gerar("codex", pasta=pasta)
        self.assertEqual((d["base"]["mensagens"], d["base"]["conversas"]), (4, 3))

    def test_codex_so_banco(self):
        with BancoCodex(rollouts=False) as pasta:
            d = gerar("codex", pasta=pasta)
        self.validar(d, "codex")
        b = d["base"]
        self.assertEqual((b["mensagens"], b["conversas"]), (3, 2))  # a ...0002 agora vem do banco
        self.assertIsNone(b["tokens_total"])
        self.assertEqual(d["top_projetos"][0]["nome"], "app-receitas")

    def test_codex_banco_sem_conversa_nova_mantem_tokens(self):
        # todas as conversas do banco já têm rollout: resultado igual ao só-rollout
        with BancoCodex(conversas=CONVERSAS_BANCO[:1], arestas=()) as pasta:
            d = gerar("codex", pasta=pasta)
        self.assertEqual(d, gerar("codex", pasta=os.path.join(FIX, "codex")))
        self.assertEqual(d["base"]["tokens_total"], 1930)

    def test_codex_banco_fora_do_ano_mantem_tokens(self):
        antiga = [(thread(ID_SO_BANCO), [("u1", "2025-03-01T10:00:00",
                                          {"type": "userMessage", "content": [texto("de 2025")]})])]
        with BancoCodex(conversas=antiga, arestas=()) as pasta:
            self.assertEqual(gerar("codex", pasta=pasta)["base"]["tokens_total"], 1930)
            self.assertEqual(gerar("codex", pasta=pasta, ano=2025)["base"]["mensagens"], 1)

    def test_codex_banco_mais_novo_e_original_intacto(self):
        with BancoCodex(rollouts=False) as pasta:
            # versão antiga do banco com outro esquema: deve ser ignorada pelo número menor
            antigo = sqlite3.connect(os.path.join(pasta, "state_4.sqlite"))
            antigo.execute("CREATE TABLE threads (outra TEXT)")
            antigo.commit()
            antigo.close()
            antes = resumo_pasta(pasta)
            d = gerar("codex", pasta=pasta)
            depois = resumo_pasta(pasta)
        self.assertEqual(d["base"]["mensagens"], 3)
        self.assertEqual(antes, depois)  # nada criado nem alterado na pasta original

    def test_codex_banco_esquema_desconhecido(self):
        with BancoCodex(conversas=None) as pasta:
            estranho = sqlite3.connect(os.path.join(pasta, "state_9.sqlite"))
            estranho.execute("CREATE TABLE threads (outra TEXT)")
            estranho.commit()
            estranho.close()
            sqlite3.connect(os.path.join(pasta, "thread_history_9.sqlite")).close()
            erro = io.StringIO()
            with redirect_stderr(erro):
                d = gerar("codex", pasta=pasta)
        self.assertIn("formato desconhecido", erro.getvalue())
        self.assertEqual(d, gerar("codex", pasta=os.path.join(FIX, "codex")))

    def test_ano_sem_dados(self):
        d = gerar("codex", pasta=os.path.join(FIX, "codex"), ano=2024)
        self.validar(d, "codex")
        self.assertEqual(d["base"]["mensagens"], 0)
        self.assertIsNone(d["base"]["tokens_total"])

    def test_nomes_de_modelo(self):
        casos = {"gpt-5.1-codex": "GPT-5.1 Codex", "gemini-2.5-pro": "Gemini 2.5 Pro",
                 "claude-opus-5-5": "Opus 5.5", "claude-sonnet-4.5": "Sonnet 4.5", "gpt-4o": "GPT-4o",
                 "gpt-4-5": "GPT-4.5", "o3-mini": "o3 Mini", "gemini-2.5-flash-preview-05-20": "Gemini 2.5 Flash Preview"}
        for bruto, esperado in casos.items():
            self.assertEqual(modelo_legivel(bruto), esperado, bruto)
        self.assertIsNone(modelo_legivel(""))


class LinhaDeComando(unittest.TestCase):
    def rodar(self, *args):
        buf = io.StringIO()
        with redirect_stdout(buf):
            codigo = contar.main(list(args))
        return codigo, buf.getvalue()

    def test_saida_em_arquivo(self):
        with tempfile.TemporaryDirectory() as tmp:
            saida = os.path.join(tmp, "dados.json")
            codigo, texto = self.rodar("--fonte", "codex", "--pasta", os.path.join(FIX, "codex"),
                                       "--ano", "2026", "--saida", saida)
            self.assertEqual(codigo, 0)
            self.assertIn("Retrospectiva Codex 2026", texto)
            with open(saida, encoding="utf-8") as fh:
                self.assertEqual(json.load(fh)["ia"]["id"], "codex")

    def listar(self, pasta_codex):
        # só fixtures: o teste não lê o histórico real do computador
        pastas = {"claude-code": os.path.join(FIX, "claude", "projects"), "codex": pasta_codex}
        buf = io.StringIO()
        with redirect_stdout(buf):
            codigo = contar.listar(pastas)
        self.assertEqual(codigo, 0)
        return {l.split()[0]: l for l in buf.getvalue().splitlines() if l.startswith("  ")}

    def test_listar(self):
        linhas = self.listar(os.path.join(FIX, "codex"))
        self.assertEqual(set(linhas), {"claude-code", "codex"})
        self.assertIn("1 sessões, 2 mensagens", linhas["claude-code"])
        self.assertIn("2 sessões, 3 mensagens, de 2026-04-02 a 2026-05-01 (rollout: 2, só no banco do app: 0)",
                      linhas["codex"])

    def test_listar_codex_com_banco(self):
        with BancoCodex() as pasta:
            linhas = self.listar(pasta)
        self.assertIn("3 sessões, 5 mensagens, de 2026-04-02 a 2026-06-10 (rollout: 2, só no banco do app: 1)",
                      linhas["codex"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
