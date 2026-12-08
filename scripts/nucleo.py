"""Partes comuns a todas as fontes: utilidades, acumulador e montagem do dados.json.

Só biblioteca padrão (Python 3.8+). Nada aqui lê arquivos de histórico diretamente.
"""

import datetime as dt
import re
import unicodedata
from collections import Counter, defaultdict

PAUSA_MAX_S = 15 * 60  # intervalos maiores que isso não contam como tempo ativo

# Identificação de cada fonte (id do contrato -> nome exibido no vídeo)
IAS = {
    "claude-code": "Claude",
    "codex": "Codex",
}

# Ordem oficial dos blocos em `capacidades`
BLOCOS = ("tokens", "custo", "horas", "projetos", "ferramentas", "skills",
          "agentes", "modelos", "codigo", "palavras")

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
RE_MODELO_PONTO = re.compile(r"claude-([a-z]+)-(\d+)\.(\d+)")
RE_TIMESTAMP_ORCA = re.compile(r"-?\d{8}T\d{4,6}.*$")
RE_UUIDISH = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-", re.I)


# ---------------------------------------------------------------------------
# utilidades
# ---------------------------------------------------------------------------
def ler_data(ts):
    """ISO UTC (ou época em segundos/ms) -> datetime no fuso local. None se inválido."""
    if isinstance(ts, bool):
        return None
    if isinstance(ts, (int, float)):
        try:
            seg = ts / 1000.0 if ts > 1e11 else float(ts)
            return dt.datetime.fromtimestamp(seg, dt.timezone.utc).astimezone()
        except (OverflowError, OSError, ValueError):
            return None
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


_PALAVRAS_MODELO = {"gpt": "GPT", "oss": "OSS", "llama": "Llama", "gemini": "Gemini",
                    "gemma": "Gemma", "claude": "Claude"}


def modelo_legivel(mid):
    """Nome legível de um id de modelo; None se vazio.

    'gpt-5.1-codex' -> 'GPT-5.1 Codex', 'gemini-2.5-pro' -> 'Gemini 2.5 Pro',
    'claude-opus-5-5' -> 'Opus 5.5', 'gpt-4-5' -> 'GPT-4.5'.
    """
    if not isinstance(mid, str) or not mid.strip():
        return None
    bruto = mid.strip().split("/")[-1]
    m = RE_MODELO_PONTO.search(bruto)
    if m:
        return "%s %s.%s" % (m.group(1).capitalize(), m.group(2), m.group(3))
    info = nome_modelo(bruto)
    if info:
        return info[0]
    partes = [p for p in re.split(r"[-_\s]+", bruto.lower()) if p]
    if not partes:
        return None
    familia = partes[0]
    resto = partes[1:]
    versao = ""
    if resto and re.match(r"^\d+(\.\d+)?[a-z]?$", resto[0]):
        versao = resto.pop(0)
        # 'gpt-4-5' -> 4.5 (só um dígito logo após a versão)
        if resto and re.match(r"^\d$", resto[0]) and "." not in versao and versao.isdigit():
            versao += "." + resto.pop(0)
    # datas e carimbos numéricos no fim não ajudam a leitura
    resto = [p for p in resto if not re.match(r"^\d{2,}$", p)]
    palavras = [_PALAVRAS_MODELO.get(p, p if re.match(r"^\d", p) else p.capitalize()) for p in resto]
    if re.match(r"^o\d+$", familia):
        cabeca = familia  # o3, o4 etc.
    else:
        cabeca = _PALAVRAS_MODELO.get(familia, familia.capitalize())
    if versao:
        cabeca += ("-" if familia == "gpt" else " ") + versao
    return " ".join([cabeca] + palavras)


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


def normalizar_arquivo(fp):
    """Caminho normalizado para contar arquivos distintos; None se vazio."""
    if not isinstance(fp, str) or not fp.strip():
        return None
    n = fp.strip().replace("\\", "/")
    if re.match(r"^[A-Za-z]:/", n):
        n = n.lower()
    return n


# ---------------------------------------------------------------------------
# agrupamento de projetos
# ---------------------------------------------------------------------------
AVULSAS = "Sessões avulsas"
PESSOAL = "Pasta pessoal"
CONTEINERES = {"inteli", "downloads", "documentos", "documents", "desktop", "onedrive",
               "área de trabalho", "area de trabalho", "projetos", "projects", "repos",
               "src", "code", "dev", "git", "github", "workspace", "workspaces"}


def partes_caminho(caminho):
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
    partes = partes_caminho(cwd)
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
# acumulador comum
# ---------------------------------------------------------------------------
class Coleta:
    """Acumula o que cada fonte encontra. `ano=None` aceita qualquer ano (usado no --listar)."""

    def __init__(self, ano, home_partes):
        self.ano = ano
        self.home_partes = home_partes
        self.eventos = defaultdict(list)       # sessão -> [(datetime, projeto)]
        self.humanas = []                      # (datetime, sessão, projeto, texto)
        self.tokens = Counter()
        self.custo = 0.0
        self.saida_modelo = Counter()          # modelo legível -> tokens de saída
        self.msgs_modelo = Counter()           # modelo legível -> respostas (sem tokens)
        self.ferramentas = Counter()
        self.skills = Counter()
        self.agentes = Counter()
        self.linhas = 0
        self.comandos = 0
        self.arquivos = set()
        self.palavras_claude = 0               # palavras escritas pela IA
        self.arquivos_lidos = 0
        self.tokens_parciais = False           # alguma conversa sem detalhe de tokens

    def no_ano(self, d):
        return d is not None and (self.ano is None or d.year == self.ano)

    def projeto(self, cwd):
        return projeto_de(cwd, self.home_partes)

    def evento(self, sessao, d, proj):
        self.eventos[sessao].append((d, proj))

    def humana(self, d, sessao, proj, txt):
        self.humanas.append((d, sessao, proj, txt))

    def arquivo(self, fp):
        n = normalizar_arquivo(fp)
        if n:
            self.arquivos.add(n)

    def somar_tokens(self, entrada=0, saida=0, cache_leitura=0, cache_escrita=0, modelo=None):
        self.tokens["entrada"] += max(0, int(entrada or 0))
        self.tokens["saida"] += max(0, int(saida or 0))
        self.tokens["cache_leitura"] += max(0, int(cache_leitura or 0))
        self.tokens["cache_escrita"] += max(0, int(cache_escrita or 0))
        nome = modelo_legivel(modelo)
        if nome:
            self.saida_modelo[nome] += max(0, int(saida or 0))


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


def montar(coleta, nome, hoje, ia_id, suportadas, custo_confiavel=False):
    """Monta o dados.json. `suportadas` são os blocos que a fonte sabe ler;
    campos de blocos sem suporte viram null e listas viram []."""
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
    chaves_tok = ("entrada", "saida", "cache_leitura", "cache_escrita")
    total_tokens = sum(tok[k] for k in chaves_tok)
    palavras = palavras_do_ano(textos)
    frases = bordoes(textos)

    # total parcial engana: se faltou o detalhe de alguma conversa, tokens ficam null
    tem_tokens = "tokens" in suportadas and total_tokens > 0 and not coleta.tokens_parciais
    tem_codigo = "codigo" in suportadas

    def pos(lista, i):
        return lista[i] if len(lista) > i else ("", 0)

    base = {
        "ano": ano,
        "hoje": hoje.isoformat(),
        "mensagens": len(humanas),
        "conversas": len(conversas),
        "tokens_total": total_tokens if tem_tokens else None,
        "tokens_claude": tok["saida"] if tem_tokens else None,
        "tokens_ia": tok["saida"] if tem_tokens else None,
        "tokens": {k: tok[k] for k in chaves_tok} if tem_tokens else None,
        "custo_usd": int(round(coleta.custo)) if (custo_confiavel and tem_tokens) else None,
        "horas": int(round(sum(por_sessao.values()) / 3600.0)),
        "conversa_mais_longa_h": horas(max([por_sessao.get(s, 0) for s in conversas] or [0])),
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
        "palavras_ia": coleta.palavras_claude,
        "palavra1": pos(palavras, 0)[0],
        "palavra1_n": pos(palavras, 0)[1],
        "palavra2": pos(palavras, 1)[0],
        "palavra2_n": pos(palavras, 1)[1],
        "bordao": pos(frases, 0)[0],
        "bordao_n": pos(frases, 0)[1],
        "bordao2": pos(frases, 1)[0],
        "bordao2_n": pos(frases, 1)[1],
        "linhas": coleta.linhas if tem_codigo else None,
        "comandos": coleta.comandos if tem_codigo else None,
        "arquivos": len(coleta.arquivos) if tem_codigo else None,
    }

    projetos = []
    if "projetos" in suportadas:
        projetos = [
            {"nome": p, "mensagens": n, "horas": horas(seg_projeto.get(p, 0))}
            for p, n in msgs_proj.most_common() if p != AVULSAS
        ][:5]

    def top(bloco, cont):
        if bloco not in suportadas:
            return []
        return [{"nome": k, "usos": v} for k, v in cont.most_common(5)]

    modelos = []
    if "modelos" in suportadas:
        total_saida = sum(coleta.saida_modelo.values())
        if tem_tokens and total_saida:
            modelos = [
                {"nome": k, "tokens_saida": v, "pct": round(100.0 * v / total_saida, 1)}
                for k, v in coleta.saida_modelo.most_common() if v > 0
            ]
        else:
            # sem tokens: participação pelo número de respostas de cada modelo
            total_msgs = sum(coleta.msgs_modelo.values())
            modelos = [
                {"nome": k, "tokens_saida": None, "respostas": v,
                 "pct": round(100.0 * v / total_msgs, 1) if total_msgs else 0.0}
                for k, v in coleta.msgs_modelo.most_common() if v > 0
            ]

    recorde = {"data": "", "mensagens": 0, "horas": 0.0}
    if msgs_dia:
        dia, n = max(msgs_dia.items(), key=lambda kv: (kv[1], seg_dia.get(kv[0], 0)))
        recorde = {"data": dia.isoformat(), "mensagens": n, "horas": horas(seg_dia.get(dia, 0))}

    dados = {
        "ano": ano,
        "nome": nome,
        "ia": {"id": ia_id, "nome": IAS[ia_id]},
        "capacidades": [],
        "periodo": {"inicio": base["primeiro_dia"], "fim": fim.isoformat() if primeiro else ""},
        "base": base,
        "top_projetos": projetos,
        "top_ferramentas": top("ferramentas", coleta.ferramentas),
        "top_skills": top("skills", coleta.skills),
        "top_agentes": top("agentes", coleta.agentes),
        "modelos": modelos,
        "dia_recorde": recorde,
        "por_hora": por_hora,
        "por_dia_semana": por_semana,
        "top_palavras": [{"palavra": p, "n": n} for p, n in palavras[:5]],
    }

    # só entram os blocos suportados que têm dado de fato
    tem = {
        "tokens": tem_tokens,
        "custo": base["custo_usd"] is not None,
        "horas": bool(humanas),
        "projetos": bool(projetos),
        "ferramentas": bool(dados["top_ferramentas"]),
        "skills": bool(dados["top_skills"]),
        "agentes": bool(dados["top_agentes"]),
        "modelos": bool(modelos),
        "codigo": tem_codigo and bool(coleta.linhas or coleta.comandos or coleta.arquivos),
        "palavras": bool(textos),
    }
    dados["capacidades"] = [b for b in BLOCOS if b in suportadas and tem[b]]
    return dados


def periodo_listagem(coleta):
    """(sessões, mensagens, primeiro dia, último dia) para o --listar."""
    if not coleta.humanas:
        return 0, 0, None, None
    datas = [h[0].date() for h in coleta.humanas]
    return len({h[1] for h in coleta.humanas}), len(coleta.humanas), min(datas), max(datas)
