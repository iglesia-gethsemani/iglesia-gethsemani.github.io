#!/usr/bin/env node
/**
 * Servidor local de letras para OBS.
 * Overlay: http://127.0.0.1:8099/overlay
 * Control: http://127.0.0.1:8099/control
 */
import { createServer } from 'node:http';
import { createReadStream, existsSync } from 'node:fs';
import { mkdir, readFile, readdir, writeFile, stat } from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import {
  BIBLE_BOOKS,
  biblePassageApiUrl,
  cleanVerseText,
  hymnTitleSlide,
  pairStanzaLines,
  parseBibleReference,
  parseHymnNumber,
  parseOrderElements,
  passageId,
  songSections,
  splitVerse,
} from './lib.mjs';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../..');
const ordersDir = path.join(root, 'src/content/service-orders');
const cachePath = path.join(root, 'src/data/hymnal-cache.json');
const lyricsDir = path.dirname(fileURLToPath(import.meta.url));
const localCachePath = path.join(lyricsDir, 'hymnal-cache.json');
const durableCachePath = path.join(
  os.homedir(),
  'Library/Application Support/gethsemani-lyrics/hymnal-cache.json',
);
const HYMNAL_URL = 'https://himnariop.web.app/himnos.json';
const HYMNAL_HOME = 'https://himnariop.web.app/#';
const bibleCachePath = path.join(root, 'src/data/bible-cache.json');
const publicDir = path.join(path.dirname(fileURLToPath(import.meta.url)), 'public');
const bannerPath = path.join(path.dirname(fileURLToPath(import.meta.url)), 'banner.json');
const lastServicePath = path.join(path.dirname(fileURLToPath(import.meta.url)), 'last-service.json');
const songsPath = path.join(path.dirname(fileURLToPath(import.meta.url)), 'songs.json');
const PORT = Number(process.env.LYRICS_PORT || 8099);
const HOST = process.env.LYRICS_HOST || '0.0.0.0';
const HYMN_RE =
  /(?:Himno(?:\s+de\s+[A-Za-záéíóúüñÁÉÍÓÚÜÑ]+)?|Doxolog[ií]a)\s+No\.\s*(\d+)/gi;

const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.svg': 'image/svg+xml',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.webp': 'image/webp',
};
const LOGO_FILE = '/Users/josue/Documents/Gethsemani/Logo.png';
const MONTHS_ES = [
  'enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio',
  'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre',
];

let cache = {};
let bibleCache = {};
let praiseSongs = [];
let bibleDirty = false;
let hymnalDirty = false;
let hymnalIndex = null;
let state = emptyState();
const clients = new Set();

function emptyState() {
  return {
    service: null,
    services: [],
    songs: [],
    songIndex: 0,
    slideIndex: 0,
    previewSongIndex: 0,
    previewSlideIndex: 0,
    blank: true,
    countdown: { running: false, endsAt: 0, durationMs: 120000, remainingMs: 120000 },
    updatedAt: new Date().toISOString(),
  };
}

function formatServiceDate(iso) {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return '';
  return `${d.getDate()} de ${MONTHS_ES[d.getMonth()]} de ${d.getFullYear()}`;
}

function directorFrom(elements) {
  const el = (elements || []).find(
    (e) => /direcci[oó]n/i.test(e.label || '') || /^dirige/i.test(e.title || ''),
  );
  return (el?.title || el?.detail || '').trim();
}

async function loadBannerOverrides() {
  try {
    return JSON.parse(await readFile(bannerPath, 'utf8'));
  } catch {
    return {};
  }
}

async function saveBannerOverrides(data) {
  await writeFile(bannerPath, JSON.stringify(data, null, 2));
}

function bannerSource(service, overrides) {
  if (!service || !overrides) return null;
  const slug = String(service.slug || '').trim();
  const table = overrides.services && typeof overrides.services === 'object' ? overrides.services : null;
  if (table && slug && table[slug]) return table[slug];
  const overrideSlug = String(overrides.slug || '').trim();
  if (overrideSlug && slug && overrideSlug !== slug) return null;
  return overrides;
}

function applyBannerOverrides(service, overrides) {
  const source = bannerSource(service, overrides);
  if (!source) return service;
  for (const key of [
    'director', 'preacher', 'sermonTitle', 'sermonPassage',
    'waitingKicker', 'waitingTitle', 'waitingSub', 'title', 'dateLabel', 'announcementsText',
  ]) {
    if (source[key] == null) continue;
    const value = String(source[key]);
    if (key === 'announcementsText') {
      service[key] = value;
      continue;
    }
    if (value.trim() !== '') service[key] = value.trim();
  }
  return service;
}

function mergeBannerSave(prev, saved, slug) {
  const services = { ...(prev.services || {}) };
  if (slug) services[slug] = { ...(services[slug] || {}), ...saved, slug };
  const keepTop = !prev.slug || prev.slug === slug;
  return {
    ...prev,
    ...(keepTop ? saved : {}),
    slug: prev.slug || slug,
    services,
  };
}

function parseAnnouncementMarkdown(raw) {
  const items = [];
  const itemBlocks = raw.split(/\n\s*-\s+title:/).slice(1);
  for (const block of itemBlocks) {
    const title = block.split('\n')[0].trim().replace(/^['"]|['"]$/g, '');
    const when = (block.match(/\n\s*when:\s*(.+)/) || [])[1]?.trim();
    const detail = (block.match(/\n\s*detail:\s*(.+)/) || [])[1]?.trim();
    const line = [title, when, detail].filter(Boolean).join(' — ');
    if (line) items.push(line);
  }
  const family = (raw.match(/\n\s*family:\s*(.+)/) || [])[1]?.trim();
  if (family) items.push(`Las flores son ofrecidas por ${family}`);
  const people = [...raw.matchAll(/\n\s*-\s+day:\s*(\d+)\s*\n\s*name:\s*(.+)/g)];
  if (people.length) {
    const month = (raw.match(/\n\s*month:\s*(.+)/) || [])[1]?.trim() || '';
    items.push(
      `Cumpleaños de ${month}: ${people.map((m) => `${m[1]} ${m[2].trim()}`).join(', ')}`,
    );
  }
  const prayerBlock = raw.split(/prayerRequests:\s*\n/)[1] || '';
  const prayers = [...prayerBlock.matchAll(/^\s*-\s+(.+)$/gm)].map((m) => m[1].trim()).filter(Boolean);
  if (prayers.length) items.push(`Oremos ${prayers.join('; ')}`);
  return items;
}

async function loadAnnouncements(dateIso) {
  const day = String(dateIso || '').slice(0, 10);
  if (!/^\d{4}-\d{2}-\d{2}$/.test(day)) return [];
  try {
    const raw = await readFile(path.join(root, 'src/content/announcements', `${day}.md`), 'utf8');
    return parseAnnouncementMarkdown(raw);
  } catch {
    return [];
  }
}

function parseAnnouncementText(text) {
  return String(text || '')
    .split(/\n+/)
    .map((x) => x.trim())
    .filter(Boolean);
}

function announcementList(service) {
  if (!service) return [];
  if (typeof service.announcementsText === 'string') {
    return parseAnnouncementText(service.announcementsText);
  }
  if (Array.isArray(service.announcements) && service.announcements.length) {
    return service.announcements.map((x) => String(x).trim()).filter(Boolean);
  }
  return [];
}

function buildTicker(service) {
  if (!service) return 'El culto comenzará en breve';
  const title = service.waitingTitle && service.waitingTitle !== 'El culto aún no comienza'
    ? service.waitingTitle
    : 'El culto comenzará en breve';
  const parts = [
    title,
    service.director && `Dirige: ${service.director}`,
    service.preacher && `Predica: ${service.preacher}`,
    (service.sermonTitle || service.sermonPassage)
      && `Tema: ${[service.sermonTitle, service.sermonPassage].filter(Boolean).join(' · ')}`,
    ...announcementList(service),
  ].filter(Boolean);
  return parts.join('    ·    ');
}

function refreshTicker() {
  if (!state.service) return;
  if (state.service.waitingTitle === 'El culto aún no comienza' || !state.service.waitingTitle) {
    state.service.waitingTitle = 'El culto comenzará en breve';
  }
  state.service.ticker = buildTicker(state.service);
}

function hymnNumbersInText(text) {
  const numbers = [];
  const seen = new Set();
  for (const match of text.matchAll(HYMN_RE)) {
    const n = Number(match[1]);
    if (!Number.isFinite(n) || n <= 0 || seen.has(n)) continue;
    seen.add(n);
    numbers.push(n);
  }
  return numbers;
}

function parseFrontmatter(raw) {
  const match = raw.match(/^---\n([\s\S]*?)\n---\n?([\s\S]*)$/);
  if (!match) return { data: {}, body: raw };
  const data = {};
  for (const line of match[1].split('\n')) {
    if (/^\s/.test(line) || line.startsWith('-')) continue;
    const idx = line.indexOf(':');
    if (idx === -1) continue;
    const key = line.slice(0, idx).trim();
    if (!key || key in data) continue;
    let value = line.slice(idx + 1).trim();
    if (
      (value.startsWith('"') && value.endsWith('"')) ||
      (value.startsWith("'") && value.endsWith("'"))
    ) {
      value = value.slice(1, -1);
    }
    data[key] = value;
  }
  return { data, body: raw };
}

function toSong(hymn) {
  const lyrics = pairStanzaLines(hymn.stanzas || []);
  const slides = [hymnTitleSlide(hymn), ...(lyrics.length ? lyrics : [{ label: '', stanza: '', kind: 'lyric', lines: ['(sin letra)'] }])];
  return {
    id: hymn.id,
    kind: 'hymn',
    number: hymn.number,
    title: hymn.title || `Himno ${hymn.number}`,
    subtitle: hymn.subtitle || '',
    authors: hymn.authors || [],
    slides,
    sections: songSections(slides),
  };
}

function songKey(text) {
  return String(text || '')
    .normalize('NFD')
    .replace(/\p{M}/gu, '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, ' ')
    .trim();
}

/** Cantos del renglón de alabanzas, separados por «·» en el detalle. */
function praiseTitles(el) {
  if (!/alabanza/i.test(el.title || '') || !el.detail) return [];
  return el.detail.split('·').map((name) => name.trim()).filter(Boolean);
}

function toPraiseSong(song) {
  const lyrics = pairStanzaLines(song.stanzas || []);
  const slides = [
    { label: 'Título', stanza: 'Título', kind: 'title', lines: [song.title, 'Alabanza'] },
    ...(lyrics.length ? lyrics : [{ label: '', stanza: '', kind: 'lyric', lines: ['(sin letra)'] }]),
  ];
  return {
    id: song.id,
    kind: 'song',
    title: song.title,
    subtitle: 'Alabanza',
    authors: [],
    slides,
    sections: songSections(slides),
  };
}

function toReading(passage) {
  const slides = [];
  const bookChapter = String(passage.title || '').replace(/:\d+(?:\s*-\s*\d+)?$/, '');
  for (const verse of passage.verses || []) {
    const parts = splitVerse(verse.text);
    parts.forEach((text, i) => {
      slides.push({
        label: `${bookChapter}:${verse.number}${parts.length > 1 && i ? ' (cont.)' : ''}`,
        stanza: `${bookChapter}:${verse.number}`,
        lines: [text],
        kind: 'verse',
        verse: verse.number,
      });
    });
  }
  const ready = slides.length
    ? slides
    : [{ label: passage.title, stanza: passage.title, lines: ['(sin texto)'], kind: 'verse' }];
  return {
    id: passage.id,
    kind: 'scripture',
    title: passage.title,
    subtitle: passage.subtitle || 'Reina-Valera 1960',
    slides: ready,
    sections: songSections(ready),
  };
}

function isRealRv1960(passage) {
  return passage?.provider === 'bolls' && Boolean(passage?.verses?.length);
}

async function fetchPassage(ref) {
  const id = passageId(ref);
  const cached = bibleCache[id];
  if (isRealRv1960(cached)) return cached;

  const url = biblePassageApiUrl(ref);
  if (!url) throw new Error(`libro desconocido: ${ref.bookSlug}`);
  const response = await fetch(url, {
    headers: { Accept: 'application/json' },
    signal: AbortSignal.timeout(8000),
  });
  if (!response.ok) throw new Error(`HTTP ${response.status}`);
  const rows = await response.json();
  if (!Array.isArray(rows) || !rows.length) throw new Error('sin versículos');

  let verses = rows.map((row) => ({
    number: Number(row.verse),
    text: cleanVerseText(row.text),
  })).filter((v) => v.number > 0 && v.text);

  if (ref.verseStart != null) {
    const end = ref.verseEnd ?? ref.verseStart;
    verses = verses.filter((v) => v.number >= ref.verseStart && v.number <= end);
  }
  if (!verses.length) throw new Error('rango vacío');

  const passage = {
    id,
    kind: 'scripture',
    title: ref.reference,
    subtitle: 'Reina-Valera 1960',
    verses,
    source: 'RV1960',
    provider: 'bolls',
  };
  bibleCache[id] = passage;
  bibleDirty = true;
  return passage;
}

function todayStamp() {
  const now = new Date();
  const y = now.getFullYear();
  const m = String(now.getMonth() + 1).padStart(2, '0');
  const d = String(now.getDate()).padStart(2, '0');
  return `${y}-${m}-${d}`;
}

function isMainService(order) {
  const hour = new Date(order.ts).getHours();
  return hour === 12 || hour === 17 || hour === 18 || /culto-12|culto-vespertino|navidad|especial/i.test(order.slug || order.file || '');
}

function pickOrder(orders) {
  if (!orders.length) return null;
  const now = Date.now();
  const withTs = orders.map((o) => ({ ...o, ts: Date.parse(o.date) || 0 })).filter((o) => o.ts);
  const grace = 15 * 60 * 1000;
  const windowMs = 2.5 * 60 * 60 * 1000;
  const stillOn = (o) => now < o.ts + windowMs;
  const mainToday = withTs.filter((o) => isMainService(o) && stillOn(o)).sort((a, b) => a.ts - b.ts);
  if (mainToday.length) {
    const live = mainToday.filter((o) => o.ts <= now + grace);
    return (live.length ? live.at(-1) : mainToday[0]);
  }
  const happening = withTs.filter((o) => o.ts <= now + grace && stillOn(o));
  if (happening.length) {
    happening.sort((a, b) => a.ts - b.ts);
    return happening.at(-1);
  }
  const upcoming = withTs.filter((o) => o.ts > now).sort((a, b) => a.ts - b.ts);
  if (upcoming[0]) return upcoming[0];
  const pastMain = withTs.filter(isMainService).sort((a, b) => a.ts - b.ts);
  return pastMain.at(-1) || orders.at(-1);
}

function timeLabel(order) {
  if (order?.time) return String(order.time);
  const ts = Date.parse(order?.date || '');
  if (!Number.isFinite(ts)) return '';
  const d = new Date(ts);
  return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`;
}

function shortServiceName(order) {
  const title = String(order?.title || '');
  const slug = String(order?.slug || order?.file || '');
  if (/escuela/i.test(title) || /escuela/i.test(slug)) return 'Escuela bíblica';
  if (/vespertino/i.test(title) || /vespertino/i.test(slug)) return 'Culto vespertino';
  if (/navidad|especial/i.test(title) || /navidad|especial/i.test(slug)) return title || 'Culto especial';
  if (/solemne|adoraci[oó]n/i.test(title) || /culto-12/i.test(slug)) return 'Culto de adoración';
  return title || slug;
}

function serviceLabel(order) {
  const time = timeLabel(order);
  const name = shortServiceName(order);
  return time ? `${time} · ${name}` : name;
}

async function readLastService() {
  try {
    return JSON.parse(await readFile(lastServicePath, 'utf8'));
  } catch {
    return null;
  }
}

async function writeLastService(slug) {
  if (!slug) return;
  await writeFile(lastServicePath, JSON.stringify({ slug, day: todayStamp() }, null, 2));
}

async function listOrders() {
  const files = (await readdir(ordersDir)).filter((f) => f.endsWith('.md')).sort();
  const orders = [];
  for (const file of files) {
    if (/plantilla/i.test(file)) continue;
    const raw = await readFile(path.join(ordersDir, file), 'utf8');
    const { data, body } = parseFrontmatter(raw);
    if (String(data.published) === 'false') continue;
    const date = String(data.date || file.slice(0, 10));
    const elements = parseOrderElements(raw);
    orders.push({
      file,
      date,
      time: data.time || '',
      title: data.title || file,
      slug: data.slug || file.replace(/\.md$/, ''),
      preacher: data.preacher || '',
      sermonTitle: data.sermonTitle || '',
      sermonPassage: data.sermonPassage || '',
      director: directorFrom(elements),
      numbers: hymnNumbersInText(body),
      elements,
    });
  }
  return orders;
}

function compactServices(orders) {
  return [...orders]
    .sort((a, b) => String(a.date).localeCompare(String(b.date)))
    .map((o) => ({
      slug: o.slug,
      file: o.file,
      title: o.title,
      date: o.date,
      time: timeLabel(o),
      label: serviceLabel(o),
    }));
}

async function readHymnMap(file) {
  try {
    const data = JSON.parse(await readFile(file, 'utf8'));
    return data && typeof data === 'object' && !Array.isArray(data) ? data : {};
  } catch {
    return {};
  }
}

function mergeHymnMaps(maps) {
  const out = {};
  for (const map of maps) {
    for (const [id, hymn] of Object.entries(map)) {
      const incoming = hymn?.stanzas?.length || 0;
      if (!incoming) continue;
      const current = out[id]?.stanzas?.length || 0;
      if (incoming >= current) out[id] = hymn;
    }
  }
  return out;
}

async function loadCache() {
  cache = mergeHymnMaps([
    await readHymnMap(durableCachePath),
    await readHymnMap(localCachePath),
    await readHymnMap(cachePath),
  ]);
  try {
    bibleCache = JSON.parse(await readFile(bibleCachePath, 'utf8'));
  } catch {
    bibleCache = {};
  }
  try {
    praiseSongs = JSON.parse(await readFile(songsPath, 'utf8'));
  } catch {
    praiseSongs = [];
  }
}

async function saveBibleCache() {
  if (!bibleDirty) return;
  const ordered = Object.fromEntries(Object.entries(bibleCache).sort(([a], [b]) => a.localeCompare(b)));
  await writeFile(bibleCachePath, `${JSON.stringify(ordered, null, 2)}\n`);
  bibleDirty = false;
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

async function saveHymnalCache() {
  if (!hymnalDirty) return;
  const ordered = Object.fromEntries(
    Object.entries(cache).sort((a, b) => Number(a[1].number) - Number(b[1].number)),
  );
  const json = `${JSON.stringify(ordered, null, 2)}\n`;
  await mkdir(path.dirname(durableCachePath), { recursive: true });
  await writeFile(durableCachePath, json);
  await writeFile(localCachePath, json);
  hymnalDirty = false;
}

async function ensureFullHymnal() {
  try {
    const index = await loadHymnalIndex();
    let added = 0;
    for (const [number, raw] of index) {
      const id = `hymn-${number}`;
      if (cache[id]?.stanzas?.length) continue;
      const converted = toCachedHymn(raw);
      if (!converted) continue;
      cache[id] = converted;
      added += 1;
    }
    if (added || !existsSync(durableCachePath)) {
      hymnalDirty = true;
      await saveHymnalCache();
    }
    console.log(`Himnario: ${Object.keys(cache).length} himnos listos (${added} nuevos).`);
  } catch (error) {
    console.error(`No se pudo completar el himnario: ${error.message}`);
  }
}

async function loadHymnalIndex() {
  if (hymnalIndex) return hymnalIndex;
  const response = await fetch(HYMNAL_URL);
  if (!response.ok) throw new Error(`Himnario ${response.status}`);
  const hymnal = await response.json();
  hymnalIndex = new Map();
  for (const hymn of hymnal) {
    if (hymn?.numero != null) hymnalIndex.set(hymn.numero, hymn);
  }
  return hymnalIndex;
}

async function ensureHymn(number) {
  const id = `hymn-${number}`;
  if (cache[id]?.stanzas?.length) return cache[id];
  try {
    const index = await loadHymnalIndex();
    const converted = toCachedHymn(index.get(number) || {});
    if (!converted) return cache[id] || null;
    cache[id] = converted;
    hymnalDirty = true;
    await saveHymnalCache();
    return converted;
  } catch {
    return cache[id] || null;
  }
}

async function loadService(preferredDate) {
  const orders = await listOrders();
  const services = compactServices(orders);
  let upcoming = null;
  if (preferredDate) {
    upcoming = orders.find((o) =>
      o.date.startsWith(preferredDate) ||
      o.slug === preferredDate ||
      o.file === preferredDate ||
      o.file.replace(/\.md$/, '') === preferredDate
    ) || null;
    if (upcoming) await writeLastService(upcoming.slug);
  } else {
    const last = await readLastService();
    if (last?.day === todayStamp() && last.slug) {
      upcoming = orders.find((o) => o.slug === last.slug || o.file === last.slug) || null;
    }
  }
  if (!upcoming) upcoming = pickOrder(orders);
  if (!upcoming) {
    state = emptyState();
    state.services = services;
    return;
  }
  const songs = [];
  const seen = new Set();
  for (const el of upcoming.elements) {
    const praise = praiseTitles(el);
    if (praise.length) {
      for (const name of praise) {
        const song = praiseSongs.find((s) => songKey(s.title) === songKey(name));
        const id = song?.id || `song-${songKey(name).replace(/ /g, '-')}`;
        if (seen.has(id)) continue;
        seen.add(id);
        songs.push(
          song
            ? toPraiseSong(song)
            : {
                id,
                kind: 'song',
                title: name,
                subtitle: 'Falta la letra en scripts/lyrics/songs.json',
                slides: [{ label: '', stanza: '', kind: 'lyric', lines: ['Letra no disponible'] }],
                sections: [],
              },
        );
      }
      continue;
    }
    const hymnNo = parseHymnNumber(el.title);
    if (hymnNo) {
      const id = `hymn-${hymnNo}`;
      if (seen.has(id)) continue;
      seen.add(id);
      const hymn = await ensureHymn(hymnNo);
      songs.push(
        hymn?.stanzas?.length
          ? toSong(hymn)
          : {
              id,
              kind: 'hymn',
              number: hymnNo,
              title: `Himno ${hymnNo}`,
              subtitle: 'Letra no encontrada en el himnario',
              slides: [{ label: '', stanza: '', kind: 'lyric', lines: ['Letra no disponible'] }],
            sections: [],
            },
      );
      continue;
    }
    const ref = parseBibleReference(el.detail) || parseBibleReference(el.title);
    if (!ref) continue;
    const id = passageId(ref);
    if (seen.has(id)) continue;
    seen.add(id);
    try {
      const passage = await fetchPassage(ref);
      songs.push(toReading(passage));
    } catch {
      songs.push({
        id,
        kind: 'scripture',
        title: ref.reference,
        subtitle: 'No se pudo cargar RV1960',
        slides: [{ label: ref.reference, stanza: ref.reference, lines: ['Texto no disponible'], kind: 'verse' }],
        sections: [],
      });
    }
  }
  await saveBibleCache();
  const countdown = state.countdown || { running: false, endsAt: 0, durationMs: 120000, remainingMs: 120000 };
  const overrides = await loadBannerOverrides();
  state = {
    services,
    service: applyBannerOverrides({
      title: upcoming.title,
      date: upcoming.date,
      dateLabel: formatServiceDate(upcoming.date),
      slug: upcoming.slug,
      file: upcoming.file,
      time: timeLabel(upcoming),
      label: serviceLabel(upcoming),
      preacher: upcoming.preacher,
      sermonTitle: upcoming.sermonTitle,
      sermonPassage: upcoming.sermonPassage,
      director: upcoming.director,
      waitingKicker: 'Iglesia Presbiteriana Reformada Gethsemaní',
      waitingTitle: 'El culto comenzará en breve',
      waitingSub: '',
      announcements: await loadAnnouncements(upcoming.date),
    }, overrides),
    songs,
    songIndex: 0,
    slideIndex: 0,
    previewSongIndex: 0,
    previewSlideIndex: 0,
    blank: true,
    countdown,
    updatedAt: new Date().toISOString(),
  };
  if (typeof state.service.announcementsText === 'string') {
    state.service.announcements = announcementList(state.service);
  }
  refreshTicker();
}

function currentSong() {
  return state.songs[state.songIndex] || null;
}

function previewSong() {
  return state.songs[state.previewSongIndex] || null;
}

function publicState() {
  const song = currentSong();
  const slide = song?.slides[state.slideIndex] || null;
  const preview = previewSong();
  const previewSlide = preview?.slides[state.previewSlideIndex] || null;
  return {
    ...state,
    song,
    slide,
    previewSong: preview,
    previewSlide,
    songCount: state.songs.length,
    slideCount: song?.slides.length || 0,
    previewSlideCount: preview?.slides.length || 0,
    countdown: publicCountdown(),
    liveMatchesPreview:
      state.songIndex === state.previewSongIndex &&
      state.slideIndex === state.previewSlideIndex &&
      !state.blank,
  };
}

const liveFlagPath = '/tmp/gethsemani-lyrics-live';

function writeLiveFlag() {
  writeFile(liveFlagPath, state.blank ? '0\n' : '1\n').catch(() => {});
}

function broadcast() {
  state.updatedAt = new Date().toISOString();
  writeLiveFlag();
  const payload = `data: ${JSON.stringify(publicState())}\n\n`;
  for (const res of [...clients]) {
    try {
      res.write(payload);
    } catch {
      clients.delete(res);
    }
  }
}

setInterval(() => {
  for (const res of [...clients]) {
    try {
      res.write(': ping\n\n');
    } catch {
      clients.delete(res);
    }
  }
}, 2000);

function clampIndex(value, max) {
  if (max <= 0) return 0;
  return Math.max(0, Math.min(value, max - 1));
}

function clamp() {
  if (!state.songs.length) {
    state.songIndex = 0;
    state.slideIndex = 0;
    state.previewSongIndex = 0;
    state.previewSlideIndex = 0;
    return;
  }
  state.songIndex = clampIndex(state.songIndex, state.songs.length);
  state.previewSongIndex = clampIndex(state.previewSongIndex, state.songs.length);
  state.slideIndex = clampIndex(state.slideIndex, currentSong()?.slides.length || 0);
  state.previewSlideIndex = clampIndex(state.previewSlideIndex, previewSong()?.slides.length || 0);
}

function minutesToMs(value, fallback = 120000) {
  const n = Number(value);
  if (!Number.isFinite(n) || n <= 0) return fallback;
  return Math.round(Math.min(30, Math.max(0.25, n)) * 60000);
}

function publicCountdown() {
  const cd = state.countdown || { running: false, durationMs: 120000, remainingMs: 120000, endsAt: 0 };
  let remainingMs = Number(cd.remainingMs);
  if (!Number.isFinite(remainingMs)) remainingMs = cd.durationMs || 120000;
  if (cd.running && cd.endsAt) {
    remainingMs = Math.max(0, cd.endsAt - Date.now());
    if (remainingMs <= 0) {
      state.countdown = { ...cd, running: false, remainingMs: 0, endsAt: 0 };
      remainingMs = 0;
    }
  }
  const running = Boolean(cd.running) && remainingMs > 0;
  return {
    running,
    durationMs: cd.durationMs || 120000,
    remainingMs,
    endsAt: running ? cd.endsAt : 0,
    minutes: Math.max(1, Math.round((cd.durationMs || 120000) / 60000)),
  };
}

function startCountdown(opts = {}) {
  const current = publicCountdown();
  let durationMs = current.durationMs;
  if (opts.minutes != null && opts.minutes !== '') durationMs = minutesToMs(opts.minutes, durationMs);
  else if (opts.durationMs != null) durationMs = minutesToMs(Number(opts.durationMs) / 60000, durationMs);
  const reset = Boolean(opts.reset);
  const remainingMs = reset || !current.remainingMs ? durationMs : current.remainingMs;
  state.countdown = {
    running: true,
    durationMs,
    remainingMs,
    endsAt: Date.now() + remainingMs,
  };
}

function stopCountdown() {
  const current = publicCountdown();
  state.countdown = {
    running: false,
    durationMs: current.durationMs,
    remainingMs: current.remainingMs,
    endsAt: 0,
  };
}

function resetCountdown(opts = {}) {
  const current = publicCountdown();
  const durationMs = opts.minutes != null && opts.minutes !== ''
    ? minutesToMs(opts.minutes, current.durationMs)
    : current.durationMs;
  state.countdown = {
    running: false,
    durationMs,
    remainingMs: durationMs,
    endsAt: 0,
  };
}

function goLiveFromPreview() {
  state.songIndex = state.previewSongIndex;
  state.slideIndex = state.previewSlideIndex;
  state.blank = false;
}

function toggleOutput() {
  if (state.blank) goLiveFromPreview();
  else state.blank = true;
}

function stepPreview(dir) {
  const song = previewSong();
  if (!song?.slides?.length) return;
  const liveSynced =
    !state.blank &&
    state.songIndex === state.previewSongIndex &&
    state.slideIndex === state.previewSlideIndex;
  if (dir > 0) {
    if (state.previewSlideIndex + 1 < song.slides.length) {
      state.previewSlideIndex += 1;
    }
  } else if (state.previewSlideIndex > 0) {
    state.previewSlideIndex -= 1;
  }
  if (liveSynced) {
    state.songIndex = state.previewSongIndex;
    state.slideIndex = state.previewSlideIndex;
  }
}

function ensureSong(song) {
  const idx = state.songs.findIndex((item) => item.id === song.id);
  if (idx >= 0) return idx;
  state.songs.push(song);
  return state.songs.length - 1;
}

function setPreview(songIndex, slideIndex = 0) {
  state.previewSongIndex = songIndex;
  state.previewSlideIndex = slideIndex;
  if (!state.blank) {
    state.songIndex = songIndex;
    state.slideIndex = slideIndex;
  }
}

function hymnCatalog() {
  return Object.values(cache)
    .filter((h) => h?.kind === 'hymn' && h.number)
    .map((h) => ({
      number: h.number,
      title: h.title || `Himno ${h.number}`,
      subtitle: h.subtitle || '',
      authors: h.authors || [],
    }))
    .sort((a, b) => a.number - b.number);
}

async function readBody(req) {
  const chunks = [];
  for await (const chunk of req) chunks.push(chunk);
  const raw = Buffer.concat(chunks).toString('utf8').trim();
  if (!raw) return {};
  try {
    return JSON.parse(raw);
  } catch {
    return Object.fromEntries(new URLSearchParams(raw));
  }
}

function nextSlide() {
  stepPreview(1);
}

function prevSlide() {
  stepPreview(-1);
}

let wrapHtml = false;

function json(res, code, body) {
  if (wrapHtml) {
    res.writeHead(code, {
      'Content-Type': 'text/html; charset=utf-8',
      'Cache-Control': 'no-store',
      Connection: 'close',
    });
    res.end(`<!doctype html><meta charset="utf-8"><pre id="d">${esc(JSON.stringify(body))}</pre>`);
    return;
  }
  res.writeHead(code, {
    'Content-Type': 'application/json; charset=utf-8',
    'Cache-Control': 'no-store',
    Connection: 'close',
    'Access-Control-Allow-Origin': '*',
  });
  res.end(JSON.stringify(body));
}

async function handleApi(req, res, url) {
  wrapHtml = url.searchParams.get('wrap') === '1';
  const method = req.method || 'GET';
  if (method === 'OPTIONS') {
    res.writeHead(204, {
      'Access-Control-Allow-Origin': '*',
      'Access-Control-Allow-Methods': 'GET,POST,OPTIONS',
      'Access-Control-Allow-Headers': 'Content-Type',
    });
    res.end();
    return;
  }

  if (url.pathname === '/api/state' && method === 'GET') {
    json(res, 200, publicState());
    return;
  }

  if (url.pathname === '/api/hymns' && method === 'GET') {
    const q = (url.searchParams.get('q') || '').trim().toLowerCase();
    let hymns = hymnCatalog();
    if (q) {
      hymns = hymns.filter((h) =>
        String(h.number).includes(q) ||
        h.title.toLowerCase().includes(q) ||
        h.subtitle.toLowerCase().includes(q) ||
        (h.authors || []).join(' ').toLowerCase().includes(q),
      );
    }
    json(res, 200, { hymns, total: hymnCatalog().length });
    return;
  }

  if (url.pathname === '/api/books' && method === 'GET') {
    json(res, 200, { books: BIBLE_BOOKS, version: 'RV1960' });
    return;
  }

  if (url.pathname === '/api/chapter' && method === 'GET') {
    const bookSlug = url.searchParams.get('book') || url.searchParams.get('bookSlug');
    const chapter = Number(url.searchParams.get('chapter'));
    const book = BIBLE_BOOKS.find((b) => b.slug === bookSlug || String(b.id) === String(bookSlug));
    if (!book || !Number.isFinite(chapter) || chapter < 1) {
      json(res, 400, { error: 'libro o capítulo' });
      return;
    }
    try {
      const passage = await fetchPassage({
        reference: `${book.name} ${chapter}`,
        bookSlug: book.slug,
        chapter,
      });
      json(res, 200, {
        book,
        chapter,
        verses: passage.verses,
      });
    } catch (error) {
      json(res, 502, { error: String(error.message || error) });
    }
    return;
  }

  if (url.pathname === '/api/countdown' && method === 'GET') {
    json(res, 200, publicCountdown());
    return;
  }

  if (url.pathname === '/api/countdown/start') {
    const body = method === 'POST' ? await readBody(req) : {};
    startCountdown({
      minutes: body.minutes ?? url.searchParams.get('minutes'),
      durationMs: body.durationMs ?? url.searchParams.get('ms'),
      reset: body.reset === true || body.reset === '1' || url.searchParams.get('reset') === '1',
    });
    broadcast();
    json(res, 200, publicState());
    return;
  }
  if (url.pathname === '/api/countdown/stop') {
    if (method === 'POST') await readBody(req);
    stopCountdown();
    broadcast();
    json(res, 200, publicState());
    return;
  }
  if (url.pathname === '/api/countdown/reset') {
    const body = method === 'POST' ? await readBody(req) : {};
    resetCountdown({ minutes: body.minutes ?? url.searchParams.get('minutes') });
    broadcast();
    json(res, 200, publicState());
    return;
  }

  if (url.pathname === '/api/events' && method === 'GET') {
    res.writeHead(200, {
      'Content-Type': 'text/event-stream; charset=utf-8',
      'Cache-Control': 'no-cache, no-store',
      Connection: 'close',
      'Access-Control-Allow-Origin': '*',
    });
    res.end(`data: ${JSON.stringify(publicState())}\n\n`);
    return;
  }

  const allowGet = (
    url.pathname === '/api/next' ||
    url.pathname === '/api/prev' ||
    url.pathname === '/api/blank' ||
    url.pathname === '/api/live' ||
    url.pathname === '/api/show' ||
    url.pathname === '/api/hide' ||
    url.pathname === '/api/reload' ||
    url.pathname.startsWith('/api/preview/') ||
    url.pathname.startsWith('/api/song/') ||
    url.pathname.startsWith('/api/slide/')
  );
  if (method !== 'POST' && !(method === 'GET' && allowGet)) {
    json(res, 405, { error: 'method' });
    return;
  }

  const body = method === 'POST' ? await readBody(req) : {};

  if (url.pathname === '/api/next') nextSlide();
  else if (url.pathname === '/api/prev') prevSlide();
  else if (url.pathname === '/api/blank' || url.pathname === '/api/live') toggleOutput();
  else if (url.pathname === '/api/show') goLiveFromPreview();
  else if (url.pathname === '/api/hide') state.blank = true;
  else if (url.pathname === '/api/banners') {
    if (!state.service) state.service = {};
    const keys = [
      'director', 'preacher', 'sermonTitle', 'sermonPassage',
      'waitingKicker', 'waitingTitle', 'waitingSub', 'title', 'dateLabel',
      'announcementsText',
    ];
    const saved = {};
    for (const key of keys) {
      if (body[key] != null) {
        state.service[key] = String(body[key]).trim();
        saved[key] = state.service[key];
      }
    }
    if (body.announcementsText != null) {
      state.service.announcementsText = String(body.announcementsText);
      state.service.announcements = parseAnnouncementText(body.announcementsText);
    }
    refreshTicker();
    const prev = await loadBannerOverrides();
    await saveBannerOverrides(mergeBannerSave(prev, saved, state.service.slug || prev.slug));
  } else if (url.pathname === '/api/reload') {
    await loadCache();
    await ensureFullHymnal();
    await loadService(
      url.searchParams.get('date') ||
      body.date ||
      body.slug ||
      state.service?.slug ||
      undefined,
    );
  } else if (url.pathname.startsWith('/api/preview/song/') || url.pathname.startsWith('/api/song/')) {
    setPreview(Number(url.pathname.split('/').at(-1)) || 0, 0);
  } else if (url.pathname.startsWith('/api/preview/slide/') || url.pathname.startsWith('/api/slide/')) {
    setPreview(state.previewSongIndex, Number(url.pathname.split('/').at(-1)) || 0);
  } else if (url.pathname === '/api/open-hymn') {
    const number = Number(body.number || url.searchParams.get('number'));
    const hymn = await ensureHymn(number);
    if (!hymn?.stanzas?.length) {
      json(res, 404, { error: `Himno ${number} no está en el himnario` });
      return;
    }
    setPreview(ensureSong(toSong(hymn)), 0);
  } else if (url.pathname === '/api/open-scripture') {
    const bookSlug = body.bookSlug || body.book || url.searchParams.get('book');
    const book = BIBLE_BOOKS.find((b) => b.slug === bookSlug || String(b.id) === String(bookSlug));
    const chapter = Number(body.chapter || url.searchParams.get('chapter'));
    const verseStart = body.verseStart != null && body.verseStart !== ''
      ? Number(body.verseStart)
      : (url.searchParams.get('verseStart') ? Number(url.searchParams.get('verseStart')) : undefined);
    const verseEnd = body.verseEnd != null && body.verseEnd !== ''
      ? Number(body.verseEnd)
      : (url.searchParams.get('verseEnd') ? Number(url.searchParams.get('verseEnd')) : verseStart);
    if (!book || !Number.isFinite(chapter) || chapter < 1) {
      json(res, 400, { error: 'Indica libro y capítulo' });
      return;
    }
    let reference = `${book.name} ${chapter}`;
    if (verseStart) reference += `:${verseStart}${verseEnd && verseEnd !== verseStart ? `-${verseEnd}` : ''}`;
    try {
      const passage = await fetchPassage({
        reference,
        bookSlug: book.slug,
        chapter,
        verseStart: Number.isFinite(verseStart) ? verseStart : undefined,
        verseEnd: Number.isFinite(verseEnd) ? verseEnd : undefined,
      });
      await saveBibleCache();
      setPreview(ensureSong(toReading(passage)), 0);
    } catch (error) {
      json(res, 502, { error: String(error.message || error) });
      return;
    }
  } else {
    json(res, 404, { error: 'not found' });
    return;
  }

  clamp();
  broadcast();
  json(res, 200, publicState());
}

async function serveStatic(req, res, filePath) {
  try {
    const ext = path.extname(filePath);
    const type = MIME[ext] || 'application/octet-stream';
    if (ext === '.mp4' || ext === '.webm') {
      const info = await stat(filePath);
      const range = req.headers.range;
      if (range) {
        const match = range.match(/bytes=(\d+)-(\d*)/);
        const start = Number(match?.[1] || 0);
        const end = match?.[2] ? Number(match[2]) : info.size - 1;
        res.writeHead(206, {
          'Content-Type': type,
          'Content-Length': end - start + 1,
          'Content-Range': `bytes ${start}-${end}/${info.size}`,
          'Accept-Ranges': 'bytes',
          'Cache-Control': 'no-store',
        });
        createReadStream(filePath, { start, end }).pipe(res);
        return;
      }
      res.writeHead(200, {
        'Content-Type': type,
        'Content-Length': info.size,
        'Accept-Ranges': 'bytes',
        'Cache-Control': 'no-store',
      });
      createReadStream(filePath).pipe(res);
      return;
    }
    const data = await readFile(filePath);
    res.writeHead(200, { 'Content-Type': type, 'Cache-Control': 'no-store', Connection: 'close' });
    res.end(data);
  } catch {
    res.writeHead(404, { 'Content-Type': 'text/plain; charset=utf-8' });
    res.end('Not found');
  }
}

function esc(s) {
  return String(s ?? '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

function fmtClockMs(ms) {
  const s = Math.max(0, Math.ceil((Number(ms) || 0) / 1000));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
}

function panelHref(tab, extra = {}) {
  const u = new URLSearchParams();
  if (tab) u.set('tab', tab);
  for (const [k, v] of Object.entries(extra)) {
    if (v != null && v !== '') u.set(k, String(v));
  }
  const q = u.toString();
  return q ? `/obs?${q}` : '/obs';
}

function formBtn(label, className, params) {
  const u = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v != null && v !== '') u.set(k, String(v));
  }
  return `<button type="button" class="${className}" data-go="${esc('/obs?' + u.toString())}">${label}</button>`;
}

function chipLabel(sec) {
  if (sec?.label) return sec.label;
  if (sec?.kind === 'verse') {
    if (sec.verse != null) return String(sec.verse);
    const m = String(sec.name || '').match(/:(\d+)\s*$/);
    if (m) return m[1];
  }
  return sec?.name || '•';
}

async function runPanelAction(action, params, body = {}) {
  const get = (key) => (params.get?.(key) ?? body[key] ?? '');
  if (action === 'next') nextSlide();
  else if (action === 'prev') prevSlide();
  else if (action === 'live' || action === 'blank') toggleOutput();
  else if (action === 'reload') {
    await loadCache();
    await ensureFullHymnal();
    await loadService(get('date') || state.service?.slug || undefined);
  }
  else if (action === 'song') setPreview(Number(get('i') || 0), 0);
  else if (action === 'slide') setPreview(state.previewSongIndex, Number(get('i') || 0));
  else if (action === 'hymn') {
    const number = Number(get('n') || get('number'));
    const hymn = await ensureHymn(number);
    if (!hymn?.stanzas?.length) throw new Error(`Himno ${number} no está en el himnario`);
    setPreview(ensureSong(toSong(hymn)), 0);
  } else if (action === 'bible') {
    const bookSlug = get('book') || get('bookSlug');
    const book = BIBLE_BOOKS.find((b) => b.slug === bookSlug || String(b.id) === String(bookSlug));
    const chapter = Number(get('chapter'));
    const verseStartRaw = get('verseStart');
    const verseEndRaw = get('verseEnd');
    const verseStart = verseStartRaw !== '' ? Number(verseStartRaw) : undefined;
    const verseEnd = verseEndRaw !== '' ? Number(verseEndRaw) : verseStart;
    if (!book || !Number.isFinite(chapter) || chapter < 1) throw new Error('Indica libro y capítulo');
    let reference = `${book.name} ${chapter}`;
    if (verseStart) reference += `:${verseStart}${verseEnd && verseEnd !== verseStart ? `-${verseEnd}` : ''}`;
    const passage = await fetchPassage({
      reference,
      bookSlug: book.slug,
      chapter,
      verseStart: Number.isFinite(verseStart) ? verseStart : undefined,
      verseEnd: Number.isFinite(verseEnd) ? verseEnd : undefined,
    });
    await saveBibleCache();
    setPreview(ensureSong(toReading(passage)), 0);
  } else if (action === 'count-start') {
    startCountdown({ minutes: get('minutes'), reset: get('reset') === '1' });
  } else if (action === 'count-stop') stopCountdown();
  else if (action === 'count-reset') resetCountdown({ minutes: get('minutes') });
  else if (action === 'banners') {
    if (!state.service) state.service = {};
    const keys = [
      'director', 'preacher', 'sermonTitle', 'sermonPassage',
      'waitingTitle', 'announcementsText',
    ];
    const saved = {};
    for (const key of keys) {
      if (get(key) != null) {
        state.service[key] = String(get(key)).trim();
        saved[key] = state.service[key];
      }
    }
    if (saved.announcementsText != null) {
      state.service.announcementsText = String(saved.announcementsText);
      state.service.announcements = parseAnnouncementText(saved.announcementsText);
    } else {
      state.service.announcements = announcementList(state.service);
    }
    refreshTicker();
    const prev = await loadBannerOverrides();
    await saveBannerOverrides(mergeBannerSave(prev, saved, state.service.slug || prev.slug));
  } else {
    return false;
  }
  clamp();
  broadcast();
  return true;
}

function renderPanelHtml({ tab = 'culto', q = '', error = '', refreshOn = true, letra = false } = {}) {
  const st = publicState();
  const svc = st.service || {};
  const preview = st.previewSong;
  const cd = st.countdown || {};
  const clock = fmtClockMs(cd.remainingMs);
  const status = preview
    ? `${(svc.date || '').slice(0, 10)} · ${preview.title}${preview.subtitle && preview.kind === 'hymn' ? ' · ' + preview.subtitle : ''} · ${st.previewSlideIndex + 1}/${st.previewSlideCount}${st.blank ? ' · oculta' : ' · en transmisión'}`
    : 'Sin contenido';
  const previewText = preview
    ? `${preview.title}${preview.subtitle ? ' — ' + preview.subtitle : ''}\n${(st.previewSlide?.lines || []).filter(Boolean).join('\n') || '(vacío)'}`
    : '(nada seleccionado)';
  const liveLabel = st.blank ? 'Mostrar' : 'Ocultar';
  const liveClass = st.blank ? 'gold' : 'live';
  const sections = preview?.sections || [];
  const songs = st.songs || [];
  const hymnQ = String(q || '').trim().toLowerCase();
  let hymns = hymnCatalog();
  const hymnTotal = hymns.length;
  if (hymnQ) {
    hymns = hymns.filter((h) =>
      String(h.number).includes(hymnQ) ||
      h.title.toLowerCase().includes(hymnQ) ||
      (h.subtitle || '').toLowerCase().includes(hymnQ) ||
      (h.authors || []).join(' ').toLowerCase().includes(hymnQ),
    );
  } else {
    hymns = hymns.slice(0, 80);
  }
  const bookOpts = BIBLE_BOOKS.map((b) => `<option value="${esc(b.slug)}">${esc(b.name)}</option>`).join('');
  const min = String(cd.minutes || 2);
  const songHtml = songs.map((s, i) => {
    const kind = s.kind === 'scripture' ? 'Lectura' : s.kind === 'song' ? 'Alabanza' : 'Himno';
    const extra = s.kind === 'hymn' && s.subtitle ? ` — ${s.subtitle}` : '';
    const on = i === st.previewSongIndex ? ' active' : '';
    return formBtn(`${kind} · ${esc(s.title)}${esc(extra)}`, `song${on}`, { tab, do: 'song', i });
  }).join('');
  const chipHtml = sections.map((sec) => {
    const start = Number(sec.slideIndex);
    const on = st.previewSlideIndex === start ? ' active' : '';
    const verse = sec.kind === 'verse' ? ' verse' : '';
    return formBtn(esc(chipLabel(sec)), `chip${verse}${on}`, { tab, do: 'slide', i: start });
  }).join('');
  const lyricsHtml = sections.map((sec) => {
    const start = Number(sec.slideIndex);
    const on = st.previewSlideIndex === start ? ' active' : '';
    const text = (sec.lines || []).join('\n') || '(vacío)';
    return formBtn(`<strong>${esc(chipLabel(sec))}</strong><span class="sec-text">${esc(text)}</span>`, `sec-part${on}`, { tab, do: 'slide', i: start, letra: 1 });
  }).join('');
  const hymnHtml = hymns.map((h) =>
    formBtn(`${h.number}. ${esc(h.subtitle || h.title)}<div class="sub" style="margin:4px 0 0">${esc((h.authors || []).join(' · '))}</div>`, 'hymn', { tab: 'himnario', do: 'hymn', n: h.number, q }),
  ).join('') || '<div class="sub">Sin resultados</div>';
  const hymnCount = hymnQ
    ? `${hymns.length} de ${hymnTotal}`
    : `${Math.min(80, hymnTotal)} de ${hymnTotal} · escribe para buscar`;

  return `<!doctype html>
<html lang="es"><head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<title>Control de letras</title>
<style>
:root{color-scheme:dark;--bg:#0b1220;--card:#152238;--gold:#f0c14b;--muted:#9fb0c8;--live:#e45757}
*{box-sizing:border-box}
html,body{margin:0;font-family:"Avenir Next","Segoe UI",sans-serif;background:var(--bg);color:#fff}
body{padding:12px}
a{text-decoration:none;color:inherit}
form.f{margin:0;display:block;width:100%}
.nav form.f:last-child{grid-column:1/-1}
.head form.f{width:auto}
.chips form.f,.tabs form.f{width:auto;flex:1}
.songs form.f,.hymns form.f,.sec-list form.f{width:100%}
h1,#title{font-size:17px;margin:0 0 2px;font-weight:700}
#title{display:block;width:100%;appearance:none;-webkit-appearance:none;background:transparent url("data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' width='12' height='8' viewBox='0 0 12 8'><path fill='%239fb0c8' d='M1 1l5 5 5-5'/></svg>") no-repeat right 4px center;background-size:12px;border:0;color:#fff;padding:0 22px 0 0;cursor:pointer;font-family:inherit;text-align:left;margin:0 0 2px}
h2{font-size:13px;margin:0 0 8px;color:var(--muted);font-weight:700;letter-spacing:.06em;text-transform:uppercase}
.head{display:flex;align-items:flex-start;gap:8px;margin-bottom:8px}
.head .titles{flex:1;min-width:0}
.sub{color:var(--muted);margin:0 0 10px;font-size:13px}
.head .sub{margin:0}
.nav{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-bottom:10px}
button,input[type=submit]{border:0;border-radius:12px;padding:14px 10px;font-size:16px;font-weight:700;background:#1f3b66;color:#fff;cursor:pointer;text-align:center;width:100%}
button.gold,input.gold{background:var(--gold);color:#1a1404}
button.wide,input.wide{grid-column:1/-1}
button.live{background:var(--live)}
button.active,.chip.active,.song.active{outline:2px solid var(--gold)}
button.icon{flex:0 0 auto;width:34px;height:34px;padding:0;border-radius:999px;display:grid;place-items:center;background:#1a2d4d;color:var(--muted);font-size:16px}
button.clock{width:auto;min-width:52px;padding:0 10px;font-size:13px;letter-spacing:.04em;font-variant-numeric:tabular-nums}
.pane{background:var(--card);border-radius:12px;padding:10px 12px;min-height:92px;margin-bottom:10px;border:1px solid #3a5680;white-space:pre-line;line-height:1.3;font-size:15px}
.pane .tag{font-size:11px;letter-spacing:.08em;text-transform:uppercase;color:var(--muted);margin-bottom:4px}
.tabs{display:flex;gap:6px;margin:8px 0}
.tabs button{flex:1;padding:10px 8px;font-size:14px;background:#132033;width:auto}
.tabs button.on{background:#1f3b66}
.panel{display:none}
.panel.on{display:block}
.songs,.hymns{display:flex;flex-direction:column;gap:6px;max-height:min(52vh,560px);overflow:auto}
.song,.hymn{text-align:left;padding:10px 12px;font-size:14px;background:#132033}
.chips{display:flex;flex-wrap:wrap;gap:4px;margin-bottom:8px}
.chip{padding:8px 10px;font-size:13px;background:#24395c;width:auto}
.chip.verse{padding:4px 7px;font-size:12px;min-width:28px;border-radius:8px}
.sec-box{margin:0 0 10px;background:#152238;border:1px solid #3a5680;border-radius:12px;padding:0}
.sec-box summary{cursor:pointer;list-style:none;padding:10px 12px;font-size:13px;font-weight:700;letter-spacing:.04em;text-transform:uppercase;color:#9fb0c8}
.sec-box summary::-webkit-details-marker{display:none}
.sec-box summary::after{content:" ▾";float:right}
.sec-box[open] summary::after{content:" ▴"}
.sec-list{display:flex;flex-direction:column;gap:6px;padding:0 8px 10px;max-height:min(42vh,420px);overflow:auto}
.sec-part{text-align:left;padding:8px 10px;font-size:13px;font-weight:600;background:#132033;display:flex;gap:10px;align-items:flex-start}
.sec-part strong{flex:0 0 3.2em;color:#f0c14b;font-size:13px;padding-top:1px}
.sec-text{display:block;white-space:pre-line;line-height:1.25;font-weight:500;color:#d7e3f5}
input,select,textarea{width:100%;margin:0 0 8px;padding:10px 12px;border-radius:10px;border:0;background:#132033;color:#fff;font-size:15px}
.row{display:grid;grid-template-columns:1fr 1fr;gap:8px}
label.field{display:block;font-size:12px;color:var(--muted);margin:0 0 4px}
.err{background:#4a1d1d;color:#ffd4d4;padding:8px 10px;border-radius:10px;margin-bottom:8px}
.clock-box{display:flex;align-items:center;gap:8px;margin-bottom:10px}
.clock-box strong{font-size:28px;font-variant-numeric:tabular-nums;min-width:72px}
</style></head><body>
<div class="head">
  <div class="titles">
    <select id="title" aria-label="Elegir culto" onchange="location.href=this.value">
      ${(st.services || []).map((item) => {
        const href = panelHref(tab, { do: 'reload', date: item.slug });
        const on = item.slug === svc.slug || item.file === svc.file ? ' selected' : '';
        return `<option value="${esc(href)}"${on}>${esc(item.label || item.title)}</option>`;
      }).join('') || `<option>${esc(svc.title || 'Sin culto')}</option>`}
    </select>
    <div class="sub">${esc(status)}</div>
  </div>
  ${formBtn(esc(clock), 'icon clock', { tab, do: cd.running ? 'count-stop' : 'count-start', minutes: min, reset: cd.running ? '' : '1' })}
</div>
${error ? `<div class="err">${esc(error)}</div>` : ''}
<div class="nav">
  ${formBtn('← Anterior', '', { tab, do: 'prev' })}
  ${formBtn('Siguiente →', '', { tab, do: 'next' })}
  ${formBtn(esc(liveLabel), `wide ${liveClass}`, { tab, do: 'live' })}
</div>
<div class="pane"><div class="tag">Vista previa</div>${esc(previewText)}</div>
<h2>Estrofas / versículos</h2>
<div class="chips">${chipHtml}</div>
<details class="sec-box"${letra ? ' open' : ''}>
  <summary>Ver letra</summary>
  <div class="sec-list">${lyricsHtml}</div>
</details>
<div class="tabs">
  ${formBtn('Culto', tab === 'culto' ? 'on' : '', { tab: 'culto' })}
  ${formBtn('Himnario', tab === 'himnario' ? 'on' : '', { tab: 'himnario', q })}
  ${formBtn('Biblia RV1960', tab === 'biblia' ? 'on' : '', { tab: 'biblia' })}
  ${formBtn('Pantalla', tab === 'pantalla' ? 'on' : '', { tab: 'pantalla' })}
</div>
<div id="culto" class="panel ${tab === 'culto' ? 'on' : ''}">
  <div class="songs">${songHtml || '<div class="sub">Sin canciones</div>'}</div>
</div>
<div id="himnario" class="panel ${tab === 'himnario' ? 'on' : ''}">
  <form action="/obs" method="get">
    <input type="hidden" name="tab" value="himnario"/>
    <input name="q" value="${esc(q)}" placeholder="Buscar número, título o autor…" />
  </form>
  <div class="sub">${esc(hymnCount)}</div>
  <div class="hymns">${hymnHtml}</div>
</div>
<div id="biblia" class="panel ${tab === 'biblia' ? 'on' : ''}">
  <form action="/obs" method="get">
    <input type="hidden" name="tab" value="biblia"/>
    <input type="hidden" name="do" value="bible"/>
    <select name="book">${bookOpts}</select>
    <div class="row">
      <input name="chapter" type="number" min="1" value="1" placeholder="Capítulo"/>
      <input name="verseStart" type="number" min="1" placeholder="Versículo"/>
    </div>
    <div class="row">
      <input name="verseEnd" type="number" min="1" placeholder="Hasta"/>
      <input class="gold" type="submit" value="Vista previa"/>
    </div>
  </form>
</div>
<div id="pantalla" class="panel ${tab === 'pantalla' ? 'on' : ''}">
  <h2>Contador</h2>
  <div class="clock-box"><strong>${esc(clock)}</strong></div>
  <form action="/obs" method="get">
    <input type="hidden" name="tab" value="pantalla"/>
    <input type="hidden" name="do" value="count-start"/>
    <input type="hidden" name="reset" value="1"/>
    <div class="row">
      <select name="minutes">
        <option value="1"${min === '1' ? ' selected' : ''}>1 min</option>
        <option value="2"${min === '2' ? ' selected' : ''}>2 min</option>
        <option value="3"${min === '3' ? ' selected' : ''}>3 min</option>
        <option value="5"${min === '5' ? ' selected' : ''}>5 min</option>
        <option value="10"${min === '10' ? ' selected' : ''}>10 min</option>
      </select>
      <input class="gold" type="submit" value="${cd.running ? 'Reiniciar e iniciar' : 'Iniciar'}"/>
    </div>
  </form>
  <div class="row">
    ${formBtn('Parar', '', { tab: 'pantalla', do: 'count-stop' })}
    ${formBtn('Reiniciar', '', { tab: 'pantalla', do: 'count-reset', minutes: min })}
  </div>
  <h2>Textos de banners</h2>
  <form action="/obs" method="post">
    <input type="hidden" name="tab" value="pantalla"/>
    <input type="hidden" name="do" value="banners"/>
    <label class="field">Dirige</label>
    <input name="director" value="${esc(svc.director || '')}"/>
    <label class="field">Predicador</label>
    <input name="preacher" value="${esc(svc.preacher || '')}"/>
    <label class="field">Tema de la predicación</label>
    <input name="sermonTitle" value="${esc(svc.sermonTitle || '')}"/>
    <label class="field">Texto bíblico</label>
    <input name="sermonPassage" value="${esc(svc.sermonPassage || '')}"/>
    <label class="field">Info · mensaje</label>
    <input name="waitingTitle" value="${esc(svc.waitingTitle || '')}"/>
    <label class="field">Anuncios del boletín</label>
    <textarea name="announcementsText" rows="5">${esc(svc.announcementsText || (svc.announcements || []).join('\n'))}</textarea>
    <input class="gold wide" type="submit" value="Guardar banners"/>
  </form>
</div>
<script>
document.addEventListener("click", function (e) {
  var b = e.target.closest("[data-go]");
  if (!b) return;
  e.preventDefault();
  location.href = b.getAttribute("data-go");
}, true);
</script>
</body></html>`;
}

async function handlePanel(req, res, url) {
  const method = req.method || 'GET';
  let body = {};
  if (method === 'POST') body = await readBody(req);
  const params = url.searchParams;
  const action = params.get('do') || body.do || '';
  const tab = params.get('tab') || body.tab || 'culto';
  const q = params.get('q') || body.q || '';
  let error = '';
  if (action) {
    try {
      await runPanelAction(action, params, body);
    } catch (err) {
      error = String(err.message || err);
    }
  }
  if (params.get('wrap') === '1' || body.wrap === '1') {
    wrapHtml = true;
    if (error) json(res, 400, { error });
    else json(res, 200, publicState());
    wrapHtml = false;
    return;
  }
  res.writeHead(200, {
    'Content-Type': 'text/html; charset=utf-8',
    'Cache-Control': 'no-store, no-cache, must-revalidate',
    Pragma: 'no-cache',
    Connection: 'close',
  });
  res.end(renderPanelHtml({
    tab: action === 'hymn' ? 'himnario' : tab,
    q,
    error,
    refreshOn: false,
    letra: params.get('letra') === '1' || body.letra === '1',
  }));
}

const server = createServer(async (req, res) => {
  try {
    const url = new URL(req.url || '/', `http://${req.headers.host || `${HOST}:${PORT}`}`);
    if (url.pathname.startsWith('/api/')) {
      await handleApi(req, res, url);
      return;
    }
    if (url.pathname === '/' || url.pathname === '/control' || url.pathname === '/control.html') {
      await serveStatic(req, res, path.join(publicDir, 'control.html'));
      return;
    }
    if (url.pathname === '/obs' || url.pathname === '/panel' || url.pathname === '/letras') {
      await handlePanel(req, res, url);
      return;
    }
    if (url.pathname === '/clock') {
      const cd = publicCountdown();
      const s = Math.max(0, Math.ceil((cd.remainingMs || 0) / 1000));
      const clock = `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
      const color = cd.running ? '#f0c14b' : '#d7e3f5';
      res.writeHead(200, {
        'Content-Type': 'text/html; charset=utf-8',
        'Cache-Control': 'no-store',
        Connection: 'close',
      });
      res.end(`<!doctype html><html><head><meta charset="utf-8"/><meta http-equiv="refresh" content="1"/>
<style>
html,body{margin:0;width:1920px;height:1080px;background:transparent!important;overflow:hidden;font-family:"Avenir Next","Segoe UI",sans-serif}
#t{position:absolute;top:48px;right:56px;min-width:200px;padding:12px 24px 14px;background:rgba(10,25,47,.95);border-top:3px solid #f0c14b;border-radius:4px;font-size:56px;font-weight:700;letter-spacing:.08em;color:${color};text-align:center;font-variant-numeric:tabular-nums}
#t b{display:block;font-size:13px;letter-spacing:.16em;text-transform:uppercase;color:#9fb0c8;margin-bottom:2px;font-weight:700}
</style></head><body><div id="t"><b>Inicia en</b>${clock}</div></body></html>`);
      return;
    }
    if (url.pathname === '/overlay' || url.pathname === '/overlay-full') {
      await serveStatic(req, res, path.join(publicDir, 'overlay.html'));
      return;
    }
    if (url.pathname === '/banner' || url.pathname === '/lower') {
      await serveStatic(req, res, path.join(publicDir, 'banner.html'));
      return;
    }
    if (url.pathname === '/logo.png') {
      await serveStatic(req, res, LOGO_FILE);
      return;
    }
    await serveStatic(req, res, path.join(publicDir, url.pathname.replace(/^\/+/, '')));
  } catch (error) {
    json(res, 500, { error: String(error) });
  }
});

function lanIPs() {
  const ips = [];
  for (const addrs of Object.values(os.networkInterfaces())) {
    for (const addr of addrs || []) {
      if (addr.family === 'IPv4' && !addr.internal) ips.push(addr.address);
    }
  }
  return ips;
}

await loadCache();
await ensureFullHymnal();
await loadService();
writeLiveFlag();
server.keepAliveTimeout = 1;
server.maxRequestsPerSocket = 1;
server.on('error', (err) => {
  if (err.code === 'EADDRINUSE') {
    console.error(`Puerto ${PORT} ocupado; el servidor de letras ya está en marcha.`);
    process.exit(0);
  }
  console.error(err);
  process.exit(1);
});
server.listen(PORT, HOST, () => {
  const svc = state.service;
  console.log(`Letras OBS en http://127.0.0.1:${PORT}/overlay`);
  console.log(`Control      en http://127.0.0.1:${PORT}/control`);
  for (const ip of lanIPs()) {
    console.log(`Control LAN  en http://${ip}:${PORT}/control`);
  }
  if (svc) console.log(`Culto ${svc.date}: ${svc.title}`);
  console.log(
    `Orden: ${state.songs.map((s) => s.title).join(' · ') || '(vacío)'}`,
  );
});
