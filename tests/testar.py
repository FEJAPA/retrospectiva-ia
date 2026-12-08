#!/usr/bin/env python3
"""Testes do contar.py com fixtures fictícias (só biblioteca padrão).

Uso: python tests/testar.py
"""

import datetime as dt
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout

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
NOMES = {"claude-code": "Claude", "codex": "Codex", "copilot-cli": "Copilot", "gemini-cli": "Gemini", "chatgpt": "ChatGPT"}


def gerar(fonte, pasta=None, arquivo=None, ano=2026):
    dados, _ = contar.gerar(fonte, ano, "Pessoa Teste", HOJE, pasta=pasta, arquivo=arquivo, home=HOME)
    # o JSON precisa sobreviver a ida e volta
    return json.loads(json.dumps(dados, ensure_ascii=False))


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
        # contexto injetado (environment_context, AGENTS.md) não é mensagem digitada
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

    def test_copilot(self):
        d = gerar("copilot-cli", pasta=os.path.join(FIX, "copilot"))
        self.validar(d, "copilot-cli")
        b = d["base"]
        self.assertEqual(b["mensagens"], 2)  # /model não conta
        self.assertEqual(b["tokens"], {"entrada": 1200, "saida": 100, "cache_leitura": 400, "cache_escrita": 0})
        self.assertIsNone(b["custo_usd"])  # assinatura: sem custo mesmo com tokens
        self.assertEqual((b["linhas"], b["comandos"], b["arquivos"]), (2, 1, 1))
        self.assertEqual([m["nome"] for m in d["modelos"]], ["Sonnet 4.5", "GPT-5"])
        self.assertEqual(d["top_projetos"][0]["nome"], "jogo-da-velha")

    def test_gemini_json_e_jsonl(self):
        d = gerar("gemini-cli", pasta=os.path.join(FIX, "gemini"))
        self.validar(d, "gemini-cli")
        b = d["base"]
        self.assertEqual(b["mensagens"], 2)  # /stats e mensagens info não contam
        self.assertEqual(b["conversas"], 2)
        # cached já está dentro de input; mensagem repetida no JSONL conta uma vez
        self.assertEqual(b["tokens"], {"entrada": 2510, "saida": 190, "cache_leitura": 500, "cache_escrita": 0})
        self.assertIsNone(b["custo_usd"])
        self.assertEqual(d["top_projetos"], [])  # só hash, sem nome de projeto
        self.assertNotIn("projetos", d["capacidades"])
        self.assertEqual([m["nome"] for m in d["modelos"]], ["Gemini 2.5 Pro", "Gemini 2.5 Flash"])
        self.assertEqual((b["linhas"], b["comandos"], b["arquivos"]), (2, 1, 1))

    def verificar_chatgpt(self, d):
        self.validar(d, "chatgpt")
        b = d["base"]
        self.assertEqual(b["mensagens"], 3)  # instruções personalizadas e outro ano ficam de fora
        self.assertEqual(b["conversas"], 2)
        for k in CHAVES_NULAVEIS:
            self.assertIsNone(b[k], k)
        self.assertIsNone(b["tokens"])
        self.assertEqual(d["top_projetos"], [])
        self.assertEqual(d["top_skills"], [])
        self.assertEqual(d["top_agentes"], [])
        self.assertEqual(sorted(d["capacidades"]), sorted(["horas", "ferramentas", "modelos", "palavras"]))
        self.assertEqual({f["nome"]: f["usos"] for f in d["top_ferramentas"]}, {"web.run": 1, "python": 1})
        # só o ramo atual: a regeneração abandonada não entra
        self.assertEqual(b["palavras_ia"], 10)
        mods = {m["nome"]: m for m in d["modelos"]}
        self.assertEqual(set(mods), {"GPT-4o", "GPT-4.5"})
        self.assertIsNone(mods["GPT-4o"]["tokens_saida"])
        self.assertEqual(mods["GPT-4o"]["pct"], 66.7)

    def test_chatgpt_json(self):
        self.verificar_chatgpt(gerar("chatgpt", arquivo=os.path.join(FIX, "chatgpt", "conversations.json")))

    def test_chatgpt_zip_dividido(self):
        self.verificar_chatgpt(gerar("chatgpt", arquivo=os.path.join(FIX, "chatgpt", "exportacao.zip")))

    def test_chatgpt_pasta(self):
        self.verificar_chatgpt(gerar("chatgpt", arquivo=os.path.join(FIX, "chatgpt_dividido")))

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
            codigo, texto = self.rodar("--fonte", "chatgpt", "--arquivo", os.path.join(FIX, "chatgpt", "exportacao.zip"),
                                       "--ano", "2026", "--saida", saida)
            self.assertEqual(codigo, 0)
            self.assertIn("Retrospectiva ChatGPT 2026", texto)
            with open(saida, encoding="utf-8") as fh:
                self.assertEqual(json.load(fh)["ia"]["id"], "chatgpt")

    def test_listar(self):
        # só fixtures: o teste não lê o histórico real do computador
        pastas = {"claude-code": os.path.join(FIX, "claude", "projects"), "codex": os.path.join(FIX, "codex"),
                  "copilot-cli": os.path.join(FIX, "copilot"), "gemini-cli": os.path.join(FIX, "gemini")}
        buf = io.StringIO()
        with redirect_stdout(buf):
            codigo = contar.listar(os.path.join(FIX, "chatgpt", "conversations.json"), pastas)
        texto = buf.getvalue()
        self.assertEqual(codigo, 0)
        linhas = {l.split()[0]: l for l in texto.splitlines() if l.startswith("  ")}
        self.assertIn("1 sessões, 2 mensagens", linhas["claude-code"])
        self.assertIn("2 sessões, 3 mensagens, de 2026-04-02 a 2026-05-01", linhas["codex"])
        self.assertIn("1 sessões", linhas["copilot-cli"])
        self.assertIn("2 sessões", linhas["gemini-cli"])
        self.assertIn("3 sessões", linhas["chatgpt"])  # todas as datas, inclusive 2025


if __name__ == "__main__":
    unittest.main(verbosity=2)
