// Exporta um PNG por cena (frame perto do fim de cada cena, com as animações assentadas)
// para out/stills/, usando o mesmo plano de cenas que a composição calcula.
import {bundle} from '@remotion/bundler';
import {renderStill, selectComposition} from '@remotion/renderer';
import {mkdirSync, readdirSync, rmSync} from 'node:fs';
import {dirname, join, resolve} from 'node:path';
import {fileURLToPath} from 'node:url';

const raiz = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const saida = join(raiz, 'out', 'stills');
mkdirSync(saida, {recursive: true});

const so = process.argv[2]; // opcional: id de uma cena
// Sem filtro, limpa os PNGs antigos: cenas puladas não deixam quadro velho para trás.
if (!so) for (const f of readdirSync(saida)) if (f.endsWith('.png')) rmSync(join(saida, f));

const serveUrl = await bundle({entryPoint: join(raiz, 'src', 'index.ts'), publicDir: join(raiz, 'public')});
const composition = await selectComposition({serveUrl, id: 'Retrospectiva', inputProps: {}});
const {plano, fonteDados, temAudio} = composition.props;
console.log(`dados: ${fonteDados} | áudio: ${temAudio ? 'sim' : 'não'} | ${composition.durationInFrames} frames`);

for (const c of plano) {
  if (so && so !== c.id) continue;
  const frame = c.from + c.durationInFrames - 12;
  const arquivo = join(saida, `${String(c.numero).padStart(2, '0')}-${c.id}.png`);
  await renderStill({composition, serveUrl, frame, output: arquivo, inputProps: {}, imageFormat: 'png'});
  console.log(`${c.numero}. ${c.titulo}: frames ${c.from}-${c.from + c.durationInFrames - 1} (${c.durationInFrames / 30}s) -> ${arquivo}`);
}
