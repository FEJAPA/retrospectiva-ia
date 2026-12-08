import React from 'react';
import {interpolate, useCurrentFrame} from 'remotion';
import {disponivel, type Dados} from '../dados';
import {Cena, Elipse, Entrada, useMola} from '../componentes';
import {ACENTO, COR, DIAS_LONGOS, acentoIa, compactoTexto, inteiro, plural} from '../tema';

const clamp = {extrapolateLeft: 'clamp', extrapolateRight: 'clamp'} as const;

/** Arte geométrica própria do cartão (no lugar de capa/foto). */
const Arte: React.FC<{acento: string}> = ({acento}) => {
  const frame = useCurrentFrame();
  const giro = frame * 0.5;
  return (
    <div style={{position: 'relative', height: 300, borderRadius: 12, overflow: 'hidden', background: ACENTO.ultramar}}>
      <div style={{position: 'absolute', width: 420, height: 420, borderRadius: '50%', background: acento, left: -120, top: -170}} />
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
    {itens.map((t, i) => (
      <Entrada key={t + i} atraso={atraso + 3 + i * 3}>
        <div style={{display: 'flex', gap: 14, fontSize: 34, fontWeight: 700, lineHeight: 1.45}}>
          <span style={{color: COR.textoSub, width: 24, flexShrink: 0, fontVariantNumeric: 'tabular-nums'}}>{i + 1}</span>
          <Elipse style={{flex: 1}}>{t}</Elipse>
        </div>
      </Entrada>
    ))}
  </div>
);

const Destaque: React.FC<{rotulo: string; valor: string; atraso: number}> = ({rotulo, valor, atraso}) => (
  <Entrada atraso={atraso} style={{flex: 1, minWidth: 0}}>
    <div style={{fontSize: 30, fontWeight: 700, color: COR.textoSub}}>{rotulo}</div>
    <Elipse style={{fontSize: 56, fontWeight: 900, letterSpacing: '-0.03em', lineHeight: 1.15}}>{valor}</Elipse>
  </Entrada>
);

type Campo = {rotulo: string; valor: string};

const indiceMax = (v: number[]) => v.reduce((m, x, i) => (x > v[m] ? i : m), 0);

/** Até duas listas para as colunas do cartão, na ordem de preferência, só as que existem. */
const colunasResumo = (d: Dados): {titulo: string; itens: string[]}[] =>
  [
    disponivel.projetos(d) ? {titulo: 'Top projetos', itens: d.top_projetos.map((x) => x.nome)} : null,
    disponivel.ferramentas(d) ? {titulo: 'Top ferramentas', itens: d.top_ferramentas.map((x) => x.nome)} : null,
    disponivel.skills(d) ? {titulo: 'Top skills', itens: d.top_skills.map((x) => x.nome)} : null,
    disponivel.agentes(d) ? {titulo: 'Top agentes', itens: d.top_agentes.map((x) => x.nome)} : null,
    disponivel.modelos(d) ? {titulo: 'Top modelos', itens: d.modelos.slice(0, 5).map((x) => x.nome)} : null,
  ]
    .filter((x) => x !== null)
    .slice(0, 2);

/** Quatro destaques: dois números e dois textos; o que faltar é preenchido pelo próximo que existir. */
const destaquesResumo = (d: Dados): Campo[] => {
  const b = d.base;
  const numeros: Campo[] = [
    disponivel.horas(d) ? {rotulo: 'Horas', valor: inteiro(b.horas ?? 0)} : null,
    disponivel.tokens(d) ? {rotulo: 'Tokens', valor: compactoTexto(b.tokens_total ?? 0)} : null,
    b.mensagens > 0 ? {rotulo: 'Mensagens', valor: inteiro(b.mensagens)} : null,
    b.conversas > 0 ? {rotulo: 'Conversas', valor: inteiro(b.conversas)} : null,
    b.dias_ativos > 0 ? {rotulo: 'Dias ativos', valor: inteiro(b.dias_ativos)} : null,
  ].filter((x) => x !== null);
  const textos: Campo[] = [
    disponivel.modelos(d) ? {rotulo: 'Modelo favorito', valor: d.modelos[0].nome} : null,
    disponivel.palavras(d) ? {rotulo: 'Palavra do ano', valor: d.top_palavras[0].palavra} : null,
    disponivel.ritmo(d) && d.por_dia_semana.some((x) => x > 0)
      ? {rotulo: 'Dia favorito', valor: DIAS_LONGOS[indiceMax(d.por_dia_semana)]}
      : null,
  ].filter((x) => x !== null);
  const campos = [...numeros.slice(0, 2), ...textos.slice(0, 2)];
  const resto = [...numeros.slice(2), ...textos.slice(2)];
  while (campos.length < 4 && resto.length > 0) campos.push(resto.shift() as Campo);
  return campos;
};

/* 12. Resumo: summary card */
export const Resumo: React.FC<{d: Dados}> = ({d}) => {
  const p = useMola(0, 18);
  const cor = acentoIa(d.ia.id);
  const colunas = colunasResumo(d);
  const campos = destaquesResumo(d);
  const linhas = [campos.slice(0, 2), campos.slice(2, 4)].filter((l) => l.length > 0);
  return (
    <Cena acento={ACENTO.ultramar} secundaria={cor.principal} variante={3} justificar="center">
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
        <Arte acento={cor.principal} />
        <Entrada atraso={8}>
          <Elipse style={{fontSize: 72, fontWeight: 900, letterSpacing: '-0.04em', lineHeight: 1.05, marginTop: 34}}>
            {d.nome} · {d.ano}
          </Elipse>
          <div style={{fontSize: 34, fontWeight: 700, color: cor.principal, marginTop: 8}}>Retrospectiva {d.ia.nome}</div>
        </Entrada>
        {colunas.length > 0 ? (
          <div style={{display: 'flex', gap: 36, marginTop: 34}}>
            {colunas.map((c, i) => (
              <Coluna key={c.titulo} titulo={c.titulo} itens={c.itens} atraso={14 + i * 6} />
            ))}
          </div>
        ) : null}
        {colunas.length > 0 && linhas.length > 0 ? (
          <div style={{height: 2, background: 'rgba(255,255,255,0.1)', margin: '34px 0'}} />
        ) : null}
        {linhas.map((linha, i) => (
          <div key={i} style={{display: 'flex', gap: 36, marginTop: i === 0 ? (colunas.length > 0 ? 0 : 34) : 26}}>
            {linha.map((c, j) => (
              <Destaque key={c.rotulo} rotulo={c.rotulo} valor={c.valor} atraso={34 + (i * 2 + j) * 4} />
            ))}
          </div>
        ))}
      </div>
    </Cena>
  );
};

/* 13. Encerramento */
export const Encerramento: React.FC<{d: Dados}> = ({d}) => {
  const frame = useCurrentFrame();
  const cor = acentoIa(d.ia.id);
  const mensagens = d.base.mensagens;
  return (
    <Cena acento={cor.principal} secundaria={cor.secundaria} variante={0} justificar="center">
      <Entrada atraso={0}>
        <div style={{fontSize: 170, fontWeight: 900, letterSpacing: '-0.06em', lineHeight: 0.95}}>
          Até <span style={{color: cor.principal}}>{d.ano + 1}</span>,
        </div>
      </Entrada>
      <Entrada atraso={8}>
        <Elipse style={{fontSize: d.nome.length > 8 ? 120 : 170, fontWeight: 900, letterSpacing: '-0.06em', lineHeight: 1.1}}>{d.nome}.</Elipse>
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
          {mensagens > 0
            ? `Obrigado por ${inteiro(mensagens)} ${plural(mensagens, 'mensagem', 'mensagens')}.`
            : 'Obrigado por este ano.'}
        </div>
      </Entrada>
    </Cena>
  );
};
