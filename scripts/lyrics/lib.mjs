const BOOK_ALIASES = [
  ['génesis', 'genesis', 'gn', 'gen'],
  ['éxodo', 'exodo', 'ex', 'exo'],
  ['levítico', 'levitico', 'lv', 'lev'],
  ['números', 'numeros', 'nm', 'num'],
  ['deuteronomio', 'dt', 'deut'],
  ['josué', 'josue', 'jos'],
  ['jueces', 'jue', 'juec'],
  ['rut'],
  ['1 samuel', '1samuel', '1 sam', '1sam'],
  ['2 samuel', '2samuel', '2 sam', '2sam'],
  ['1 reyes', '1reyes', '1 re', '1re'],
  ['2 reyes', '2reyes', '2 re', '2re'],
  ['1 crónicas', '1 cronicas', '1crónicas', '1cronicas', '1 cr', '1cr'],
  ['2 crónicas', '2 cronicas', '2crónicas', '2cronicas', '2 cr', '2cr'],
  ['esdras', 'esd'],
  ['nehemías', 'nehemias', 'neh'],
  ['ester', 'est'],
  ['job'],
  ['salmo', 'salmos', 'sal', 'sl'],
  ['proverbios', 'prv', 'prov', 'pr'],
  ['eclesiastés', 'eclesiastes', 'ec', 'ecl'],
  ['cantares', 'cantar de los cantares', 'cnt', 'ct'],
  ['isaías', 'isaias', 'is', 'isa'],
  ['jeremías', 'jeremias', 'jer'],
  ['lamentaciones', 'lam'],
  ['ezequiel', 'ez', 'ezeq'],
  ['daniel', 'dn', 'dan'],
  ['oseas', 'os'],
  ['joel', 'jl'],
  ['amós', 'amos', 'am'],
  ['abdías', 'abdias', 'abd'],
  ['jonás', 'jonas', 'jon'],
  ['miqueas', 'miq', 'mi'],
  ['nahúm', 'nahum', 'nah'],
  ['habacuc', 'hab'],
  ['sofonías', 'sofonias', 'sof'],
  ['hageo', 'hag'],
  ['zacarías', 'zacarias', 'zac'],
  ['malaquías', 'malaquias', 'mal'],
  ['mateo', 'mt', 'mat'],
  ['marcos', 'mr', 'mc', 'mar'],
  ['lucas', 'lc', 'luc'],
  ['juan', 'jn', 'jua'],
  ['hechos', 'hch', 'act'],
  ['romanos', 'ro', 'rom'],
  ['1 corintios', '1corintios', '1 co', '1co', '1 cor'],
  ['2 corintios', '2corintios', '2 co', '2co', '2 cor'],
  ['gálatas', 'galatas', 'ga', 'gal'],
  ['efesios', 'ef', 'efes'],
  ['filipenses', 'fil', 'flp', 'filip'],
  ['colosenses', 'col'],
  ['1 tesalonicenses', '1tesalonicenses', '1 ts', '1ts', '1 tes'],
  ['2 tesalonicenses', '2tesalonicenses', '2 ts', '2ts', '2 tes'],
  ['1 timoteo', '1timoteo', '1 ti', '1ti', '1 tim'],
  ['2 timoteo', '2timoteo', '2 ti', '2ti', '2 tim'],
  ['tito', 'tit'],
  ['filemón', 'filemon', 'flm'],
  ['hebreos', 'he', 'heb'],
  ['santiago', 'stg', 'sant', 'st'],
  ['1 pedro', '1pedro', '1 pe', '1pe', '1 ped'],
  ['2 pedro', '2pedro', '2 pe', '2pe', '2 ped'],
  ['1 juan', '1juan', '1 jn', '1jn'],
  ['2 juan', '2juan', '2 jn', '2jn'],
  ['3 juan', '3juan', '3 jn', '3jn'],
  ['judas', 'jud'],
  ['apocalipsis', 'ap', 'apo', 'apoc'],
];

const SLUGS = [
  'genesis', 'exodo', 'levitico', 'numeros', 'deuteronomio', 'josue', 'jueces', 'rut',
  '1-samuel', '2-samuel', '1-reyes', '2-reyes', '1-cronicas', '2-cronicas', 'esdras',
  'nehemias', 'ester', 'job', 'salmos', 'proverbios', 'eclesiastes', 'cantares', 'isaias',
  'jeremias', 'lamentaciones', 'ezequiel', 'daniel', 'oseas', 'joel', 'amos', 'abdias',
  'jonas', 'miqueas', 'nahum', 'habacuc', 'sofonias', 'hageo', 'zacarias', 'malaquias',
  'mateo', 'marcos', 'lucas', 'juan', 'hechos', 'romanos', '1-corintios', '2-corintios',
  'galatas', 'efesios', 'filipenses', 'colosenses', '1-tesalonicenses', '2-tesalonicenses',
  '1-timoteo', '2-timoteo', 'tito', 'filemon', 'hebreos', 'santiago', '1-pedro', '2-pedro',
  '1-juan', '2-juan', '3-juan', 'judas', 'apocalipsis',
];

const BOOK_NAMES = [
  'Génesis', 'Éxodo', 'Levítico', 'Números', 'Deuteronomio', 'Josué', 'Jueces', 'Rut',
  '1 Samuel', '2 Samuel', '1 Reyes', '2 Reyes', '1 Crónicas', '2 Crónicas', 'Esdras',
  'Nehemías', 'Ester', 'Job', 'Salmos', 'Proverbios', 'Eclesiastés', 'Cantares', 'Isaías',
  'Jeremías', 'Lamentaciones', 'Ezequiel', 'Daniel', 'Oseas', 'Joel', 'Amós', 'Abdías',
  'Jonás', 'Miqueas', 'Nahúm', 'Habacuc', 'Sofonías', 'Hageo', 'Zacarías', 'Malaquías',
  'Mateo', 'Marcos', 'Lucas', 'Juan', 'Hechos', 'Romanos', '1 Corintios', '2 Corintios',
  'Gálatas', 'Efesios', 'Filipenses', 'Colosenses', '1 Tesalonicenses', '2 Tesalonicenses',
  '1 Timoteo', '2 Timoteo', 'Tito', 'Filemón', 'Hebreos', 'Santiago', '1 Pedro', '2 Pedro',
  '1 Juan', '2 Juan', '3 Juan', 'Judas', 'Apocalipsis',
];

const BOOK_CHAPTERS = [
  50, 40, 27, 36, 34, 24, 21, 4, 31, 24, 22, 25, 29, 36, 10, 13, 10, 42, 150, 31, 12, 8,
  66, 52, 5, 48, 12, 14, 3, 9, 1, 4, 7, 3, 3, 3, 2, 14, 4, 28, 16, 24, 21, 28, 16, 16, 13,
  6, 6, 4, 4, 5, 3, 6, 4, 3, 1, 13, 5, 5, 3, 5, 1, 1, 1, 22,
];

export const BIBLE_BOOKS = SLUGS.map((slug, i) => ({
  id: i + 1,
  slug,
  name: BOOK_NAMES[i],
  chapters: BOOK_CHAPTERS[i],
}));

function normalizeKey(value) {
  return value
    .normalize('NFD')
    .replace(/\p{M}/gu, '')
    .toLowerCase()
    .replace(/\./g, '')
    .replace(/\s+/g, ' ')
    .trim();
}

const ALIAS_TO_SLUG = new Map();
BOOK_ALIASES.forEach((aliases, i) => {
  for (const alias of aliases) ALIAS_TO_SLUG.set(normalizeKey(alias), SLUGS[i]);
});

export const BOOK_IDS = Object.fromEntries(SLUGS.map((slug, i) => [slug, i + 1]));

export function cleanVerseText(text) {
  return String(text || '')
    .replace(/<br\s*\/?>/gi, ' ')
    .replace(/<[^>]+>/g, '')
    .replace(/&nbsp;/gi, ' ')
    .replace(/&amp;/g, '&')
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/\[[^\]]*\]/g, '')
    .replace(/\s+/g, ' ')
    .trim();
}

function unquote(value) {
  const v = String(value || '').trim();
  if ((v.startsWith('"') && v.endsWith('"')) || (v.startsWith("'") && v.endsWith("'"))) {
    return v.slice(1, -1);
  }
  return v;
}

export function parseHymnNumber(text) {
  const match = String(text || '').match(
    /(?:Himno(?:\s+de\s+[A-Za-záéíóúüñÁÉÍÓÚÜÑ]+)?|Doxolog[ií]a)\s+No\.\s*(\d+)/i,
  );
  if (!match) return null;
  const number = Number(match[1]);
  return Number.isFinite(number) && number > 0 ? number : null;
}

export function parseBibleReference(text) {
  const cleaned = String(text || '')
    .replace(/^["“«]\s*/, '')
    .replace(/\s*["”»]\s*$/, '')
    .trim();
  const dashed = cleaned.match(
    /[—–-]\s*((?:\d\s*)?[A-Za-záéíóúüñÁÉÍÓÚÜÑ.]+\s+\d+(?::\d+(?:\s*-\s*\d+)?)?)\s*$/,
  );
  const candidate = dashed?.[1] ?? cleaned;
  const match = candidate.match(
    /^((?:\d\s*)?[A-Za-záéíóúüñÁÉÍÓÚÜÑ.]+(?:\s+[A-Za-záéíóúüñÁÉÍÓÚÜÑ.]+)?)\s+(\d+)(?:\s*:\s*(\d+)(?:\s*-\s*(\d+))?)?\s*$/u,
  );
  if (!match) return null;
  const bookSlug = ALIAS_TO_SLUG.get(normalizeKey(match[1]));
  if (!bookSlug) return null;
  const chapter = Number(match[2]);
  const verseStart = match[3] ? Number(match[3]) : undefined;
  const verseEnd = match[4] ? Number(match[4]) : verseStart;
  if (!Number.isFinite(chapter) || chapter < 1) return null;
  return { reference: candidate.trim(), bookSlug, chapter, verseStart, verseEnd };
}

export function passageId(ref) {
  return `scripture-${ref.bookSlug}-${ref.chapter}-${ref.verseStart ?? 'all'}-${ref.verseEnd ?? ''}`;
}

export function biblePassageApiUrl(ref) {
  const bookId = BOOK_IDS[ref.bookSlug];
  if (!bookId) return '';
  return `https://bolls.life/get-text/RV1960/${bookId}/${ref.chapter}/`;
}

export function parseOrderElements(raw) {
  const fm = raw.match(/^---\n([\s\S]*?)\n---/);
  if (!fm) return [];
  const elements = [];
  let current = null;
  for (const line of fm[1].split('\n')) {
    const start = line.match(/^  - (\w+):\s*(.*)$/);
    if (start) {
      if (current) elements.push(current);
      current = { label: '', title: '', detail: '' };
      current[start[1]] = unquote(start[2]);
      continue;
    }
    const field = line.match(/^    (\w+):\s*(.*)$/);
    if (field && current && field[1] in current) {
      current[field[1]] = unquote(field[2]);
    }
  }
  if (current) elements.push(current);
  return elements;
}

export function splitVerse(text) {
  const t = String(text || '').replace(/\s+/g, ' ').trim();
  if (t.length <= 220) return t ? [t] : [];
  const chunks = [];
  let rest = t;
  while (rest.length > 220) {
    let cut = rest.lastIndexOf('; ', 200);
    if (cut < 70) cut = rest.lastIndexOf('. ', 200);
    if (cut < 70) cut = rest.lastIndexOf(': ', 200);
    if (cut < 70) cut = rest.lastIndexOf(', ', 200);
    if (cut < 70) cut = 200;
    chunks.push(rest.slice(0, cut + 1).trim());
    rest = rest.slice(cut + 1).trim();
  }
  if (rest) chunks.push(rest);
  return chunks;
}

export function formatAuthors(authors) {
  const list = (authors || []).map((a) => String(a).trim()).filter(Boolean);
  return list.join(' · ');
}

function isChorusName(name) {
  const n = String(name || '').trim();
  return /^coro\b/i.test(n) || /^estribillo\b/i.test(n);
}

function isExtraSection(name) {
  const n = String(name || '').trim().toLowerCase();
  return /^(autor|coda|contramelod)/.test(n);
}

function stanzaNumber(name) {
  const match = String(name || '').match(/(\d+)/);
  return match ? Number(match[1]) : null;
}

function chorusFitsVerse(chorusName, verseName) {
  const n = stanzaNumber(verseName);
  const c = String(chorusName || '').toLowerCase();
  if (n == null) return false;
  if (/primeras/.test(c) && n <= 2) return true;
  const pair = c.match(/estrofas?\s+(\d+)\s*y\s*(\d+)/);
  if (pair) return n === Number(pair[1]) || n === Number(pair[2]);
  const ordinals = {
    1: ['primera', 'primer', '1ª', '1a', '1era'],
    2: ['segunda', '2ª', '2a', '2da'],
    3: ['tercera', 'tercer', '3ª', '3a'],
    4: ['cuarta', 'cuart', '4ª', '4a'],
    5: ['quinta', 'quint', '5ª', '5a'],
  };
  const keys = ordinals[n] || [];
  if ((keys.some((k) => c.includes(k)) || c.includes(` ${n}`) || c.includes(`(${n}`)) && /estrof|para/.test(c)) {
    return true;
  }
  return false;
}

function isGeneralChorus(name) {
  const n = String(name || '').trim();
  if (/para|tonada/i.test(n) && !/^coro$/i.test(n) && !/^estribillo$/i.test(n)) return false;
  return /^coro$/i.test(n) || /^estribillo$/i.test(n) || /^coro\s*\((opcional|optativo)\)/i.test(n) || /^coro optativo$/i.test(n);
}

function applyEllipsisTemplate(templateLines, stub) {
  const stubCore = String(stub || '').replace(/\.+\s*$/, '').trim();
  if (!stubCore || !templateLines.length) return null;
  const first = templateLines[0];
  const tWords = first.replace(/[.,;:!?¡¿]+$/g, '').split(/\s+/);
  const sWords = stubCore.split(/\s+/);
  let pre = 0;
  while (
    pre < tWords.length &&
    pre < sWords.length &&
    normalizeKey(tWords[pre]) === normalizeKey(sWords[pre])
  ) {
    pre += 1;
  }
  const stubUnique = sWords.slice(pre);
  if (!stubUnique.length) {
    const punct = (first.match(/[.,;:!?]+$/) || [''])[0];
    return [stubCore + punct, ...templateLines.slice(1)];
  }
  const from = tWords.slice(pre, pre + stubUnique.length).join(' ');
  const to = stubUnique.join(' ');
  if (!from || from.length < 2) return null;
  const re = new RegExp(from.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), 'gi');
  return templateLines.map((line) =>
    line.replace(re, (match) => {
      if (match[0] === match[0].toUpperCase()) {
        return to.charAt(0).toUpperCase() + to.slice(1);
      }
      return to;
    }),
  );
}

function expandEllipsisVerses(stanzas) {
  const list = stanzas || [];
  const template = list.find((s) => (s.lines || []).filter((line) => String(line).trim()).length >= 3);
  if (!template) return list;
  const tLines = (template.lines || []).map((line) => String(line).trim()).filter(Boolean);
  return list.map((stanza) => {
    const lines = (stanza.lines || []).map((line) => String(line).trim()).filter(Boolean);
    if (lines.length !== 1 || !/\.\.\.\s*$/.test(lines[0])) return stanza;
    const filled = applyEllipsisTemplate(tLines, lines[0]);
    return filled ? { ...stanza, lines: filled } : stanza;
  });
}

function wordCount(line) {
  return String(line)
    .replace(/[¡!¿?.,;:«»“”"'()]/g, ' ')
    .trim()
    .split(/\s+/)
    .filter(Boolean).length;
}

function isShortVerse(line) {
  const text = String(line || '').trim();
  if (!text) return false;
  const words = wordCount(text);
  const chars = Array.from(text).length;
  return words <= 3 || (words <= 4 && chars <= 24);
}

function shouldJoinVerses(a, b) {
  if (b == null) return false;
  if (wordCount(a) <= 3) return true;
  return isShortVerse(a) && isShortVerse(b);
}

function joinRunOnVerses(lines) {
  const out = [];
  let i = 0;
  while (i < lines.length) {
    const a = lines[i];
    const b = lines[i + 1];
    if (shouldJoinVerses(a, b)) {
      out.push(`${a} ${b}`.replace(/\s+/g, ' ').trim());
      i += 2;
    } else {
      out.push(a);
      i += 1;
    }
  }
  return out;
}

function stanzaLineLimit(originalCount) {
  if (originalCount === 3 || originalCount === 6 || originalCount === 9) return 3;
  return 2;
}

export function chunkStanzaLines(lines) {
  const clean = (lines || []).map((line) => String(line).trim()).filter(Boolean);
  if (!clean.length) return [];
  const joined = joinRunOnVerses(clean);
  const n = joined.length;
  const size = stanzaLineLimit(clean.length);
  if (n <= size) return [joined];
  const out = [];
  let i = 0;
  while (i < n) {
    const left = n - i;
    if (size === 3 && left === 4) {
      out.push(joined.slice(i, i + 3));
      out.push(joined.slice(i + 3));
      break;
    }
    const take = Math.min(size, left);
    out.push(joined.slice(i, i + take));
    i += take;
  }
  return out;
}

export function expandStanzasWithChorus(stanzas) {
  const list = expandEllipsisVerses(stanzas || []).filter((s) => (s.lines || []).some((line) => String(line).trim()));
  const verses = [];
  const choruses = [];
  const extras = [];
  list.forEach((stanza, i) => {
    const name = String(stanza.name || i + 1).trim() || String(i + 1);
    const item = { ...stanza, name };
    if (isExtraSection(name)) extras.push(item);
    else if (isChorusName(name)) choruses.push(item);
    else verses.push(item);
  });
  if (!verses.length) return list;
  if (!choruses.length) return [...verses, ...extras];

  const general = choruses.find((c) => isGeneralChorus(c.name)) || choruses.find((c) => /^coro$/i.test(c.name.trim()));
  const out = [];
  for (const verse of verses) {
    out.push(verse);
    const specific = choruses.find((c) => chorusFitsVerse(c.name, verse.name));
    const chorus = specific || general || choruses[0];
    if (chorus) out.push(chorus);
  }
  return [...out, ...extras];
}

export function pairStanzaLines(stanzas) {
  const slides = [];
  for (const stanza of expandStanzasWithChorus(stanzas)) {
    const groups = chunkStanzaLines(stanza.lines || []);
    for (const group of groups) {
      slides.push({
        label: stanza.name,
        stanza: stanza.name,
        kind: isChorusName(stanza.name) ? 'chorus' : 'lyric',
        lines: group,
      });
    }
  }
  return slides;
}

export function hymnTitleSlide(hymn) {
  const title = hymn.subtitle || hymn.title || `Himno ${hymn.number}`;
  const authors = formatAuthors(hymn.authors) || 'Himnario Evangélico Presbiteriano';
  return {
    label: 'Título',
    stanza: 'Título',
    kind: 'title',
    lines: [title, authors],
  };
}

function partLetter(index) {
  return index < 26 ? String.fromCharCode(97 + index) : String(index + 1);
}

function sectionBaseLabel(group) {
  if (group.kind === 'title') return 'Título';
  if (group.kind === 'chorus') return 'Coro';
  if (group.kind === 'verse' && group.verse != null) return String(group.verse);
  const numbered = String(group.name || '').match(/:(\d+)\s*$/);
  if (numbered) return numbered[1];
  return String(group.name || '•');
}

function sectionLabel(base, letter) {
  if (!letter) return base;
  if (/^\d+$/.test(base)) return `${base}${letter}`;
  return `${base} ${letter}`;
}

export function songSections(slides) {
  const groups = [];
  (slides || []).forEach((slide, i) => {
    const name = slide.stanza || slide.label || '';
    const last = groups[groups.length - 1];
    if (!last || last.name !== name) {
      groups.push({
        name,
        kind: slide.kind || 'lyric',
        verse: slide.verse ?? null,
        parts: [{ index: i, slide }],
      });
    } else {
      last.parts.push({ index: i, slide });
    }
  });
  const sections = [];
  for (const group of groups) {
    const multi = group.parts.length > 1;
    const base = sectionBaseLabel(group);
    group.parts.forEach((part, k) => {
      const letter = multi ? partLetter(k) : '';
      sections.push({
        name: group.name,
        slideIndex: part.index,
        kind: part.slide.kind || group.kind,
        verse: group.verse,
        part: letter,
        partCount: group.parts.length,
        label: sectionLabel(base, letter),
        lines: (part.slide.lines || []).map((line) => String(line).trim()).filter(Boolean),
      });
    });
  }
  return sections;
}
