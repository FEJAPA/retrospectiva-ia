import React from 'react';
import {Audio} from '@remotion/media';
import {
  AbsoluteFill,
  CalculateMetadataFunction,
  Sequence,
  getStaticFiles,
  interpolate,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from 'remotion';
import exemplo from './dados-exemplo.json';
import {normalizar, type Dados} from './dados';
import {duracaoTotal, planejar, type CenaPlanejada, type IdCena} from './plano';
import {Abertura, Horas, Tokens} from './cenas/abertura';
import {Ferramentas, Palavras, Projetos, SkillsAgentes} from './cenas/listas';
import {Codigo, Modelos, Recorde, Ritmo} from './cenas/graficos';
import {Encerramento, Resumo} from './cenas/final';
import {COR} from './tema';

export type RetrospectivaProps = {
  dados?: Dados;
  plano?: CenaPlanejada[];
  temAudio?: boolean;
  fonteDados?: string;
};

const CENAS: Record<IdCena, React.FC<{d: Dados}>> = {
  abertura: Abertura,
  tokens: Tokens,
  horas: Horas,
  projetos: Projetos,
  ritmo: Ritmo,
  recorde: Recorde,
  ferramentas: Ferramentas,
  skills: SkillsAgentes,
  modelos: Modelos,
  palavras: Palavras,
  codigo: Codigo,
  resumo: Resumo,
  encerramento: Encerramento,
};

const existeEmPublic = (nome: string) => getStaticFiles().some((f) => f.name === nome);

/** Lê public/dados.json se existir (gerado pela skill); senão usa src/dados-exemplo.json. */
export const calcularMetadados: CalculateMetadataFunction<RetrospectivaProps> = async ({props, abortSignal}) => {
  let bruto: unknown = exemplo;
  let fonteDados = 'src/dados-exemplo.json';
  if (existeEmPublic('dados.json')) {
    try {
      const r = await fetch(staticFile('dados.json'), {signal: abortSignal});
      if (r.ok) {
        bruto = await r.json();
        fonteDados = 'public/dados.json';
      }
    } catch {
      // JSON ausente ou inválido: segue com o exemplo.
    }
  }
  const dados = normalizar(bruto);
  const plano = planejar(dados);
  return {
    durationInFrames: duracaoTotal(plano),
    props: {...props, dados, plano, temAudio: existeEmPublic('trilha.wav'), fonteDados},
  };
};

const Trilha: React.FC = () => {
  const frame = useCurrentFrame();
  const {durationInFrames, fps} = useVideoConfig();
  return (
    <Audio
      src={staticFile('trilha.wav')}
      volume={interpolate(frame, [durationInFrames - 2 * fps, durationInFrames - 1], [1, 0], {
        extrapolateLeft: 'clamp',
        extrapolateRight: 'clamp',
      })}
    />
  );
};

export const Retrospectiva: React.FC<RetrospectivaProps> = ({dados, plano, temAudio}) => {
  const d = dados ?? normalizar(exemplo);
  const cenas = plano ?? planejar(d);
  return (
    <AbsoluteFill style={{backgroundColor: COR.fundo}}>
      {cenas.map((c) => {
        const Componente = CENAS[c.id];
        return (
          <Sequence key={c.id} name={`${c.numero}. ${c.titulo}`} from={c.from} durationInFrames={c.durationInFrames}>
            <Componente d={d} />
          </Sequence>
        );
      })}
      {temAudio ? <Trilha /> : null}
    </AbsoluteFill>
  );
};
