#!/usr/bin/env node
/**
 * Copia al cache los himnos del Himnario Evangélico Presbiteriano
 * que aparecen en las órdenes del culto y aún no están en hymnal-cache.json.
 */
import { readFile, writeFile, readdir } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const ordersDir = path.join(root, 'src/content/service-orders');
const cachePath = path.join(root, 'src/data/hymnal-cache.json');
const HYMNAL_URL = 'https://himnariop.web.app/himnos.json';
const HYMNAL_HOME = 'https://himnariop.web.app/#';
const HYMN_RE =
  /(?:Himno(?:\s+de\s+[A-Za-záéíóúüñÁÉÍÓÚÜÑ]+)?|Doxolog[ií]a)\s+No\.\s*(\d+)/gi;

function hymnNumbersInText(text) {
  const numbers = new Set();
  for (const match of text.matchAll(HYMN_RE)) {
    const n = Number(match[1]);
    if (Number.isFinite(n) && n > 0) numbers.add(n);
  }
  return numbers;
}

function toCachedHymn(raw) {
  const stanzas = (raw.versos || [])
    .filter((verso) => verso.lineas?.some((line) => String(line).trim()))
    .map((verso, i) => ({
      name: String(verso.nombre || i + 1).trim(),
      lines: (verso.lineas || []).map((line) => String(line).trim()).filter(Boolean),
    }));
  if (!raw.numero || !raw.titulo || !stanzas.length) return null;
  return {
    id: `hymn-${raw.numero}`,
    kind: 'hymn',
    number: raw.numero,
    title: `Himno ${raw.numero}`,
    subtitle: raw.titulo,
    intro: raw.intro?.trim() || undefined,
    authors: (raw.autores || []).map((a) => a.trim()).filter(Boolean),
    stanzas,
    source: 'Himnario Evangélico Presbiteriano',
    externalUrl: HYMNAL_HOME,
  };
}

const files = (await readdir(ordersDir)).filter((f) => f.endsWith('.md'));
const needed = new Set();
for (const file of files) {
  const text = await readFile(path.join(ordersDir, file), 'utf8');
  for (const n of hymnNumbersInText(text)) needed.add(n);
}

const args = process.argv.slice(2);
const syncAll = args.includes('--all') || args.includes('--full');
const extra = args.map(Number).filter((n) => n > 0);
for (const n of extra) needed.add(n);

let cache = {};
try {
  cache = JSON.parse(await readFile(cachePath, 'utf8'));
} catch {
  cache = {};
}

const missing = [...needed].filter((n) => !cache[`hymn-${n}`]?.stanzas?.length);
if (!syncAll && !missing.length) {
  console.log(`Cache al día. Himnos en órdenes: ${[...needed].sort((a, b) => a - b).join(', ')}`);
  process.exit(0);
}

if (!syncAll) console.log(`Faltan en cache: ${missing.sort((a, b) => a - b).join(', ')}`);
const response = await fetch(HYMNAL_URL);
if (!response.ok) {
  throw new Error(`No se pudo leer ${HYMNAL_URL} (${response.status})`);
}
const hymnal = await response.json();
const byNumber = new Map();
for (const hymn of hymnal) {
  if (hymn?.numero != null) byNumber.set(hymn.numero, hymn);
}

const added = [];
const notFound = [];
const targets = syncAll
  ? [...byNumber.keys()].sort((a, b) => a - b)
  : missing.sort((a, b) => a - b);
for (const n of targets) {
  const converted = toCachedHymn(byNumber.get(n) || {});
  if (!converted) {
    notFound.push(n);
    continue;
  }
  cache[`hymn-${n}`] = converted;
  added.push(`${n} ${converted.subtitle}`);
}

const ordered = Object.fromEntries(
  Object.entries(cache).sort((a, b) => Number(a[1].number) - Number(b[1].number)),
);
await writeFile(cachePath, `${JSON.stringify(ordered, null, 2)}\n`);
console.log(`${syncAll ? 'Himnario completo' : 'Añadidos'} (${added.length} himnos).`);
if (!syncAll) {
  for (const line of added) console.log(`  ${line}`);
}
if (notFound.length) console.warn(`No encontrados en el himnario: ${notFound.join(', ')}`);
