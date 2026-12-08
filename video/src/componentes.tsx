import React from 'react';
import {
  AbsoluteFill,
  Easing,
  interpolate,
  spring,
  useCurrentFrame,
  useVideoConfig,
} from 'remotion';
import {COR, MARGEM_TOPO, MARGEM_X, decimal, fontFamily, inteiro} from './tema';

const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;

/** Progresso de mola (0..1) com atraso em frames. */
export const useMola = (atraso = 0, damping = 16) => {
  const frame = useCurrentFrame();
  const {fps} = useVideoConfig();
  return spring({frame: frame - atraso, fps, config: {damping, stiffness: 140, mass: 0.7}});
};

/* ---------------------------------------------------------------- Fundo -- */

type FundoProps = {acento: string; variante: number; secundaria?: string};

/** Formas geométricas próprias em movimento, sempre nas bordas para não competir com o texto. */
export const Fundo: React.FC<FundoProps> = ({acento, variante, secundaria}) => {
  const frame = useCurrentFrame();
  const sec = secundaria ?? acento;
  const giro = frame * 0.6;
  const flutua = Math.sin(frame / 22) * 18;
  const entra = interpolate(frame, [0, 24], [0, 1], {...clamp, easing: Easing.out(Easing.cubic)});

  const formas: React.ReactNode[] = [];
  const v = variante % 4;

  if (v === 0) {
    formas.push(
      <div key="c" style={{position: 'absolute', width: 760, height: 760, borderRadius: '50%', background: acento, opacity: 0.22, right: -380, bottom: -300 + flutua, scale: String(0.6 + 0.4 * entra)}} />,
      <div key="r" style={{position: 'absolute', width: 300, height: 300, borderRadius: '50%', border: `28px solid ${sec}`, opacity: 0.55, left: -150, top: 1500 - flutua}} />,
      <div key="q" style={{position: 'absolute', width: 120, height: 120, background: acento, right: 70, top: 46, rotate: `${giro}deg`, opacity: entra}} />,
    );
  } else if (v === 1) {
    formas.push(
      <div key="t" style={{position: 'absolute', right: -300, top: -260, width: 0, height: 0, borderLeft: '320px solid transparent', borderRight: '320px solid transparent', borderBottom: `560px solid ${acento}`, opacity: 0.16, rotate: `${15 + giro * 0.2}deg`}} />,
      <div key="c" style={{position: 'absolute', width: 220, height: 220, borderRadius: '50%', background: sec, opacity: 0.5, left: -110, bottom: 20 + flutua}} />,
      ...Array.from({length: 5}, (_, i) => (
        <div key={`l${i}`} style={{position: 'absolute', left: 0, bottom: 40 + i * 34, height: 12, borderRadius: 6, background: acento, opacity: 0.35, width: interpolate(frame, [i * 4, 30 + i * 4], [0, 260 - i * 40], clamp)}} />
      )),
    );
  } else if (v === 2) {
    formas.push(
      <div key="a" style={{position: 'absolute', width: 900, height: 900, borderRadius: '50%', border: `60px solid ${acento}`, opacity: 0.16, left: -520, top: -420 + flutua}} />,
      <div key="b" style={{position: 'absolute', width: 160, height: 160, borderRadius: 24, background: sec, right: 60, bottom: 60, rotate: `${-giro}deg`, opacity: 0.7 * entra}} />,
      ...Array.from({length: 4}, (_, i) => (
        <div key={`d${i}`} style={{position: 'absolute', width: 26, height: 26, borderRadius: '50%', background: acento, right: 80 + i * 48, top: 60, opacity: 0.4 + 0.6 * ((Math.floor(frame / 15) + i) % 4 === 0 ? 1 : 0)}} />
      )),
    );
  } else {
    formas.push(
      <div key="s" style={{position: 'absolute', width: 1400, height: 180, background: acento, opacity: 0.18, left: -200, bottom: 160, rotate: '-14deg', translate: `${interpolate(frame, [0, 300], [-120, 120])}px 0px`}} />,
      <div key="s2" style={{position: 'absolute', width: 1400, height: 70, background: sec, opacity: 0.3, left: -200, bottom: 60, rotate: '-14deg', translate: `${interpolate(frame, [0, 300], [120, -120])}px 0px`}} />,
      <div key="r" style={{position: 'absolute', width: 200, height: 200, borderRadius: '50%', border: `22px solid ${acento}`, right: -60, top: -40 + flutua, opacity: 0.7}} />,
    );
  }

  return (
    <AbsoluteFill style={{overflow: 'hidden'}}>
      <AbsoluteFill
        style={{
          background: `radial-gradient(120% 60% at 50% 0%, ${acento}26 0%, ${COR.fundo} 60%), ${COR.fundo}`,
        }}
      />
      {formas}
    </AbsoluteFill>
  );
};

/* ---------------------------------------------------------------- Cena -- */

type CenaProps = {
  acento: string;
  variante: number;
  secundaria?: string;
  children: React.ReactNode;
  justificar?: React.CSSProperties['justifyContent'];
};

export const Cena: React.FC<CenaProps> = ({acento, variante, secundaria, children, justificar}) => (
  <AbsoluteFill style={{backgroundColor: COR.fundo, fontFamily, color: COR.texto}}>
    <Fundo acento={acento} variante={variante} secundaria={secundaria} />
    <AbsoluteFill
      style={{
        padding: `${MARGEM_TOPO}px ${MARGEM_X}px 140px`,
        display: 'flex',
        flexDirection: 'column',
        justifyContent: justificar ?? 'flex-start',
      }}
    >
      {children}
    </AbsoluteFill>
  </AbsoluteFill>
);

/* ------------------------------------------------------------- Entrada -- */

type EntradaProps = {
  atraso?: number;
  de?: 'baixo' | 'esquerda' | 'escala';
  style?: React.CSSProperties;
  children: React.ReactNode;
};

export const Entrada: React.FC<EntradaProps> = ({atraso = 0, de = 'baixo', style, children}) => {
  const p = useMola(atraso);
  const desloc =
    de === 'baixo'
      ? `0px ${interpolate(p, [0, 1], [70, 0])}px`
      : de === 'esquerda'
        ? `${interpolate(p, [0, 1], [-120, 0])}px 0px`
        : undefined;
  return (
    <div
      style={{
        opacity: interpolate(p, [0, 0.6], [0, 1], clamp),
        translate: desloc,
        scale: de === 'escala' ? String(interpolate(p, [0, 1], [0.6, 1])) : undefined,
        ...style,
      }}
    >
      {children}
    </div>
  );
};

/* ------------------------------------------------------------- Títulos -- */

export const Rotulo: React.FC<{acento: string; children: React.ReactNode; atraso?: number}> = ({acento, children, atraso = 0}) => (
  <Entrada atraso={atraso} de="esquerda">
    <div
      style={{
        display: 'inline-block',
        background: acento,
        color: '#000',
        fontWeight: 900,
        fontSize: 32,
        letterSpacing: '0.08em',
        textTransform: 'uppercase',
        padding: '10px 24px',
        borderRadius: 500,
      }}
    >
      {children}
    </div>
  </Entrada>
);

export const Titulo: React.FC<{children: React.ReactNode; atraso?: number; tamanho?: number; style?: React.CSSProperties}> = ({
  children,
  atraso = 4,
  tamanho = 96,
  style,
}) => (
  <Entrada atraso={atraso}>
    <div
      style={{
        fontWeight: 900,
        fontSize: tamanho,
        lineHeight: 1.02,
        letterSpacing: '-0.04em',
        marginTop: 28,
        ...style,
      }}
    >
      {children}
    </div>
  </Entrada>
);

export const Sub: React.FC<{children: React.ReactNode; atraso?: number; style?: React.CSSProperties}> = ({children, atraso = 10, style}) => (
  <Entrada atraso={atraso}>
    <div style={{fontSize: 44, fontWeight: 700, color: COR.textoSub, lineHeight: 1.25, ...style}}>{children}</div>
  </Entrada>
);

/* ------------------------------------------------------------ Contador -- */

type ContadorProps = {
  valor: number;
  casas?: number;
  atraso?: number;
  duracao?: number;
  prefixo?: string;
  sufixo?: string;
  style?: React.CSSProperties;
};

/** Número que conta para cima com desaceleração. */
export const Contador: React.FC<ContadorProps> = ({valor, casas = 0, atraso = 6, duracao = 42, prefixo = '', sufixo = '', style}) => {
  const frame = useCurrentFrame();
  const t = interpolate(frame, [atraso, atraso + duracao], [0, 1], {...clamp, easing: Easing.out(Easing.cubic)});
  const atual = valor * t;
  const texto = casas > 0 ? decimal(atual, casas) : inteiro(atual);
  return (
    <span style={{fontVariantNumeric: 'tabular-nums', ...style}}>
      {prefixo}
      {texto}
      {sufixo}
    </span>
  );
};

/* ------------------------------------------------------------ Elipse -- */

export const Elipse: React.FC<{children: React.ReactNode; style?: React.CSSProperties}> = ({children, style}) => (
  <div style={{whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis', minWidth: 0, ...style}}>{children}</div>
);

/* ------------------------------------------------------------ ListaTop -- */

export type ItemTop = {nome: string; valor: number; detalhe: string};

type ListaTopProps = {
  itens: ItemTop[];
  acento: string;
  atrasoInicial?: number;
  passo?: number;
  compacta?: boolean;
};

/** Lista "Top 5" com posição, nome, barra proporcional e métrica, entrando em stagger. */
export const ListaTop: React.FC<ListaTopProps> = ({itens, acento, atrasoInicial = 14, passo = 8, compacta = false}) => {
  const max = Math.max(1, ...itens.map((i) => i.valor));
  return (
    <div style={{display: 'flex', flexDirection: 'column', gap: compacta ? 16 : 50}}>
      {itens.map((item, i) => (
        <LinhaTop
          key={item.nome + i}
          posicao={i + 1}
          item={item}
          fracao={item.valor / max}
          acento={acento}
          atraso={atrasoInicial + i * passo}
          compacta={compacta}
        />
      ))}
    </div>
  );
};

const LinhaTop: React.FC<{posicao: number; item: ItemTop; fracao: number; acento: string; atraso: number; compacta: boolean}> = ({
  posicao,
  item,
  fracao,
  acento,
  atraso,
  compacta,
}) => {
  const p = useMola(atraso, 15);
  const barra = useMola(atraso + 6, 22);
  const lado = compacta ? 76 : 108;
  const destaque = posicao === 1;
  return (
    <div
      style={{
        display: 'flex',
        alignItems: 'center',
        gap: 28,
        opacity: interpolate(p, [0, 0.5], [0, 1], clamp),
        translate: `${interpolate(p, [0, 1], [160, 0])}px 0px`,
      }}
    >
      <div
        style={{
          width: lado,
          height: lado,
          flexShrink: 0,
          borderRadius: 8,
          background: destaque ? acento : COR.elevado,
          color: destaque ? '#000' : acento,
          fontWeight: 900,
          fontSize: compacta ? 44 : 56,
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
          fontVariantNumeric: 'tabular-nums',
        }}
      >
        {posicao}
      </div>
      <div style={{flex: 1, minWidth: 0, display: 'flex', flexDirection: 'column', gap: compacta ? 8 : 12}}>
        <Elipse style={{fontSize: compacta ? 40 : 54, fontWeight: 900, letterSpacing: '-0.02em', lineHeight: 1.1}}>{item.nome}</Elipse>
        <div style={{display: 'flex', alignItems: 'center', gap: 20}}>
          <div style={{flex: 1, height: compacta ? 12 : 16, borderRadius: 8, background: COR.trilhoBarra, overflow: 'hidden'}}>
            <div
              style={{
                height: '100%',
                borderRadius: 8,
                background: acento,
                width: `${Math.max(2, fracao * 100) * barra}%`,
              }}
            />
          </div>
          <div style={{fontSize: 30, fontWeight: 700, color: COR.textoSub, whiteSpace: 'nowrap', flexShrink: 0}}>{item.detalhe}</div>
        </div>
      </div>
    </div>
  );
};
