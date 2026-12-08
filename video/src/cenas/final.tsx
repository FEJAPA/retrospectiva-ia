import React from 'react';
import {interpolate, useCurrentFrame} from 'remotion';
import type {Dados} from '../dados';
import {Cena, Elipse, Entrada, useMola} from '../componentes';
import {ACENTO, COR, compactoTexto, inteiro} from '../tema';

const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;

/** Arte geométrica própria do cartão (no lugar de capa/foto). */
const Arte: React.FC = () => {
  const frame = useCurrentFrame();
  const giro = frame * 0.5;
  return (
    <div style={{position: 'relative', height: 300, borderRadius: 12, overflow: 'hidden', background: ACENTO.ultramar}}>
      <div style={{position: 'absolute', width: 420, height: 420, borderRadius: '50%', background: ACENTO.rosa, left: -120, top: -170}} />
      <div style={{position: 'absolute', width: 260, height: 260, background: ACENTO.amarelo, right: 120, top: 70, rotate: `${giro}deg`}} />
      <div style={{position: 'absolute', width: 200, height: 200, borderRadius: '50%', border: `34px solid ${ACENTO.lima}`, right: -50, bottom: -80}} />
      <div style={{position: 'absolute', width: 600, height: 44, background: ACENTO.turquesa, left: 160, bottom: 40, rotate: '-10deg'}} />
    </div>
  );
};

const Coluna: React.FC<{titulo: string; itens: string[]; atraso: number}> = ({titulo, itens, atraso}) => (
  <div style={{flex: 1, minWidth: 0}}>
    <Entrada atraso={atraso}>
      <div style={{fontSize: 30, fontWeight: 700, color: COR.textoSub, marginBottom: 10}}>{titulo}</div>
    </Entrada>
    {itens.length === 0 ? (
      <div style={{fontSize: 34, fontWeight: 700, color: COR.textoSub}}>—</div>
    ) : (
      itens.map((t, i) => (
        <Entrada key={t + i} atraso={atraso + 3 + i * 3}>
          <div style={{display: 'flex', gap: 14, fontSize: 34, fontWeight: 700, lineHeight: 1.45}}>
            <span style={{color: COR.textoSub, width: 24, flexShrink: 0, fontVariantNumeric: 'tabular-nums'}}>{i + 1}</span>
            <Elipse style={{flex: 1}}>{t}</Elipse>
          </div>
        </Entrada>
      ))
    )}
  </div>
);

const Destaque: React.FC<{rotulo: string; valor: string; atraso: number}> = ({rotulo, valor, atraso}) => (
  <Entrada atraso={atraso} style={{flex: 1, minWidth: 0}}>
    <div style={{fontSize: 30, fontWeight: 700, color: COR.textoSub}}>{rotulo}</div>
    <Elipse style={{fontSize: 56, fontWeight: 900, letterSpacing: '-0.03em', lineHeight: 1.15}}>{valor}</Elipse>
  </Entrada>
);

/* 12. Resumo: summary card */
export const Resumo: React.FC<{d: Dados}> = ({d}) => {
  const b = d.base;
  const p = useMola(0, 18);
  const palavra = d.top_palavras[0]?.palavra ?? '—';
  const modelo = d.modelos[0]?.nome ?? '—';
  return (
    <Cena acento={ACENTO.ultramar} secundaria={ACENTO.rosa} variante={3} justificar="center">
      <div
        style={{
          background: COR.card,
          borderRadius: 24,
          padding: 40,
          boxShadow: '0 16px 60px rgba(0,0,0,0.6)',
          opacity: interpolate(p, [0, 0.4], [0, 1], clamp),
          translate: `0px ${interpolate(p, [0, 1], [140, 0])}px`,
          scale: String(interpolate(p, [0, 1], [0.92, 1])),
        }}
      >
        <Arte />
        <Entrada atraso={8}>
          <div style={{fontSize: 72, fontWeight: 900, letterSpacing: '-0.04em', lineHeight: 1.05, marginTop: 34}}>
            {d.nome} · {d.ano}
          </div>
        </Entrada>
        <div style={{display: 'flex', gap: 36, marginTop: 34}}>
          <Coluna titulo="Top projetos" itens={d.top_projetos.map((x) => x.nome)} atraso={14} />
          <Coluna titulo="Top ferramentas" itens={d.top_ferramentas.map((x) => x.nome)} atraso={20} />
        </div>
        <div style={{height: 2, background: 'rgba(255,255,255,0.1)', margin: '34px 0'}} />
        <div style={{display: 'flex', gap: 36}}>
          <Destaque rotulo="Horas" valor={inteiro(b.horas)} atraso={34} />
          <Destaque rotulo="Tokens" valor={compactoTexto(b.tokens_total)} atraso={38} />
        </div>
        <div style={{display: 'flex', gap: 36, marginTop: 26}}>
          <Destaque rotulo="Modelo favorito" valor={modelo} atraso={42} />
          <Destaque rotulo="Palavra do ano" valor={palavra} atraso={46} />
        </div>
      </div>
    </Cena>
  );
};

/* 13. Encerramento */
export const Encerramento: React.FC<{d: Dados}> = ({d}) => {
  const frame = useCurrentFrame();
  return (
    <Cena acento={ACENTO.rosa} secundaria={ACENTO.ceu} variante={0} justificar="center">
      <Entrada atraso={0}>
        <div style={{fontSize: 170, fontWeight: 900, letterSpacing: '-0.06em', lineHeight: 0.95}}>
          Até <span style={{color: ACENTO.rosa}}>{d.ano + 1}</span>,
        </div>
      </Entrada>
      <Entrada atraso={8}>
        <div style={{fontSize: 170, fontWeight: 900, letterSpacing: '-0.06em', lineHeight: 1}}>{d.nome}.</div>
      </Entrada>
      <Entrada atraso={20}>
        <div
          style={{
            fontSize: 44,
            fontWeight: 700,
            color: COR.textoSub,
            marginTop: 44,
            opacity: interpolate(frame, [90, 119], [1, 0.85], clamp),
          }}
        >
          Obrigado por {inteiro(d.base.mensagens)} mensagens.
        </div>
      </Entrada>
    </Cena>
  );
};
