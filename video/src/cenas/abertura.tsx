import React from 'react';
import {interpolate, useCurrentFrame} from 'remotion';
import {disponivel, type Dados} from '../dados';
import {Cena, Contador, Elipse, Entrada, Rotulo, Sub, Titulo} from '../componentes';
import {ACENTO, COR, acentoIa, compacto, decimal, inteiro, plural} from '../tema';

/** "Retrospectiva" (13 letras) já ocupa a largura útil: nomes mais longos encolhem na mesma proporção. */
const tamanhoNome = (nome: string) => (nome.length <= 12 ? 118 : Math.max(60, Math.floor((118 * 12) / nome.length)));

/* 1. Abertura */
export const Abertura: React.FC<{d: Dados}> = ({d}) => {
  const frame = useCurrentFrame();
  const cor = acentoIa(d.ia.id);
  return (
    <Cena acento={cor.principal} secundaria={cor.secundaria} variante={0} justificar="center">
      <Entrada atraso={0} de="esquerda">
        <div style={{fontSize: 64, fontWeight: 700, color: COR.textoSub}}>Sua</div>
      </Entrada>
      <Entrada atraso={6}>
        <div style={{fontSize: 118, fontWeight: 900, letterSpacing: '-0.05em', lineHeight: 0.95}}>
          Retrospectiva
        </div>
        <Elipse style={{fontSize: tamanhoNome(d.ia.nome), fontWeight: 900, letterSpacing: '-0.05em', lineHeight: 1.1, paddingBottom: 4}}>
          {d.ia.nome}
        </Elipse>
      </Entrada>
      <Entrada atraso={12} de="escala" style={{transformOrigin: 'left center'}}>
        <div
          style={{
            fontSize: 300,
            fontWeight: 900,
            letterSpacing: '-0.06em',
            lineHeight: 1,
            color: cor.principal,
            marginTop: 0,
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
  const total = compacto(b.tokens_total ?? 0);
  const ia = disponivel.tokensIa(d);
  const cacheN = disponivel.cache(d);
  const linhas = [
    ia !== null ? {c: compacto(ia), texto: `escritos pelo ${d.ia.nome}`} : null,
    cacheN !== null ? {c: compacto(cacheN), texto: 'relidos do cache'} : null,
  ].filter((x) => x !== null);
  const custo = disponivel.custo(d) ? (b.custo_usd ?? 0) : null;
  return (
    <Cena acento={ACENTO.amarelo} secundaria={ACENTO.laranja} variante={1}>
      <Rotulo acento={ACENTO.amarelo}>Tokens</Rotulo>
      <Titulo>Juntos, vocês processaram</Titulo>
      <Entrada atraso={8} style={{marginTop: 40}}>
        <div style={{fontSize: 260, fontWeight: 900, letterSpacing: '-0.06em', lineHeight: 0.95, color: ACENTO.amarelo}}>
          <Contador valor={total.valor} casas={total.casas} duracao={50} />
        </div>
        <div style={{fontSize: 80, fontWeight: 900, letterSpacing: '-0.03em'}}>
          {total.unidade ? `${total.unidade} de tokens` : 'tokens'}
        </div>
      </Entrada>
      {linhas.length > 0 ? (
        <Entrada atraso={24} style={{marginTop: 56}}>
          <div style={{display: 'flex', flexDirection: 'column', gap: 18, fontSize: 40, fontWeight: 700, color: COR.textoSub}}>
            {linhas.map((l) => (
              <div key={l.texto}>
                <span style={{color: COR.texto}}>
                  {decimal(l.c.valor, l.c.casas)}
                  {l.c.unidade ? ` ${l.c.unidade}` : ''}
                </span>{' '}
                {l.texto}
              </div>
            ))}
          </div>
        </Entrada>
      ) : null}
      <div style={{flex: 1, maxHeight: 140}} />
      {custo !== null ? (
        <Entrada atraso={36} de="escala">
          <div style={{background: COR.elevado, borderRadius: 16, padding: '36px 44px', borderLeft: `14px solid ${ACENTO.amarelo}`}}>
            <div style={{fontSize: 34, fontWeight: 700, color: COR.textoSub}}>Custo estimado na API</div>
            <div style={{fontSize: 120, fontWeight: 900, letterSpacing: '-0.04em', lineHeight: 1.05}}>
              <Contador valor={custo} atraso={38} prefixo="US$ " />
            </div>
          </div>
        </Entrada>
      ) : null}
    </Cena>
  );
};

/* 3. Horas e conversa mais longa */
export const Horas: React.FC<{d: Dados}> = ({d}) => {
  const b = d.base;
  const horas = b.horas ?? 0;
  return (
    <Cena acento={ACENTO.ceu} secundaria={ACENTO.lavanda} variante={2}>
      <Rotulo acento={ACENTO.ceu}>Tempo juntos</Rotulo>
      <Entrada atraso={6} style={{marginTop: 40}}>
        <div style={{fontSize: 380, fontWeight: 900, letterSpacing: '-0.07em', lineHeight: 0.9, color: ACENTO.ceu}}>
          <Contador valor={horas} duracao={48} />
        </div>
        <div style={{fontSize: 96, fontWeight: 900, letterSpacing: '-0.04em', lineHeight: 1}}>
          {plural(horas, 'hora', 'horas')} conversando
        </div>
      </Entrada>
      {b.mensagens > 0 ? (
        <Sub atraso={18} style={{marginTop: 36}}>
          <span style={{color: COR.texto}}>{inteiro(b.mensagens)}</span> {plural(b.mensagens, 'mensagem', 'mensagens')}
          {b.conversas > 0 ? (
            <>
              {' '}em <span style={{color: COR.texto}}>{inteiro(b.conversas)}</span> {plural(b.conversas, 'conversa', 'conversas')}
            </>
          ) : null}
        </Sub>
      ) : null}
      <div style={{flex: 1, maxHeight: 140}} />
      {disponivel.conversaMaisLonga(d) ? (
        <Entrada atraso={30} de="escala">
          <div style={{background: ACENTO.ceu, color: '#000', borderRadius: 16, padding: '40px 44px'}}>
            <div style={{fontSize: 36, fontWeight: 700}}>A conversa mais longa durou</div>
            <div style={{fontSize: 150, fontWeight: 900, letterSpacing: '-0.05em', lineHeight: 1}}>
              <Contador valor={b.conversa_mais_longa_h ?? 0} casas={1} atraso={34} sufixo=" h" />
            </div>
          </div>
        </Entrada>
      ) : null}
    </Cena>
  );
};
