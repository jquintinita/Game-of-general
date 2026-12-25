export const COLS = 9;
export const ROWS = 8;

/** Player 0 sets up on rows 0-2 and advances toward row 7; player 1 the reverse. */
export type Player = 0 | 1;

/**
 * Ranks in ascending strength. Flag and Spy are special-cased in `resolveChallenge`.
 * The numeric order among officers decides ordinary challenges.
 */
export enum Rank {
  Flag = 0,
  Private = 1,
  Sergeant = 2,
  SecondLieutenant = 3,
  FirstLieutenant = 4,
  Captain = 5,
  Major = 6,
  LieutenantColonel = 7,
  Colonel = 8,
  OneStarGeneral = 9,
  TwoStarGeneral = 10,
  ThreeStarGeneral = 11,
  FourStarGeneral = 12,
  FiveStarGeneral = 13,
  Spy = 14,
}

export interface RankInfo {
  rank: Rank;
  name: string;
  short: string;
  count: number;
  /** Image file name under /pieces/<branch>/ in the client. */
  art: string;
}

/** The 21 pieces each player owns, strongest first. */
export const RANKS: RankInfo[] = [
  { rank: Rank.FiveStarGeneral, name: '5-Star General', short: '5★G', count: 1, art: '5-star-general' },
  { rank: Rank.FourStarGeneral, name: '4-Star General', short: '4★G', count: 1, art: '4-star-general' },
  { rank: Rank.ThreeStarGeneral, name: '3-Star General', short: '3★G', count: 1, art: '3-star-general' },
  { rank: Rank.TwoStarGeneral, name: '2-Star General', short: '2★G', count: 1, art: '2-star-general' },
  { rank: Rank.OneStarGeneral, name: '1-Star General', short: '1★G', count: 1, art: '1-star-general' },
  { rank: Rank.Colonel, name: 'Colonel', short: 'COL', count: 1, art: 'colonel' },
  { rank: Rank.LieutenantColonel, name: 'Lieutenant Colonel', short: 'LTC', count: 1, art: 'lieutenant-colonel' },
  { rank: Rank.Major, name: 'Major', short: 'MAJ', count: 1, art: 'major' },
  { rank: Rank.Captain, name: 'Captain', short: 'CPT', count: 1, art: 'captain' },
  { rank: Rank.FirstLieutenant, name: '1st Lieutenant', short: '1LT', count: 1, art: '1st-lieutenant' },
  { rank: Rank.SecondLieutenant, name: '2nd Lieutenant', short: '2LT', count: 1, art: '2nd-lieutenant' },
  { rank: Rank.Sergeant, name: 'Sergeant', short: 'SGT', count: 1, art: 'sergeant' },
  { rank: Rank.Private, name: 'Private', short: 'PVT', count: 6, art: 'private' },
  { rank: Rank.Spy, name: 'Spy', short: 'SPY', count: 2, art: 'spy' },
  { rank: Rank.Flag, name: 'Flag', short: 'FLG', count: 1, art: 'flag' },
];

export const PIECES_PER_PLAYER = RANKS.reduce((n, r) => n + r.count, 0); // 21

export function rankInfo(rank: Rank): RankInfo {
  const info = RANKS.find((r) => r.rank === rank);
  if (!info) throw new Error(`Unknown rank ${rank}`);
  return info;
}

export interface Square {
  x: number;
  y: number;
}

export interface Piece {
  id: string;
  owner: Player;
  rank: Rank;
  x: number;
  y: number;
}

/** A piece as one player sees it: enemy ranks are hidden (null) until the game ends. */
export interface VisiblePiece {
  id: string;
  owner: Player;
  rank: Rank | null;
  x: number;
  y: number;
}

export type ChallengeOutcome = 'attacker' | 'defender' | 'split';

export type EndReason =
  'flag-captured' | 'flag-reached-far-row' | 'resigned' | 'draw-agreed' | 'timeout' | 'no-moves' | 'abandoned';

export type Phase = 'setup' | 'playing' | 'finished';

export interface MoveRecord {
  player: Player;
  pieceId: string;
  from: Square;
  to: Square;
  /** Rank of the moving piece. Secret: never sent to the other player before the game ends. */
  rank?: Rank;
  /** Server time of the move, epoch ms (missing on games saved before moves were timed). */
  at?: number;
  /** Present when the move was a challenge. */
  challenge?: {
    defenderId: string;
    outcome: ChallengeOutcome;
    /** Rank of the defending piece. Secret, like `rank`. */
    defenderRank?: Rank;
  };
}

export interface GameState {
  phase: Phase;
  pieces: Piece[];
  turn: Player;
  /** Player whose Flag sits on the far row next to an enemy and must survive one enemy turn. */
  pendingFlag: { player: Player; pieceId: string } | null;
  winner: Player | null; // null with phase 'finished' = draw
  endReason: EndReason | null;
  history: MoveRecord[];
}

/** Placement sent by a player during setup: rank per square. */
export interface Placement {
  rank: Rank;
  x: number;
  y: number;
}
