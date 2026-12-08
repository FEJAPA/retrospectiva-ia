// Contrato de dados.json (ver ../../SKILL.md) e normalização tolerante a campos ausentes.
// Campos sem dado chegam como null (não 0); `ia` e `capacidades` ausentes = Claude com tudo.

export type IdIa = 'claude-code' | 'codex' | 'copilot-cli' | 'gemini-cli' | 'chatgpt';

export const CAPACIDADES = [
  'tokens',
  'custo',
  'horas',
  'projetos',
  'ferramentas',
  'skills',
  'agentes',
  'modelos',
  'codigo',
  'palavras',
] as const;
export type Capacidade = (typeof CAPACIDADES)[number];

export type Ia = {id: string; nome: string};

export type Base = {
  mensagens: number;
  conversas: number;
  tokens_total: number | null;
  /** Tokens escritos pela IA (tokens_ia; tokens_claude nos dados antigos). */
  tokens_ia: number | null;
  tokens: {entrada: number | null; saida: number | null; cache_leitura: number | null; cache_escrita: number | null};
  custo_usd: number | null;
  horas: number | null;
  conversa_mais_longa_h: number | null;
  sequencia_dias: number;
  sequencia_inicio: string;
  sequencia_fim: string;
  dias_ativos: number;
  dias_periodo: number;
  hora_pico: number;
  bordao: string;
  bordao_n: number;
  linhas: number | null;
  comandos: number | null;
  arquivos: number | null;
};

export type Projeto = {nome: string; mensagens: number; horas: number | null};
export type Uso = {nome: string; usos: number};
export type Modelo = {nome: string; tokens_saida: number | null; pct: number};
export type Palavra = {palavra: string; n: number};

export type Dados = {
  ia: Ia;
  /** Lista (e não Set) porque as props precisam ser serializáveis em JSON. */
  capacidades: Capacidade[];
  ano: number;
  nome: string;
  periodo: {inicio: string; fim: string};
  base: Base;
  top_projetos: Projeto[];
  top_ferramentas: Uso[];
  top_skills: Uso[];
  top_agentes: Uso[];
  modelos: Modelo[];
  dia_recorde: {data: string; mensagens: number; horas: number | null};
  por_hora: number[];
  por_dia_semana: number[];
  top_palavras: Palavra[];
};

const NOMES_IA: Record<IdIa, string> = {
  'claude-code': 'Claude',
  codex: 'Codex',
  'copilot-cli': 'Copilot',
  'gemini-cli': 'Gemini',
  chatgpt: 'ChatGPT',
};

const num = (v: unknown, d = 0): number =>
  typeof v === 'number' && Number.isFinite(v) ? v : d;
/** Número ou null (null, ausente, texto ou NaN viram null). */
const numN = (v: unknown): number | null => (typeof v === 'number' && Number.isFinite(v) ? v : null);
const str = (v: unknown, d = ''): string => (typeof v === 'string' ? v : d);
const arr = <T,>(v: unknown): T[] => (Array.isArray(v) ? (v as T[]) : []);
const obj = (v: unknown): Record<string, unknown> =>
  v && typeof v === 'object' && !Array.isArray(v) ? (v as Record<string, unknown>) : {};

const top5 = <T,>(lista: T[], chave: (x: T) => number): T[] =>
  lista
    .slice()
    .sort((a, b) => chave(b) - chave(a))
    .slice(0, 5);

const fixo = (v: unknown, n: number): number[] => {
  const a = arr<unknown>(v).map((x) => num(x));
  return Array.from({length: n}, (_, i) => a[i] ?? 0);
};

const usos = (v: unknown): Uso[] =>
  top5(
    arr<unknown>(v)
      .map((x) => obj(x))
      .map((x) => ({nome: str(x.nome).trim(), usos: num(x.usos)}))
      .filter((x) => x.nome),
    (x) => x.usos,
  );

const normalizarIa = (v: unknown): Ia => {
  const o = obj(v);
  const id = str(o.id).trim() || 'claude-code';
  const nome = str(o.nome).trim() || NOMES_IA[id as IdIa] || 'Claude';
  return {id, nome};
};

const normalizarCapacidades = (v: unknown): Capacidade[] => {
  if (!Array.isArray(v)) return [...CAPACIDADES];
  return CAPACIDADES.filter((c) => v.includes(c));
};

export const normalizar = (bruto: unknown): Dados => {
  const r = obj(bruto);
  const b = obj(r.base);
  const t = obj(b.tokens);
  const base: Base = {
    mensagens: num(b.mensagens),
    conversas: num(b.conversas),
    tokens_total: numN(b.tokens_total),
    tokens_ia: numN(b.tokens_ia) ?? numN(b.tokens_claude),
    tokens: {
      entrada: numN(t.entrada),
      saida: numN(t.saida),
      cache_leitura: numN(t.cache_leitura),
      cache_escrita: numN(t.cache_escrita),
    },
    custo_usd: numN(b.custo_usd),
    horas: numN(b.horas),
    conversa_mais_longa_h: numN(b.conversa_mais_longa_h),
    sequencia_dias: num(b.sequencia_dias),
    sequencia_inicio: str(b.sequencia_inicio),
    sequencia_fim: str(b.sequencia_fim),
    dias_ativos: num(b.dias_ativos),
    dias_periodo: num(b.dias_periodo),
    hora_pico: num(b.hora_pico),
    bordao: str(b.bordao).trim(),
    bordao_n: num(b.bordao_n),
    linhas: numN(b.linhas),
    comandos: numN(b.comandos),
    arquivos: numN(b.arquivos),
  };
  const dr = obj(r.dia_recorde);
  const periodo = obj(r.periodo);
  return {
    ia: normalizarIa(r.ia),
    capacidades: normalizarCapacidades(r.capacidades),
    ano: num(r.ano, 2026),
    nome: str(r.nome).trim() || 'você',
    periodo: {inicio: str(periodo.inicio), fim: str(periodo.fim)},
    base,
    top_projetos: top5(
      arr<unknown>(r.top_projetos)
        .map((x) => obj(x))
        .map((x) => ({nome: str(x.nome).trim(), mensagens: num(x.mensagens), horas: numN(x.horas)}))
        .filter((x) => x.nome),
      (x) => x.mensagens,
    ),
    top_ferramentas: usos(r.top_ferramentas),
    top_skills: usos(r.top_skills),
    top_agentes: usos(r.top_agentes),
    modelos: arr<unknown>(r.modelos)
      .map((x) => obj(x))
      .map((x) => ({nome: str(x.nome).trim(), tokens_saida: numN(x.tokens_saida), pct: num(x.pct)}))
      .filter((x) => x.nome)
      .sort((a, b) => b.pct - a.pct),
    dia_recorde: {data: str(dr.data), mensagens: num(dr.mensagens), horas: numN(dr.horas)},
    por_hora: fixo(r.por_hora, 24),
    por_dia_semana: fixo(r.por_dia_semana, 7),
    top_palavras: top5(
      arr<unknown>(r.top_palavras)
        .map((x) => obj(x))
        .map((x) => ({palavra: str(x.palavra).trim(), n: num(x.n)}))
        .filter((x) => x.palavra),
      (x) => x.n,
    ),
  };
};

/* ------------------------------------------------- O que existe nos dados -- */

const tem = (d: Dados, c: Capacidade) => d.capacidades.includes(c);
const positivo = (v: number | null): v is number => v !== null && v > 0;

/** Decide o que cada cena (ou bloco de cena) pode mostrar. Funções que devolvem número devolvem null quando não há dado. */
export const disponivel = {
  tokens: (d: Dados) => tem(d, 'tokens') && positivo(d.base.tokens_total),
  /** Tokens escritos pela IA (saída). */
  tokensIa: (d: Dados): number | null => {
    if (!tem(d, 'tokens')) return null;
    const v = d.base.tokens.saida ?? d.base.tokens_ia;
    return positivo(v) ? v : null;
  },
  cache: (d: Dados): number | null => {
    const v = d.base.tokens.cache_leitura;
    return tem(d, 'tokens') && positivo(v) ? v : null;
  },
  custo: (d: Dados) => tem(d, 'custo') && positivo(d.base.custo_usd),
  horas: (d: Dados) => tem(d, 'horas') && positivo(d.base.horas),
  conversaMaisLonga: (d: Dados) => tem(d, 'horas') && positivo(d.base.conversa_mais_longa_h),
  projetos: (d: Dados) => tem(d, 'projetos') && d.top_projetos.length > 0,
  ferramentas: (d: Dados) => tem(d, 'ferramentas') && d.top_ferramentas.length > 0,
  skills: (d: Dados) => tem(d, 'skills') && d.top_skills.length > 0,
  agentes: (d: Dados) => tem(d, 'agentes') && d.top_agentes.length > 0,
  modelos: (d: Dados) => tem(d, 'modelos') && d.modelos.length > 0,
  /** Tokens por modelo só se a IA tem tokens e algum modelo traz o número. */
  tokensModelo: (d: Dados) => tem(d, 'tokens') && d.modelos.some((m) => positivo(m.tokens_saida)),
  codigo: (d: Dados) =>
    tem(d, 'codigo') && [d.base.linhas, d.base.comandos, d.base.arquivos].some((v) => v !== null && v > 0),
  palavras: (d: Dados) => tem(d, 'palavras') && d.top_palavras.length > 0,
  ritmo: (d: Dados) => d.por_hora.some((x) => x > 0) || d.por_dia_semana.some((x) => x > 0),
  recorde: (d: Dados) => d.dia_recorde.data !== '' && d.dia_recorde.mensagens > 0,
  horasRecorde: (d: Dados) => tem(d, 'horas') && positivo(d.dia_recorde.horas),
};
