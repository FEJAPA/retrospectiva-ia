import {disponivel, type Dados} from './dados';

// Compasso de 2 s a 30 fps: todas as cenas duram múltiplos de 60 frames,
// então todo corte cai num downbeat da trilha (120 BPM).
export const FPS = 30;
export const COMPASSO = 60;

export type IdCena =
  | 'abertura'
  | 'tokens'
  | 'horas'
  | 'projetos'
  | 'ritmo'
  | 'recorde'
  | 'ferramentas'
  | 'skills'
  | 'modelos'
  | 'palavras'
  | 'codigo'
  | 'resumo'
  | 'encerramento';

export type CenaPlanejada = {
  id: IdCena;
  numero: number; // 1..13, na ordem das cenas
  titulo: string;
  from: number;
  durationInFrames: number;
};

type Definicao = {
  id: IdCena;
  titulo: string;
  compassos: number;
  ativa: (d: Dados) => boolean;
};

const sempre = () => true;

export const DEFINICOES: Definicao[] = [
  {id: 'abertura', titulo: 'Abertura', compassos: 2, ativa: sempre},
  {id: 'tokens', titulo: 'Tokens', compassos: 3, ativa: disponivel.tokens},
  {id: 'horas', titulo: 'Horas', compassos: 3, ativa: disponivel.horas},
  {id: 'projetos', titulo: 'Top projetos', compassos: 4, ativa: disponivel.projetos},
  {id: 'ritmo', titulo: 'Ritmo', compassos: 3, ativa: disponivel.ritmo},
  {id: 'recorde', titulo: 'Dia recorde', compassos: 3, ativa: disponivel.recorde},
  {id: 'ferramentas', titulo: 'Top ferramentas', compassos: 3, ativa: disponivel.ferramentas},
  {
    id: 'skills',
    titulo: 'Skills e agentes',
    compassos: 3,
    ativa: (d) => disponivel.skills(d) || disponivel.agentes(d),
  },
  {id: 'modelos', titulo: 'Modelos', compassos: 3, ativa: disponivel.modelos},
  {id: 'palavras', titulo: 'Palavras', compassos: 3, ativa: disponivel.palavras},
  {id: 'codigo', titulo: 'Código', compassos: 2, ativa: disponivel.codigo},
  {id: 'resumo', titulo: 'Resumo', compassos: 4, ativa: sempre},
  {id: 'encerramento', titulo: 'Encerramento', compassos: 2, ativa: sempre},
];

export const planejar = (d: Dados): CenaPlanejada[] => {
  let from = 0;
  const out: CenaPlanejada[] = [];
  DEFINICOES.forEach((def, i) => {
    if (!def.ativa(d)) return;
    const durationInFrames = def.compassos * COMPASSO;
    out.push({id: def.id, numero: i + 1, titulo: def.titulo, from, durationInFrames});
    from += durationInFrames;
  });
  return out;
};

export const duracaoTotal = (plano: CenaPlanejada[]): number =>
  plano.reduce((s, c) => s + c.durationInFrames, 0);
