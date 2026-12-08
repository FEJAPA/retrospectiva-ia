// Contrato de dados.json (ver ../../SKILL.md) e normalização tolerante a campos ausentes.

export type Base = {
  mensagens: number;
  conversas: number;
  tokens_total: number;
  tokens_claude: number;
  tokens: {entrada: number; saida: number; cache_leitura: number; cache_escrita: number};
  custo_usd: number;
  horas: number;
  conversa_mais_longa_h: number;
  sequencia_dias: number;
  sequencia_inicio: string;
  sequencia_fim: string;
  dias_ativos: number;
  dias_periodo: number;
  hora_pico: number;
  bordao: string;
  bordao_n: number;
  linhas: number;
  comandos: number;
  arquivos: number;
};

export type Projeto = {nome: string; mensagens: number; horas: number};
export type Uso = {nome: string; usos: number};
export type Modelo = {nome: string; tokens_saida: number; pct: number};
export type Palavra = {palavra: string; n: number};

export type Dados = {
  ano: number;
  nome: string;
  periodo: {inicio: string; fim: string};
  base: Base;
  top_projetos: Projeto[];
  top_ferramentas: Uso[];
  top_skills: Uso[];
  top_agentes: Uso[];
  modelos: Modelo[];
  dia_recorde: {data: string; mensagens: number; horas: number};
  por_hora: number[];
  por_dia_semana: number[];
  top_palavras: Palavra[];
};

const num = (v: unknown, d = 0): number =>
  typeof v === 'number' && Number.isFinite(v) ? v : d;
const str = (v: unknown, d = ''): string => (typeof v === 'string' ? v : d);
const arr = <T,>(v: unknown): T[] => (Array.isArray(v) ? (v as T[]) : []);

const top5 = <T,>(v: unknown, chave: (x: T) => number): T[] =>
  arr<T>(v)
    .slice()
    .sort((a, b) => chave(b) - chave(a))
    .slice(0, 5);

const fixo = (v: unknown, n: number): number[] => {
  const a = arr<unknown>(v).map((x) => num(x));
  return Array.from({length: n}, (_, i) => a[i] ?? 0);
};

// eslint-disable-next-line @typescript-eslint/no-explicit-any
export const normalizar = (bruto: any): Dados => {
  const b = bruto?.base ?? {};
  const t = b.tokens ?? {};
  const base: Base = {
    mensagens: num(b.mensagens),
    conversas: num(b.conversas),
    tokens_total: num(b.tokens_total),
    tokens_claude: num(b.tokens_claude),
    tokens: {
      entrada: num(t.entrada),
      saida: num(t.saida),
      cache_leitura: num(t.cache_leitura),
      cache_escrita: num(t.cache_escrita),
    },
    custo_usd: num(b.custo_usd),
    horas: num(b.horas),
    conversa_mais_longa_h: num(b.conversa_mais_longa_h),
    sequencia_dias: num(b.sequencia_dias),
    sequencia_inicio: str(b.sequencia_inicio),
    sequencia_fim: str(b.sequencia_fim),
    dias_ativos: num(b.dias_ativos),
    dias_periodo: num(b.dias_periodo),
    hora_pico: num(b.hora_pico),
    bordao: str(b.bordao),
    bordao_n: num(b.bordao_n),
    linhas: num(b.linhas),
    comandos: num(b.comandos),
    arquivos: num(b.arquivos),
  };
  const dr = bruto?.dia_recorde ?? {};
  return {
    ano: num(bruto?.ano, 2026),
    nome: str(bruto?.nome, 'você'),
    periodo: {
      inicio: str(bruto?.periodo?.inicio),
      fim: str(bruto?.periodo?.fim),
    },
    base,
    top_projetos: top5<Projeto>(bruto?.top_projetos, (x) => num(x.mensagens)),
    top_ferramentas: top5<Uso>(bruto?.top_ferramentas, (x) => num(x.usos)),
    top_skills: top5<Uso>(bruto?.top_skills, (x) => num(x.usos)),
    top_agentes: top5<Uso>(bruto?.top_agentes, (x) => num(x.usos)),
    modelos: arr<Modelo>(bruto?.modelos)
      .slice()
      .sort((a, b) => num(b.pct) - num(a.pct)),
    dia_recorde: {
      data: str(dr.data),
      mensagens: num(dr.mensagens),
      horas: num(dr.horas),
    },
    por_hora: fixo(bruto?.por_hora, 24),
    por_dia_semana: fixo(bruto?.por_dia_semana, 7),
    top_palavras: top5<Palavra>(bruto?.top_palavras, (x) => num(x.n)),
  };
};
