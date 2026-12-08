"""Fonte ChatGPT: exportação oficial ("Exportar dados").

Aceita o .zip, a pasta extraída ou um conversations.json. Exportações novas podem
dividir as conversas em conversations-000.json, conversations-001.json...
Conversa: {id, title, create_time, update_time, current_node, mapping{id: nó}}.
Nó: {message{id, author{role,name}, create_time, content{content_type, parts},
metadata{model_slug}}, parent, children}.

Ramos: só o ramo atual (current_node subindo até a raiz) é contado, porque é a
conversa que a pessoa vê; edições e regenerações abandonadas ficam de fora.
Sem current_node, todos os nós entram (cada id uma vez só).
Sem tokens, custo ou nomes de projeto na exportação.
"""

import glob
import json
import os
import re
import zipfile

from nucleo import AVULSAS, ler_data, modelo_legivel

ID = "chatgpt"
SUPORTADAS = ("horas", "ferramentas", "modelos", "palavras")

RE_CONVERSAS = re.compile(r"^conversations(-\d+)?\.json$", re.I)
TIPOS_TEXTO = ("text", "multimodal_text")


def _ordenar(nomes):
    return sorted(nomes, key=lambda n: os.path.basename(n).lower())


def carregar(caminho):
    """Lista de conversas a partir do zip, da pasta ou do arquivo JSON."""
    caminho = os.path.abspath(os.path.expanduser(caminho))
    conteudos = []
    if os.path.isdir(caminho):
        achados = [p for p in glob.glob(os.path.join(caminho, "**", "*.json"), recursive=True)
                   if RE_CONVERSAS.match(os.path.basename(p))]
        for p in _ordenar(achados):
            with open(p, "r", encoding="utf-8", errors="replace") as fh:
                conteudos.append(fh.read())
    elif zipfile.is_zipfile(caminho):
        # lê direto do zip, sem extrair nada no disco
        with zipfile.ZipFile(caminho) as zf:
            nomes = [n for n in zf.namelist() if RE_CONVERSAS.match(os.path.basename(n))]
            for n in _ordenar(nomes):
                conteudos.append(zf.read(n).decode("utf-8", errors="replace"))
    elif os.path.isfile(caminho):
        with open(caminho, "r", encoding="utf-8", errors="replace") as fh:
            conteudos.append(fh.read())
    else:
        raise FileNotFoundError(caminho)
    conversas = []
    for bruto in conteudos:
        try:
            dados = json.loads(bruto)
        except ValueError:
            continue
        if isinstance(dados, dict):
            dados = dados.get("conversations") or [dados]
        if isinstance(dados, list):
            conversas += [c for c in dados if isinstance(c, dict)]
    return conversas


def _ramo(conv):
    """Nós do ramo atual, da raiz para a folha; todos se não houver current_node."""
    mapa = conv.get("mapping") if isinstance(conv.get("mapping"), dict) else {}
    atual = conv.get("current_node")
    if atual in mapa:
        caminho, vistos = [], set()
        while atual in mapa and atual not in vistos:
            vistos.add(atual)
            caminho.append(mapa[atual])
            atual = mapa[atual].get("parent")
        return list(reversed(caminho))
    return list(mapa.values())


def _texto(msg):
    cont = msg.get("content") if isinstance(msg.get("content"), dict) else {}
    if cont.get("content_type") not in TIPOS_TEXTO:
        return None
    partes = [p for p in (cont.get("parts") or []) if isinstance(p, str)]
    tem_anexo = any(isinstance(p, dict) for p in (cont.get("parts") or []))
    txt = "\n".join(partes).strip()
    return txt if (txt or tem_anexo) else None


def ler_conversas(conversas, coleta):
    vistas_conv, vistas_msg = set(), set()
    lidas = 0
    for conv in conversas:
        cid = conv.get("id") or conv.get("conversation_id") or id(conv)
        if cid in vistas_conv:
            continue
        vistas_conv.add(cid)
        lidas += 1
        d_conv = ler_data(conv.get("create_time"))
        for no in _ramo(conv):
            msg = no.get("message") if isinstance(no, dict) else None
            if not isinstance(msg, dict):
                continue
            mid = msg.get("id") or no.get("id")
            if mid:
                if mid in vistas_msg:
                    continue
                vistas_msg.add(mid)
            meta = msg.get("metadata") if isinstance(msg.get("metadata"), dict) else {}
            if meta.get("is_visually_hidden_from_conversation"):
                continue
            d = ler_data(msg.get("create_time")) or d_conv
            if not coleta.no_ano(d):
                continue
            autor = msg.get("author") if isinstance(msg.get("author"), dict) else {}
            papel = autor.get("role")
            if papel == "user":
                txt = _texto(msg)
                if txt is None:
                    continue  # instruções personalizadas e afins
                coleta.evento(cid, d, AVULSAS)
                coleta.humana(d, cid, AVULSAS, txt)
            elif papel == "assistant":
                coleta.evento(cid, d, AVULSAS)
                if msg.get("recipient") not in (None, "all"):
                    continue  # chamada de ferramenta, não resposta para a pessoa
                txt = _texto(msg)
                if txt:
                    coleta.palavras_claude += len(txt.split())
                nome = modelo_legivel(meta.get("model_slug"))
                if nome and txt is not None:
                    coleta.msgs_modelo[nome] += 1
            elif papel == "tool":
                coleta.evento(cid, d, AVULSAS)
                nome = autor.get("name")
                if isinstance(nome, str) and nome.strip():
                    coleta.ferramentas[nome.strip()] += 1
    return lidas


def ler(caminho, coleta):
    coleta.arquivos_lidos = ler_conversas(carregar(caminho), coleta)
    return coleta.arquivos_lidos
