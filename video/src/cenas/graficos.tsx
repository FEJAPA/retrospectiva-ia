import React from 'react';
import {interpolate, useCurrentFrame} from 'remotion';
import {disponivel, type Dados} from '../dados';
import {Cena, Contador, Elipse, Entrada, Rotulo, Titulo, useMola} from '../componentes';
import {
  ACENTO,
  COR,
  DIAS_CURTOS,
  DIAS_LONGOS,
  compacto,
  dataCurta,
  dataLonga,
  decimal,
  diaDaSemana,
  plural,
} from '../tema';

const tokensTexto = (n: number) => {
  const c = compacto(n);
  const de = c.unidade === 'mil' || c.unidade === '' ? '' : ' de';
  return `${decimal(c.valor, c.casas)}${c.unidade ? ' ' + c.unidade : ''}${de} tokens`;
};

const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;

const indiceMax = (v: number[]) => v.reduce((m, x, i) => (x > v[m] ? i : m), 0);

const Barra: React.FC<{altura: number; cor: string; atraso: number; largura: number | string}> = ({altura, cor, atraso, largura}) => {
  const p = useMola(atraso, 18);
  return (
    <div style={{width: largura, height: '100%', display: 'flex', alignItems: 'flex-end'}}>
      <div style={{width: '100%', height: `${Math.max(1.5, altura * 100) * p}%`, background: cor, borderRadius: 6}} />
    </div>
  );
};

/* 5. Ritmo: por hora e dia da semana */
export const Ritmo: React.FC<{d: Dados}> = ({d}) => {
  const horas = d.por_hora;
  const pico = horas.some((x) => x > 0) ? indiceMax(horas) : d.base.hora_pico;
  const maxH = Math.max(1, ...horas);
  const dias = d.por_dia_semana;
  const diaFav = indiceMax(dias);
  const maxD = Math.max(1, ...dias);
  const acento = ACENTO.laranja;
  const ALTURA_GRAFICO = 520;
  return (
    <Cena acento={acento} secundaria={ACENTO.amarelo} variante={2}>
      <Rotulo acento={acento}>Seu ritmo</Rotulo>
      <Titulo>
        Seu pico é às <span style={{color: acento}}>{pico}h</span>
      </Titulo>
      <Entrada atraso={8} style={{marginTop: 70}}>
        <div style={{position: 'relative', height: ALTURA_GRAFICO, display: 'flex', alignItems: 'flex-end', gap: 8}}>
          {horas.map((v, i) => (
            <Barra
              key={i}
              largura={`calc((100% - ${23 * 8}px) / 24)`}
              altura={v / maxH}
              cor={i === pico ? acento : 'rgba(255,255,255,0.38)'}
              atraso={10 + i * 1.5}
            />
          ))}
        </div>
        <div style={{position: 'relative', height: 50, marginTop: 14}}>
          {[0, 6, 12, 18, 23].map((h) => (
            <div
              key={h}
              style={{
                position: 'absolute',
                left: `${((h + 0.5) / 24) * 100}%`,
                translate: '-50% 0px',
                fontSize: 30,
                fontWeight: 700,
                color: COR.textoSub,
              }}
            >
              {h}h
            </div>
          ))}
        </div>
      </Entrada>
      <Entrada atraso={34} style={{marginTop: 70}}>
        <div style={{fontSize: 40, fontWeight: 700, color: COR.textoSub}}>Dia favorito</div>
        <div style={{fontSize: 92, fontWeight: 900, letterSpacing: '-0.04em', lineHeight: 1.05}}>{DIAS_LONGOS[diaFav]}</div>
      </Entrada>
      <Entrada atraso={40} style={{marginTop: 36}}>
        <div style={{display: 'flex', gap: 20, height: 280}}>
          {dias.map((v, i) => (
            <div key={i} style={{flex: 1, display: 'flex', flexDirection: 'column', gap: 12}}>
              <div style={{flex: 1}}>
                <Barra largura="100%" altura={v / maxD} cor={i === diaFav ? acento : 'rgba(255,255,255,0.38)'} atraso={42 + i * 3} />
              </div>
              <div style={{textAlign: 'center', fontSize: 30, fontWeight: 700, color: i === diaFav ? acento : COR.textoSub}}>
                {DIAS_CURTOS[i]}
              </div>
            </div>
          ))}
        </div>
      </Entrada>
    </Cena>
  );
};

/* 6. Dia recorde e sequência */
export const Recorde: React.FC<{d: Dados}> = ({d}) => {
  const r = d.dia_recorde;
  const b = d.base;
  const acento = ACENTO.lavanda;
  const frame = useCurrentFrame();
  const ativos = b.dias_periodo > 0 ? b.dias_ativos / b.dias_periodo : 0;
  return (
    <Cena acento={acento} secundaria={ACENTO.rosa} variante={3}>
      <Rotulo acento={acento}>Dia recorde</Rotulo>
      <Titulo tamanho={110}>{dataLonga(r.data) || '—'}</Titulo>
      <Entrada atraso={8}>
        <div style={{fontSize: 40, fontWeight: 700, color: COR.textoSub, marginTop: 8}}>{diaDaSemana(r.data)}</div>
      </Entrada>
      <div style={{display: 'flex', gap: 28, marginTop: 50}}>
        <Entrada atraso={14} de="escala" style={{flex: 1}}>
          <div style={{background: acento, color: '#000', borderRadius: 16, padding: '30px 36px'}}>
            <div style={{fontSize: 110, fontWeight: 900, letterSpacing: '-0.05em', lineHeight: 1}}>
              <Contador valor={r.mensagens} atraso={16} />
            </div>
            <div style={{fontSize: 36, fontWeight: 700}}>{plural(r.mensagens, 'mensagem', 'mensagens')}</div>
          </div>
        </Entrada>
        {disponivel.horasRecorde(d) ? (
          <Entrada atraso={20} de="escala" style={{flex: 1}}>
            <div style={{background: COR.elevado, borderRadius: 16, padding: '30px 36px'}}>
              <div style={{fontSize: 110, fontWeight: 900, letterSpacing: '-0.05em', lineHeight: 1, color: acento}}>
                <Contador valor={r.horas ?? 0} casas={1} atraso={22} />
              </div>
              <div style={{fontSize: 36, fontWeight: 700, color: COR.textoSub}}>horas no dia</div>
            </div>
          </Entrada>
        ) : null}
      </div>
      {b.sequencia_dias > 0 ? (
        <Entrada atraso={34} style={{marginTop: 90}}>
          <div style={{fontSize: 40, fontWeight: 700, color: COR.textoSub}}>Sequência</div>
          <div style={{display: 'flex', alignItems: 'baseline', gap: 24}}>
            <span style={{fontSize: 230, fontWeight: 900, letterSpacing: '-0.06em', lineHeight: 1, color: acento}}>
              <Contador valor={b.sequencia_dias} atraso={36} duracao={30} />
            </span>
            <span style={{fontSize: 64, fontWeight: 900, letterSpacing: '-0.03em', lineHeight: 1.05}}>
              {plural(b.sequencia_dias, 'dia', 'dias')}
              <br />
              {plural(b.sequencia_dias, 'seguido', 'seguidos')}
            </span>
          </div>
          {b.sequencia_inicio && b.sequencia_fim ? (
            <div style={{fontSize: 40, fontWeight: 700, color: COR.textoSub}}>
              de {dataCurta(b.sequencia_inicio)} a {dataCurta(b.sequencia_fim)}
            </div>
          ) : null}
        </Entrada>
      ) : null}
      {b.dias_periodo > 0 ? (
        <Entrada atraso={46} style={{marginTop: 60}}>
          <div style={{fontSize: 40, fontWeight: 700}}>
            {b.dias_ativos} de {b.dias_periodo} dias ativos
          </div>
          <div style={{height: 20, borderRadius: 10, background: COR.trilhoBarra, marginTop: 18, overflow: 'hidden'}}>
            <div
              style={{
                height: '100%',
                borderRadius: 10,
                background: acento,
                width: `${interpolate(frame, [48, 80], [0, ativos * 100], clamp)}%`,
              }}
            />
          </div>
        </Entrada>
      ) : null}
    </Cena>
  );
};

/* 9. Modelos: anel + legenda */
const CORES_MODELO = [ACENTO.pervinca, ACENTO.rosa, ACENTO.amarelo, ACENTO.turquesa, ACENTO.laranja, ACENTO.lima];

export const Modelos: React.FC<{d: Dados}> = ({d}) => {
  const frame = useCurrentFrame();
  const ms = d.modelos.slice(0, 5);
  const soma = ms.reduce((s, m) => s + m.pct, 0) || 1;
  const R = 210;
  const ESP = 70;
  const C = 2 * Math.PI * R;
  const progresso = interpolate(frame, [10, 60], [0, 1], {...clamp, easing: (t) => 1 - Math.pow(1 - t, 3)});
  let acumulado = 0;
  const principal = ms[0];
  const comTokens = disponivel.tokensModelo(d);
  return (
    <Cena acento={ACENTO.pervinca} secundaria={ACENTO.rosa} variante={0}>
      <Rotulo acento={ACENTO.pervinca}>Seus modelos</Rotulo>
      <Titulo>Quem escreveu as respostas</Titulo>
      <div style={{display: 'flex', justifyContent: 'center', marginTop: 50}}>
        <div style={{position: 'relative', width: 2 * R + ESP, height: 2 * R + ESP}}>
          <svg width={2 * R + ESP} height={2 * R + ESP} style={{rotate: '-90deg'}}>
            <circle cx={R + ESP / 2} cy={R + ESP / 2} r={R} fill="none" stroke={COR.elevado} strokeWidth={ESP} />
            {ms.map((m, i) => {
              const frac = m.pct / soma;
              const inicio = acumulado;
              acumulado += frac;
              const visivel = Math.max(0, Math.min(frac, progresso - inicio));
              const len = Math.max(0, visivel * C - (visivel > 0.01 ? 6 : 0));
              return (
                <circle
                  key={m.nome}
                  cx={R + ESP / 2}
                  cy={R + ESP / 2}
                  r={R}
                  fill="none"
                  stroke={CORES_MODELO[i % CORES_MODELO.length]}
                  strokeWidth={ESP}
                  strokeDasharray={`${len} ${C}`}
                  strokeDashoffset={-inicio * C}
                />
              );
            })}
          </svg>
          <div
            style={{
              position: 'absolute',
              inset: ESP + 20,
              display: 'flex',
              flexDirection: 'column',
              alignItems: 'center',
              justifyContent: 'center',
              textAlign: 'center',
            }}
          >
            <div style={{fontSize: 110, fontWeight: 900, letterSpacing: '-0.05em', lineHeight: 1, color: CORES_MODELO[0]}}>
              <Contador valor={principal.pct} casas={0} atraso={14} duracao={46} sufixo="%" />
            </div>
            <Elipse style={{fontSize: 40, fontWeight: 900, maxWidth: 300}}>{principal.nome}</Elipse>
          </div>
        </div>
      </div>
      <div style={{display: 'flex', flexDirection: 'column', gap: 22, marginTop: 56}}>
        {ms.map((m, i) => (
          <Entrada key={m.nome} atraso={24 + i * 7} de="esquerda">
            <div style={{display: 'flex', alignItems: 'center', gap: 26}}>
              <div style={{width: 40, height: 40, borderRadius: '50%', background: CORES_MODELO[i % CORES_MODELO.length], flexShrink: 0}} />
              <Elipse style={{flex: 1, fontSize: 48, fontWeight: 900, letterSpacing: '-0.02em'}}>{m.nome}</Elipse>
              {comTokens && m.tokens_saida !== null && m.tokens_saida > 0 ? (
                <div style={{fontSize: 30, fontWeight: 700, color: COR.textoSub, whiteSpace: 'nowrap'}}>{tokensTexto(m.tokens_saida)}</div>
              ) : null}
              <div style={{fontSize: 48, fontWeight: 900, width: 170, textAlign: 'right', fontVariantNumeric: 'tabular-nums'}}>
                {decimal(m.pct, 1)}%
              </div>
            </div>
          </Entrada>
        ))}
      </div>
    </Cena>
  );
};

/* 11. Linhas, comandos e arquivos */
export const Codigo: React.FC<{d: Dados}> = ({d}) => {
  const b = d.base;
  const itens = [
    {valor: b.linhas, rotulo: ['linha de código', 'linhas de código'], cor: ACENTO.ciano},
    {valor: b.comandos, rotulo: ['comando no terminal', 'comandos no terminal'], cor: ACENTO.lima},
    {valor: b.arquivos, rotulo: ['arquivo tocado', 'arquivos tocados'], cor: ACENTO.rosa},
  ].flatMap((it) => (it.valor === null || it.valor <= 0 ? [] : [{...it, valor: it.valor, rotulo: plural(it.valor, it.rotulo[0], it.rotulo[1])}]));
  return (
    <Cena acento={ACENTO.ciano} secundaria={ACENTO.lima} variante={1}>
      <Rotulo acento={ACENTO.ciano}>Mão na massa</Rotulo>
      <Titulo>O que saiu do papel</Titulo>
      <div style={{display: 'flex', flexDirection: 'column', gap: 64, marginTop: 90}}>
        {itens.map((it, i) => (
          <Entrada key={it.rotulo} atraso={8 + i * 8} de="esquerda">
            <div style={{borderLeft: `14px solid ${it.cor}`, paddingLeft: 36}}>
              <div style={{fontSize: 190, fontWeight: 900, letterSpacing: '-0.06em', lineHeight: 0.95, color: it.cor}}>
                <Contador valor={it.valor} atraso={10 + i * 8} duracao={40} />
              </div>
              <div style={{fontSize: 52, fontWeight: 900, letterSpacing: '-0.02em'}}>{it.rotulo}</div>
            </div>
          </Entrada>
        ))}
      </div>
    </Cena>
  );
};
