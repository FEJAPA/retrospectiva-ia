import {loadFont} from '@remotion/google-fonts/DMSans';

export const {fontFamily} = loadFont('normal', {
  weights: ['400', '700', '900'],
  subsets: ['latin', 'latin-ext'],
});

// Superfícies escuras (elevação por luminosidade) e texto.
export const COR = {
  fundo: '#121212',
  fundoProfundo: '#0A0A0A',
  card: '#181818',
  elevado: '#282828',
  texto: '#FFFFFF',
  textoSub: '#B3B3B3', // 8.9:1 sobre #121212
  trilhoBarra: 'rgba(255,255,255,0.12)',
};

// Acentos saturados, todos acima de 7:1 sobre #121212 (texto em acento é seguro;
// texto SOBRE acento usa preto).
export const ACENTO = {
  rosa: '#FF5C9A',
  amarelo: '#FFD23F',
  ceu: '#5AAEFF',
  lima: '#B8F23D',
  laranja: '#FF8A4C',
  lavanda: '#C39BFF',
  turquesa: '#2DE2C5',
  rosaClaro: '#F78FB8',
  pervinca: '#9AA8FF',
  coral: '#FF6F6B',
  ciano: '#4FE0FF',
  ultramar: '#2D46B9', // só como fundo de cartão, com texto branco (7.9:1)
};

export const MARGEM_X = 80;
export const MARGEM_TOPO = 150;

const nf = (min: number, max: number) =>
  new Intl.NumberFormat('pt-BR', {minimumFractionDigits: min, maximumFractionDigits: max});

export const inteiro = (n: number) => nf(0, 0).format(Math.round(n));
export const decimal = (n: number, casas = 1) => nf(casas, casas).format(n);

// "2,53 bilhões", "14,2 milhões", "6,8 mil"
export const compacto = (n: number): {valor: number; casas: number; unidade: string} => {
  const a = Math.abs(n);
  if (a >= 1e9) return {valor: n / 1e9, casas: 2, unidade: n / 1e9 >= 2 ? 'bilhões' : 'bilhão'};
  if (a >= 1e6) return {valor: n / 1e6, casas: 1, unidade: n / 1e6 >= 2 ? 'milhões' : 'milhão'};
  if (a >= 1e4) return {valor: n / 1e3, casas: 1, unidade: 'mil'};
  return {valor: n, casas: 0, unidade: ''};
};

export const compactoTexto = (n: number) => {
  const c = compacto(n);
  return `${decimal(c.valor, c.casas)}${c.unidade ? ' ' + c.unidade : ''}`;
};

const MESES = [
  'janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho',
  'julho', 'agosto', 'setembro', 'outubro', 'novembro', 'dezembro',
];
const MESES_CURTOS = ['jan', 'fev', 'mar', 'abr', 'mai', 'jun', 'jul', 'ago', 'set', 'out', 'nov', 'dez'];

const partes = (iso: string) => {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso);
  if (!m) return null;
  return {ano: +m[1], mes: +m[2], dia: +m[3]};
};

export const dataLonga = (iso: string) => {
  const p = partes(iso);
  return p ? `${p.dia} de ${MESES[p.mes - 1]}` : '';
};

export const dataCurta = (iso: string) => {
  const p = partes(iso);
  return p ? `${p.dia} ${MESES_CURTOS[p.mes - 1]}` : '';
};

export const diaDaSemana = (iso: string) => {
  const p = partes(iso);
  if (!p) return '';
  const d = new Date(Date.UTC(p.ano, p.mes - 1, p.dia)).getUTCDay();
  return DIAS_LONGOS[d];
};

export const DIAS_LONGOS = [
  'domingo', 'segunda-feira', 'terça-feira', 'quarta-feira', 'quinta-feira', 'sexta-feira', 'sábado',
];
export const DIAS_CURTOS = ['dom', 'seg', 'ter', 'qua', 'qui', 'sex', 'sáb'];

export const plural = (n: number, um: string, varios: string) => (Math.round(n) === 1 ? um : varios);

// Acento próprio de cada IA (só cor; nada de logos ou marcas). Usado na abertura, no resumo e no encerramento.
const ACENTOS_IA: Record<string, {principal: string; secundaria: string}> = {
  'claude-code': {principal: ACENTO.rosa, secundaria: ACENTO.amarelo},
  codex: {principal: ACENTO.turquesa, secundaria: ACENTO.ceu},
  chatgpt: {principal: ACENTO.lima, secundaria: ACENTO.turquesa},
  'copilot-cli': {principal: ACENTO.lavanda, secundaria: ACENTO.rosa},
  'gemini-cli': {principal: ACENTO.ceu, secundaria: ACENTO.lavanda},
};

export const acentoIa = (id: string) => ACENTOS_IA[id] ?? ACENTOS_IA['claude-code'];
