import React from 'react';
import {disponivel, type Dados, type Uso} from '../dados';
import {Cena, Elipse, Entrada, ListaTop, Rotulo, Titulo, type ItemTop} from '../componentes';
import {ACENTO, COR, decimal, inteiro, plural} from '../tema';

const usos = (lista: Uso[]): ItemTop[] =>
  lista.map((u) => ({nome: u.nome, valor: u.usos, detalhe: `${inteiro(u.usos)} ${plural(u.usos, 'uso', 'usos')}`}));

/* 4. Top 5 projetos */
export const Projetos: React.FC<{d: Dados}> = ({d}) => (
  <Cena acento={ACENTO.lima} secundaria={ACENTO.turquesa} variante={3}>
    <Rotulo acento={ACENTO.lima}>Top {d.top_projetos.length} projetos</Rotulo>
    <Titulo>Onde vocês mais trabalharam</Titulo>
    <div style={{marginTop: 80}}>
      <ListaTop
        acento={ACENTO.lima}
        itens={d.top_projetos.map((p) => ({
          nome: p.nome,
          valor: p.mensagens,
          detalhe: `${inteiro(p.mensagens)} msgs${p.horas !== null && p.horas > 0 ? ` · ${decimal(p.horas, 1)} h` : ''}`,
        }))}
      />
    </div>
  </Cena>
);

/* 7. Top 5 ferramentas */
export const Ferramentas: React.FC<{d: Dados}> = ({d}) => (
  <Cena acento={ACENTO.turquesa} secundaria={ACENTO.ceu} variante={0}>
    <Rotulo acento={ACENTO.turquesa}>Top {d.top_ferramentas.length} ferramentas</Rotulo>
    <Titulo>O que o {d.ia.nome} mais usou</Titulo>
    <div style={{marginTop: 80}}>
      <ListaTop acento={ACENTO.turquesa} itens={usos(d.top_ferramentas)} />
    </div>
  </Cena>
);

/* 8. Top skills e agentes */
export const SkillsAgentes: React.FC<{d: Dados}> = ({d}) => {
  const temSkills = disponivel.skills(d);
  const temAgentes = disponivel.agentes(d);
  const ambos = temSkills && temAgentes;
  return (
    <Cena acento={ACENTO.rosaClaro} secundaria={ACENTO.lavanda} variante={1}>
      <Rotulo acento={ACENTO.rosaClaro}>{ambos ? 'Skills e agentes' : temSkills ? 'Top skills' : 'Top agentes'}</Rotulo>
      <Titulo tamanho={ambos ? 84 : 96}>Sua equipe de apoio</Titulo>
      {temSkills ? (
        <div style={{marginTop: ambos ? 36 : 80}}>
          {ambos ? <Subtitulo atraso={10}>Skills</Subtitulo> : null}
          <ListaTop acento={ACENTO.rosaClaro} itens={usos(d.top_skills)} compacta={ambos} atrasoInicial={12} passo={6} />
        </div>
      ) : null}
      {temAgentes ? (
        <div style={{marginTop: ambos ? 36 : 80}}>
          {ambos ? <Subtitulo atraso={30}>Agentes</Subtitulo> : null}
          <ListaTop
            acento={ACENTO.lavanda}
            itens={usos(d.top_agentes)}
            compacta={ambos}
            atrasoInicial={ambos ? 34 : 12}
            passo={6}
          />
        </div>
      ) : null}
    </Cena>
  );
};

const Subtitulo: React.FC<{children: React.ReactNode; atraso: number}> = ({children, atraso}) => (
  <Entrada atraso={atraso}>
    <div style={{fontSize: 40, fontWeight: 900, color: COR.textoSub, marginBottom: 22, letterSpacing: '-0.01em'}}>{children}</div>
  </Entrada>
);

/* 10. Palavra do ano e bordão */
export const Palavras: React.FC<{d: Dados}> = ({d}) => {
  const [primeira, ...resto] = d.top_palavras;
  const b = d.base;
  return (
    <Cena acento={ACENTO.coral} secundaria={ACENTO.amarelo} variante={2}>
      <Rotulo acento={ACENTO.coral}>Palavra do ano</Rotulo>
      <Entrada atraso={6} de="escala" style={{marginTop: 40, transformOrigin: 'left center'}}>
        <Elipse style={{fontSize: primeira.palavra.length > 9 ? 150 : 220, fontWeight: 900, letterSpacing: '-0.05em', lineHeight: 1.25, paddingBottom: 10, color: ACENTO.coral}}>
          {primeira.palavra}
        </Elipse>
      </Entrada>
      <Entrada atraso={14}>
        <div style={{fontSize: 48, fontWeight: 700, color: COR.textoSub}}>
          <span style={{color: COR.texto}}>{inteiro(primeira.n)} vezes</span> nas suas mensagens
        </div>
      </Entrada>
      {resto.length > 0 ? (
        <div style={{marginTop: 56, display: 'flex', flexDirection: 'column', gap: 18}}>
          {resto.map((p, i) => (
            <Entrada key={p.palavra} atraso={22 + i * 6} de="esquerda">
              <div style={{display: 'flex', alignItems: 'baseline', gap: 28, fontSize: 52, fontWeight: 900}}>
                <span style={{color: ACENTO.coral, width: 56, fontVariantNumeric: 'tabular-nums'}}>{i + 2}</span>
                <Elipse style={{flex: 1}}>{p.palavra}</Elipse>
                <span style={{fontSize: 34, fontWeight: 700, color: COR.textoSub}}>{inteiro(p.n)}×</span>
              </div>
            </Entrada>
          ))}
        </div>
      ) : null}
      <div style={{flex: 1, maxHeight: 140}} />
      {b.bordao ? (
        <Entrada atraso={48} de="escala">
          <div style={{background: COR.elevado, borderRadius: 16, padding: '36px 44px', borderLeft: `14px solid ${ACENTO.coral}`}}>
            <div style={{fontSize: 34, fontWeight: 700, color: COR.textoSub}}>Seu bordão</div>
            <Elipse style={{fontSize: 84, fontWeight: 900, letterSpacing: '-0.03em', lineHeight: 1.15}}>“{b.bordao}”</Elipse>
            {b.bordao_n > 0 ? (
              <div style={{fontSize: 34, fontWeight: 700, color: COR.textoSub}}>{inteiro(b.bordao_n)} vezes</div>
            ) : null}
          </div>
        </Entrada>
      ) : null}
    </Cena>
  );
};
