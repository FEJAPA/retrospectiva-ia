import React from 'react';
import {interpolate, useCurrentFrame} from 'remotion';
import type {Dados} from '../dados';
import {Cena, Contador, Entrada, Rotulo, Sub, Titulo} from '../componentes';
import {ACENTO, COR, compacto, decimal, plural} from '../tema';

/* 1. Abertura */
export const Abertura: React.FC<{d: Dados}> = ({d}) => {
  const frame = useCurrentFrame();
  return (
    <Cena acento={ACENTO.rosa} secundaria={ACENTO.amarelo} variante={0} justificar="center">
      <Entrada atraso={0} de="esquerda">
        <div style={{fontSize: 64, fontWeight: 700, color: COR.textoSub}}>Sua</div>
      </Entrada>
      <Entrada atraso={6}>
        <div style={{fontSize: 118, fontWeight: 900, letterSpacing: '-0.05em', lineHeight: 0.95}}>
          Retrospectiva
          <br />
          Claude
        </div>
      </Entrada>
      <Entrada atraso={12} de="escala" style={{transformOrigin: 'left center'}}>
        <div
          style={{
            fontSize: 300,
            fontWeight: 900,
            letterSpacing: '-0.06em',
            lineHeight: 1,
            color: ACENTO.rosa,
            marginTop: 10,
            translate: `${interpolate(frame, [12, 120], [0, 24])}px 0px`,
          }}
        >
          {d.ano}
        </div>
      </Entrada>
      <Entrada atraso={22}>
        <div style={{fontSize: 72, fontWeight: 900, letterSpacing: '-0.03em', marginTop: 24}}>
          chegou, {d.nome}.
        </div>
      </Entrada>
    </Cena>
  );
};

/* 2. Tokens e custo */
export const Tokens: React.FC<{d: Dados}> = ({d}) => {
  const b = d.base;
  const total = compacto(b.tokens_total);
  const saida = compacto(b.tokens.saida || b.tokens_claude);
  const cache = compacto(b.tokens.cache_leitura);
  return (
    <Cena acento={ACENTO.amarelo} secundaria={ACENTO.laranja} variante={1}>
      <Rotulo acento={ACENTO.amarelo}>Tokens</Rotulo>
      <Titulo>Juntos, vocês processaram</Titulo>
      <Entrada atraso={8} style={{marginTop: 40}}>
        <div style={{fontSize: 260, fontWeight: 900, letterSpacing: '-0.06em', lineHeight: 0.95, color: ACENTO.amarelo}}>
          <Contador valor={total.valor} casas={total.casas} duracao={50} />
        </div>
        <div style={{fontSize: 80, fontWeight: 900, letterSpacing: '-0.03em'}}>
          {total.unidade} de tokens
        </div>
      </Entrada>
      <Entrada atraso={24} style={{marginTop: 56}}>
        <div style={{display: 'flex', flexDirection: 'column', gap: 18, fontSize: 40, fontWeight: 700, color: COR.textoSub}}>
          <div>
            <span style={{color: COR.texto}}>{decimal(saida.valor, saida.casas)} {saida.unidade}</span> escritos pelo Claude
          </div>
          <div>
            <span style={{color: COR.texto}}>{decimal(cache.valor, cache.casas)} {cache.unidade}</span> relidos do cache
          </div>
        </div>
      </Entrada>
      <div style={{flex: 1, maxHeight: 140}} />
      <Entrada atraso={36} de="escala">
        <div style={{background: COR.elevado, borderRadius: 16, padding: '36px 44px', borderLeft: `14px solid ${ACENTO.amarelo}`}}>
          <div style={{fontSize: 34, fontWeight: 700, color: COR.textoSub}}>Custo estimado na API</div>
          <div style={{fontSize: 120, fontWeight: 900, letterSpacing: '-0.04em', lineHeight: 1.05}}>
            <Contador valor={b.custo_usd} atraso={38} prefixo="US$ " />
          </div>
        </div>
      </Entrada>
    </Cena>
  );
};

/* 3. Horas e conversa mais longa */
export const Horas: React.FC<{d: Dados}> = ({d}) => {
  const b = d.base;
  return (
    <Cena acento={ACENTO.ceu} secundaria={ACENTO.lavanda} variante={2}>
      <Rotulo acento={ACENTO.ceu}>Tempo juntos</Rotulo>
      <Entrada atraso={6} style={{marginTop: 40}}>
        <div style={{fontSize: 380, fontWeight: 900, letterSpacing: '-0.07em', lineHeight: 0.9, color: ACENTO.ceu}}>
          <Contador valor={b.horas} duracao={48} />
        </div>
        <div style={{fontSize: 96, fontWeight: 900, letterSpacing: '-0.04em', lineHeight: 1}}>
          {plural(b.horas, 'hora', 'horas')} conversando
        </div>
      </Entrada>
      <Sub atraso={18} style={{marginTop: 36}}>
        <span style={{color: COR.texto}}>{b.mensagens.toLocaleString('pt-BR')}</span> mensagens em{' '}
        <span style={{color: COR.texto}}>{b.conversas.toLocaleString('pt-BR')}</span> conversas
      </Sub>
      <div style={{flex: 1, maxHeight: 140}} />
      <Entrada atraso={30} de="escala">
        <div style={{background: ACENTO.ceu, color: '#000', borderRadius: 16, padding: '40px 44px'}}>
          <div style={{fontSize: 36, fontWeight: 700}}>A conversa mais longa durou</div>
          <div style={{fontSize: 150, fontWeight: 900, letterSpacing: '-0.05em', lineHeight: 1}}>
            <Contador valor={b.conversa_mais_longa_h} casas={1} atraso={34} sufixo=" h" />
          </div>
        </div>
      </Entrada>
    </Cena>
  );
};
