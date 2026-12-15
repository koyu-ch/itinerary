import { mkdir, readFile, writeFile } from 'node:fs/promises';

const planner = await readFile(new URL('../docs/assets/planner.js', import.meta.url), 'utf8');
const wrapper = await readFile(new URL('./worker.mjs', import.meta.url), 'utf8');
const output = new URL('../dist/server/', import.meta.url);
await mkdir(output, { recursive: true });
await writeFile(
  new URL('./index.js', output),
  planner.replace('export default {', 'const planner = {') + '\n' +
  wrapper.replace("import planner from '../docs/assets/planner.js';", '')
);
