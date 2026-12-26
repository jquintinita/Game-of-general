import { preloadPictures } from '../loading.ts';

/**
 * The metal signs and 3D figures of the on-screen display. The pictures are rendered in Blender
 * (assets/blender/ui) in the look of the trailer's title.
 */
const SIGNS = {
  title: [1188, 420],
  deploy: [798, 110],
  'your-move': [511, 160],
  'their-move': [760, 160],
  won: [873, 260],
  lost: [733, 260],
  split: [535, 260],
  victory: [843, 460],
  defeat: [712, 460],
  draw: [595, 460],
} as const;
export type SignName = keyof typeof SIGNS;

const url = (name: string) => `${import.meta.env.BASE_URL}ui/${name}.webp`;

// Fetch the pictures early so that a banner never pops up empty.
preloadPictures([...Object.keys(SIGNS), 'digits', 'digits-red'].map(url));

/** A sign with its words already on it; `text` is what screen readers say. */
export function Sign({ name, text }: { name: SignName; text: string }) {
  const [width, height] = SIGNS[name];
  return (
    <img className={`sign sign-${name}`} src={url(name)} width={width} height={height} alt={text} draggable={false} />
  );
}

const FIGURES = '0123456789:-';
/** Cell and picture sizes in digits.webp, as parts of its height. */
const CELL = 80 / 124;

/** A number or a clock in 3D figures, 1em tall. */
export function Digits({ text, red = false }: { text: string; red?: boolean }) {
  return (
    <span className={`digits ${red ? 'red' : ''}`} role="img" aria-label={text}>
      {[...text].map((c, i) => {
        const at = FIGURES.indexOf(c);
        if (at < 0) return <span key={i}>{c}</span>;
        const wide = c === ':' ? 0.26 : 0.45;
        return (
          <i key={i} style={{ width: `${wide}em`, backgroundPositionX: `${-(at * CELL + (CELL - wide) / 2)}em` }} />
        );
      })}
    </span>
  );
}
