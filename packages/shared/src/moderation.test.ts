import { describe, expect, it } from 'vitest';
import { cleanPublicText, maskBadWords } from './index.ts';

describe('public chat filter', () => {
  it('hides bad words, also when disguised', () => {
    expect(maskBadWords('you fuck')).toBe('you ****');
    for (const s of ['FUUUCK', 'f.u.c.k', 'f u c k', 'sh1t', 'Putang ina', 'tanginamo', 'g4go', 'ＦＵＣＫ', 'gágo']) {
      expect(maskBadWords(s), s).toMatch(/^\*+$/);
    }
  });

  it('leaves normal words alone', () => {
    for (const s of [
      'Pass the class, assume nothing',
      'put a piece here',
      'as soon as possible',
      'shiitake mushrooms',
      'Laro tayo, kaya mo yan!',
      'Magandang gabi po 👍🏽',
      'score 455 to 100',
      'good game.nice one',
      'Scunthorpe',
    ]) {
      expect(cleanPublicText(s)).toBe(s);
    }
  });

  it('hides links and phone numbers', () => {
    expect(cleanPublicText('go https://evil.example/x now')).toBe('go [link] now');
    expect(cleanPublicText('see free-gems.xyz/win or t.me/abc')).toBe('see [link] or [link]');
    expect(cleanPublicText('text 0917 123 4567 ok')).toBe('text [number] ok');
  });
});
