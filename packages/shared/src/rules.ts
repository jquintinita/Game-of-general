import {
  COLS,
  ROWS,
  PIECES_PER_PLAYER,
  RANKS,
  Rank,
  type ChallengeOutcome,
  type GameState,
  type MoveRecord,
  type Piece,
  type Placement,
  type Player,
  type Square,
  type VisiblePiece,
} from './types.ts';

export const other = (p: Player): Player => (p === 0 ? 1 : 0);

/** Rows a player may place pieces on during setup. */
export function homeRows(player: Player): number[] {
  return player === 0 ? [0, 1, 2] : [ROWS - 3, ROWS - 2, ROWS - 1];
}

/** The row a player's Flag must reach to win. */
export function farRow(player: Player): number {
  return player === 0 ? ROWS - 1 : 0;
}

export function onBoard(s: Square): boolean {
  return s.x >= 0 && s.x < COLS && s.y >= 0 && s.y < ROWS;
}

export function neighbors(s: Square): Square[] {
  return [
    { x: s.x + 1, y: s.y },
    { x: s.x - 1, y: s.y },
    { x: s.x, y: s.y + 1 },
    { x: s.x, y: s.y - 1 },
  ].filter(onBoard);
}

/**
 * Who survives a challenge. Attacker is the piece that moved.
 * - Any piece takes the Flag; a Flag that attacks the enemy Flag wins.
 * - A Flag that attacks anything else loses, and `applyMove` ends the game.
 * - Equal ranks split (both removed).
 * - Spy beats every rank from Sergeant up; the Private beats the Spy.
 * - Otherwise the higher rank wins.
 */
export function resolveChallenge(attacker: Rank, defender: Rank): ChallengeOutcome {
  if (defender === Rank.Flag) return 'attacker';
  if (attacker === Rank.Flag) return 'defender';
  if (attacker === defender) return 'split';
  if (attacker === Rank.Spy) return defender === Rank.Private ? 'defender' : 'attacker';
  if (defender === Rank.Spy) return attacker === Rank.Private ? 'attacker' : 'defender';
  return attacker > defender ? 'attacker' : 'defender';
}

export function validatePlacement(player: Player, placement: Placement[]): string | null {
  if (placement.length !== PIECES_PER_PLAYER) return `Place exactly ${PIECES_PER_PLAYER} pieces`;
  const rows = homeRows(player);
  const seen = new Set<string>();
  const counts = new Map<Rank, number>();
  for (const p of placement) {
    if (!Number.isInteger(p.x) || !Number.isInteger(p.y) || !onBoard(p)) return 'Square off the board';
    if (!rows.includes(p.y)) return 'Pieces must be in your 3 home rows';
    const key = `${p.x},${p.y}`;
    if (seen.has(key)) return 'Two pieces on one square';
    seen.add(key);
    counts.set(p.rank, (counts.get(p.rank) ?? 0) + 1);
  }
  for (const r of RANKS) {
    if ((counts.get(r.rank) ?? 0) !== r.count) return `Need ${r.count} × ${r.name}`;
  }
  return null;
}

/** A legal random layout in the player's home rows. `rand` returns [0,1). */
export function randomPlacement(player: Player, rand: () => number = Math.random): Placement[] {
  const squares: Square[] = [];
  for (const y of homeRows(player)) for (let x = 0; x < COLS; x++) squares.push({ x, y });
  for (let i = squares.length - 1; i > 0; i--) {
    const j = Math.floor(rand() * (i + 1));
    [squares[i], squares[j]] = [squares[j], squares[i]];
  }
  const ranks: Rank[] = RANKS.flatMap((r) => Array<Rank>(r.count).fill(r.rank));
  return ranks.map((rank, i) => ({ rank, ...squares[i] }));
}

let idCounter = 0;
function defaultId(): string {
  idCounter += 1;
  return `p${idCounter}-${Math.random().toString(36).slice(2, 8)}`;
}

/** Builds a game in the playing phase from both players' validated setups. */
export function createGame(
  setups: [Placement[], Placement[]],
  firstPlayer: Player = 0,
  makeId: () => string = defaultId,
): GameState {
  for (const player of [0, 1] as Player[]) {
    const err = validatePlacement(player, setups[player]);
    if (err) throw new Error(`Player ${player}: ${err}`);
  }
  const pieces: Piece[] = [];
  for (const owner of [0, 1] as Player[]) {
    for (const p of setups[owner]) pieces.push({ id: makeId(), owner, rank: p.rank, x: p.x, y: p.y });
  }
  return {
    phase: 'playing',
    pieces,
    turn: firstPlayer,
    pendingFlag: null,
    winner: null,
    endReason: null,
    history: [],
  };
}

export function pieceAt(state: GameState, s: Square): Piece | undefined {
  return state.pieces.find((p) => p.x === s.x && p.y === s.y);
}

export function legalTargets(state: GameState, piece: Piece): Square[] {
  return neighbors(piece).filter((s) => pieceAt(state, s)?.owner !== piece.owner);
}

export function hasLegalMove(state: GameState, player: Player): boolean {
  return state.pieces.some((p) => p.owner === player && legalTargets(state, p).length > 0);
}

export interface MoveResult {
  state: GameState;
  record: MoveRecord;
}

function finish(state: GameState, winner: Player | null, reason: GameState['endReason']): GameState {
  return { ...state, phase: 'finished', winner, endReason: reason, pendingFlag: null };
}

/**
 * Applies a move for `player`. Returns an error string for illegal moves.
 * Never mutates the input state.
 */
export function applyMove(state: GameState, player: Player, pieceId: string, to: Square): MoveResult | string {
  if (state.phase !== 'playing') return 'Game is not in progress';
  if (state.turn !== player) return 'Not your turn';
  const piece = state.pieces.find((p) => p.id === pieceId);
  if (!piece || piece.owner !== player) return 'Not your piece';
  if (!onBoard(to)) return 'Off the board';
  if (Math.abs(piece.x - to.x) + Math.abs(piece.y - to.y) !== 1) return 'Move one square forward, back or sideways';
  const target = pieceAt(state, to);
  if (target && target.owner === player) return 'Square is occupied by your own piece';

  const from = { x: piece.x, y: piece.y };
  let pieces = state.pieces.map((p) => ({ ...p }));
  const mover = pieces.find((p) => p.id === pieceId)!;
  const record: MoveRecord = { player, pieceId, from, to: { ...to }, rank: piece.rank };
  let next: GameState = { ...state, pieces, history: [...state.history, record] };

  if (target) {
    const outcome = resolveChallenge(mover.rank, target.rank);
    record.challenge = { defenderId: target.id, outcome, defenderRank: target.rank };
    if (outcome === 'attacker') {
      pieces = pieces.filter((p) => p.id !== target.id);
      mover.x = to.x;
      mover.y = to.y;
    } else if (outcome === 'defender') {
      pieces = pieces.filter((p) => p.id !== mover.id);
    } else {
      pieces = pieces.filter((p) => p.id !== mover.id && p.id !== target.id);
    }
    next = { ...next, pieces };
    if (target.rank === Rank.Flag) return { state: finish(next, player, 'flag-captured'), record };
    // A Flag that attacks anything but the enemy Flag is lost, and the game with it.
    if (mover.rank === Rank.Flag) return { state: finish(next, other(player), 'flag-captured'), record };
  } else {
    mover.x = to.x;
    mover.y = to.y;
  }

  // A Flag that was waiting on the far row: the opponent has now had their turn.
  const pending = state.pendingFlag;
  if (pending && pending.player !== player) {
    if (pieces.some((p) => p.id === pending.pieceId)) {
      return { state: finish(next, pending.player, 'flag-reached-far-row'), record };
    }
    next = { ...next, pendingFlag: null };
  }

  // This player's Flag just reached the far row.
  const moverAlive = pieces.some((p) => p.id === mover.id);
  if (moverAlive && mover.rank === Rank.Flag && mover.y === farRow(player)) {
    const threatened = neighbors(mover).some((s) =>
      pieces.some((p) => p.x === s.x && p.y === s.y && p.owner !== player),
    );
    if (!threatened) return { state: finish(next, player, 'flag-reached-far-row'), record };
    next = { ...next, pendingFlag: { player, pieceId: mover.id } };
  }

  next = { ...next, turn: other(player) };
  if (!hasLegalMove(next, next.turn)) return { state: finish(next, player, 'no-moves'), record };
  return { state: next, record };
}

export function resign(state: GameState, player: Player): GameState {
  return finish(state, other(player), 'resigned');
}

export function agreeDraw(state: GameState): GameState {
  return finish(state, null, 'draw-agreed');
}

/** What `player` is allowed to see. All ranks are revealed once the game ends. */
export function viewFor(state: GameState, player: Player): VisiblePiece[] {
  const reveal = state.phase === 'finished';
  return state.pieces.map((p) => ({ ...p, rank: reveal || p.owner === player ? p.rank : null }));
}
