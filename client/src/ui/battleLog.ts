import { rankInfo, type LogEntry, type Player, type Rank, type Square } from '@gog/shared';

/** Pieces each player has taken, in the order taken. Ranks are null where the viewer can't know them. */
export function capturedBy(log: LogEntry[]): [(Rank | null)[], (Rank | null)[]] {
  const out: [(Rank | null)[], (Rank | null)[]] = [[], []];
  for (const m of log) {
    if (!m.challenge) continue;
    const attacker = m.player;
    const defender: Player = attacker === 0 ? 1 : 0;
    const { outcome, defenderRank } = m.challenge;
    if (outcome === 'attacker' || outcome === 'split') out[attacker].push(defenderRank);
    if (outcome === 'defender' || outcome === 'split') out[defender].push(m.rank);
  }
  return out;
}

/** Square name as the viewer sees the board: files a–i from their left, ranks 1–8 from their side. */
export function squareName(s: Square, you: Player): string {
  const file = 'abcdefghi'[you === 0 ? s.x : 8 - s.x];
  const row = you === 0 ? s.y + 1 : 8 - s.y;
  return `${file}${row}`;
}

const short = (r: Rank | null) => (r == null ? null : rankInfo(r).short);

export interface LogLine {
  n: number;
  mine: boolean;
  piece: string | null;
  path: string;
  result: string | null;
  tone: 'good' | 'bad' | 'even' | null;
}

/** One readable line per move, from the viewer's side. */
export function describe(log: LogEntry[], you: Player): LogLine[] {
  return log.map((m, i) => {
    const mine = m.player === you;
    const path = `${squareName(m.from, you)} → ${squareName(m.to, you)}`;
    let result: string | null = null;
    let tone: LogLine['tone'] = null;
    if (m.challenge) {
      const target = short(m.challenge.defenderRank) ?? 'a hidden piece';
      const own = mine ? '' : 'your ';
      const named = m.challenge.defenderRank == null ? target : `${own}${target}`;
      if (m.challenge.outcome === 'attacker') result = `took ${named}`;
      else if (m.challenge.outcome === 'defender') result = `fell to ${named}`;
      else result = `traded with ${named}`;
      const won = m.challenge.outcome === 'attacker' ? mine : m.challenge.outcome === 'defender' ? !mine : null;
      tone = won == null ? 'even' : won ? 'good' : 'bad';
    }
    return { n: i + 1, mine, piece: short(m.rank), path, result, tone };
  });
}
