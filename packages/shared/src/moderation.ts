/**
 * Word filter for text strangers can see (the public chat and the names in it). It hides common
 * English and Filipino swear words and slurs. A filter like this only catches the obvious cases;
 * mute and report cover the rest.
 */

/** Whole words. A trailing `*` also matches longer words that start with it; a space may be left out. */
const BAD_WORDS = [
  // English
  'fuck*',
  'motherfuck*',
  'fck',
  'fuk',
  'shit',
  'shits',
  'shitty',
  'bullshit',
  'bitch*',
  'ass',
  'asshole*',
  'bastard*',
  'cunt*',
  'dick',
  'dickhead*',
  'cock',
  'cocksuck*',
  'pussy',
  'pussies',
  'slut*',
  'whore*',
  'porn*',
  'blowjob*',
  'jerk off',
  'rape',
  'rapist*',
  'nigger*',
  'nigga*',
  'faggot*',
  'fag',
  'retard*',
  'chink',
  'kys',
  // Filipino
  'puta',
  'putang',
  'putangina*',
  'putang ina*',
  'tangina*',
  'tang ina*',
  'pota',
  'potangina*',
  'pokpok',
  'gago*',
  'bobo',
  'bobong',
  'tanga',
  'ulol',
  'olol',
  'tarantado*',
  'punyeta*',
  'kupal*',
  'hindot*',
  'kantot*',
  'iyot*',
  'jakol*',
  'burat',
  'bayag',
  'titi',
  'puki',
  'pekpek',
  'pakyu*',
  'inutil',
];

const GAP = '[._*\\-\\u200c\\u200d]*';
// Longest first, so a phrase wins over a word inside it.
const patterns = [...BAD_WORDS]
  .sort((a, b) => b.length - a.length)
  .map((entry) => {
    const open = entry.endsWith('*');
    const letters = Array.from(open ? entry.slice(0, -1) : entry);
    // Repeated letters and marks between them do not hide a word: "fuuuck", "f.u.c.k".
    const tight = letters.map((c) => (c === ' ' ? '\\s*' : `${c}+`)).join(GAP) + (open ? '\\p{L}*' : '');
    const spaced = letters.filter((c) => c !== ' ').join(' ');
    return `${tight}|${spaced}`;
  });
const BAD = new RegExp(`(?<![\\p{L}\\p{N}])(?:${patterns.join('|')})(?![\\p{L}\\p{N}])`, 'gu');

const LOOKALIKES: Record<string, string> = {
  '0': 'o',
  '1': 'i',
  '3': 'e',
  '4': 'a',
  '5': 's',
  '7': 't',
  '@': 'a',
  $: 's',
};

/** The text as the filter reads it: plain lower-case letters, each at its original position. */
function plain(text: string): string {
  let out = '';
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    const base = LOOKALIKES[c] ?? c.normalize('NFKD')[0].toLowerCase();
    out += base.length === 1 ? base : c;
  }
  return out;
}

/** Replaces bad words with stars. */
export function maskBadWords(text: string): string {
  let out = text;
  for (const m of plain(text).matchAll(BAD)) {
    const original = text.slice(m.index, m.index + m[0].length);
    if (!/\p{L}/u.test(original)) continue; // a plain number such as 455
    out = out.slice(0, m.index) + '*'.repeat(m[0].length) + out.slice(m.index + m[0].length);
  }
  return out;
}

const LINK =
  /(?:https?:\/\/|www\.)\S+|(?<![\w@])[\w-]+(?:\.[\w-]+)*\.(?:(?:com|net|org|ph|gg|io|ly|link|app|xyz|info|site|shop|online|tv|ru)(?![\w])\S*|me\/\S+)/gi;
const PHONE = /\+?\d(?:[\s().-]?\d){8,}/g;

/** For messages to strangers: no bad words, web links or phone numbers. */
export function cleanPublicText(text: string): string {
  return maskBadWords(text.replace(LINK, '[link]').replace(PHONE, '[number]'));
}
