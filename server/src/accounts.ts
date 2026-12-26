import { createHash, randomBytes } from 'node:crypto';
import {
  PAIR_LIMIT,
  QUIT_MEMORY_MS,
  START_RATING,
  Room as R,
  cleanAvatar,
  cleanMap,
  cleanPublicText,
  isEarlyQuit,
  isAvatarId,
  isMapId,
  quitBlockMs,
  rate,
  type AccountRequest,
  type AccountResponse,
  type AccountView,
  type LeaderboardRow,
  type RecentMatch,
  type RoomData,
} from '@gog/shared';
import { memoryDb, postgresDb, type Db, type Sql } from './db.ts';
import { ApiError } from './error.ts';
import { googleVerifier, type VerifyCredential } from './google.ts';
import type { Store } from './store.ts';

const SESSION_DAYS = 60;
const RECENT = 10;
const BOARD_SIZE = 50;
const ACTIONS = ['account', 'signIn', 'signOut', 'rename', 'setAvatar', 'setLobbyMap', 'leaderboard', 'deleteAccount'];

/** The signed-in player behind a request. */
export interface Player {
  id: string;
  name: string;
  rating: number;
  /** No ranked games before this time (epoch ms), after quitting one early. */
  blockedUntil: number | null;
}

/** `session` is set when the browser's cookie must change: a new secret, or null to clear it. */
export type AccountReply = { response: AccountResponse; session?: string | null };

const hash = (secret: string) => createHash('sha256').update(secret).digest('hex');
/** `blocked_until` as epoch ms. */
const BLOCKED = '(extract(epoch from blocked_until) * 1000)::float8';
const played = 'wins + losses + draws > 0';

export class Accounts {
  constructor(
    private readonly db: Db,
    private readonly verify: VerifyCredential,
    /** Google client id shown to browsers ('dev' for local test sign-in). */
    private readonly clientId: string,
    private readonly store: Store,
    private readonly now: () => number = Date.now,
  ) {}

  static handles(input: unknown): input is AccountRequest {
    return ACTIONS.includes((input as { action?: string } | null)?.action ?? '');
  }

  async handle(input: AccountRequest, session: string | null): Promise<AccountReply> {
    try {
      return await this.dispatch(input, session);
    } catch (e) {
      if (e instanceof ApiError) return { response: { ok: false, error: e.message } };
      console.error(e);
      return { response: { ok: false, error: 'Server error, please try again' } };
    }
  }

  private async dispatch(req: AccountRequest, session: string | null): Promise<AccountReply> {
    if (req.action === 'signIn') return this.signIn(String(req.credential ?? ''), req.name, req.avatar);
    const me = await this.player(session);
    switch (req.action) {
      case 'account':
        return {
          response: { ok: true, clientId: this.clientId, account: me ? await this.view(me.id) : null },
          ...(session && !me ? { session: null } : {}),
        };
      case 'leaderboard':
        return { response: { ok: true, leaderboard: await this.leaderboard(me) } };
      case 'signOut':
        if (session) await this.db.query('delete from sessions where token_hash = $1', [hash(session)]);
        return { response: { ok: true, account: null }, session: null };
    }
    if (!me) throw new ApiError('Please sign in first');
    if (req.action === 'rename') {
      const name = accountName(req.name);
      if (!name) throw new ApiError('Use 3 to 20 letters or numbers, and no bad words');
      if (!(await this.setName(me.id, name))) throw new ApiError('That name is taken');
      return { response: { ok: true, account: await this.view(me.id) } };
    }
    if (req.action === 'setAvatar') {
      if (!isAvatarId(req.avatar)) throw new ApiError('Please choose another commander');
      await this.db.query('update players set avatar = $2 where id = $1', [me.id, req.avatar]);
      return { response: { ok: true, account: await this.view(me.id) } };
    }
    if (req.action === 'setLobbyMap') {
      if (!isMapId(req.map)) throw new ApiError('Please choose another map');
      await this.db.query('update players set lobby_map = $2 where id = $1', [me.id, req.map]);
      return { response: { ok: true, account: await this.view(me.id) } };
    }
    // Finished games stay for the other player's record, without this player's name.
    await this.db.tx(async (sql) => {
      await sql.query(`update matches set name0 = 'Deleted player' where player0 = $1`, [me.id]);
      await sql.query(`update matches set name1 = 'Deleted player' where player1 = $1`, [me.id]);
      await sql.query('delete from players where id = $1', [me.id]);
    });
    return { response: { ok: true, account: null }, session: null };
  }

  private async signIn(credential: string, wanted: string, avatar: unknown): Promise<AccountReply> {
    const googleId = await this.verify(credential);
    if (!googleId) throw new ApiError('Google sign-in failed, please try again');
    // Each token signs in once, so a copied one is useless.
    if (!(await this.store.setNX(`gog:used:${hash(credential)}`, '1', 2 * 60 * 60 * 1000))) {
      throw new ApiError('Please sign in again');
    }
    const [known] = await this.db.query('select id from players where google_id = $1', [googleId]);
    const id: string = known?.id ?? (await this.create(googleId, wanted, cleanAvatar(avatar)));
    const secret = randomBytes(32).toString('base64url');
    const expires = new Date(this.now() + SESSION_DAYS * 24 * 60 * 60 * 1000).toISOString();
    await this.db.query('delete from sessions where expires_at < $1', [new Date(this.now()).toISOString()]);
    await this.db.query('insert into sessions (token_hash, player_id, expires_at) values ($1, $2, $3)', [
      hash(secret),
      id,
      expires,
    ]);
    return { response: { ok: true, account: await this.view(id) }, session: secret };
  }

  /** A new player keeps the name from the lobby if it is free, or gets it with a number. */
  private async create(googleId: string, wanted: string, avatar: string): Promise<string> {
    const base = accountName(wanted) ?? 'Soldier';
    for (let i = 0; i < 8; i++) {
      const name =
        i === 0 && base !== 'Soldier' ? base : `${base.slice(0, 15)}${randomBytes(4).readUInt32BE() % 100000}`;
      const [made] = await this.db.query(
        'insert into players (google_id, name, rating, avatar) values ($1, $2, $3, $4) on conflict do nothing returning id',
        [googleId, name, START_RATING, avatar],
      );
      if (made) return made.id;
      const [known] = await this.db.query('select id from players where google_id = $1', [googleId]);
      if (known) return known.id; // signed in twice at the same moment
    }
    throw new ApiError('Could not make your account, please try again');
  }

  private async setName(id: string, name: string): Promise<boolean> {
    const rows = await this.db.query(
      `update players set name = $2 where id = $1
        and not exists (select 1 from players where lower(name) = lower($2) and id <> $1) returning id`,
      [id, name],
    );
    return rows.length > 0;
  }

  async player(session: string | null): Promise<Player | null> {
    if (!session) return null;
    const [row] = await this.db.query(
      `select p.id, p.name, p.rating, ${BLOCKED} as "blockedUntil" from sessions s join players p on p.id = s.player_id
        where s.token_hash = $1 and s.expires_at > $2`,
      [hash(session), new Date(this.now()).toISOString()],
    );
    return row ? { ...(row as Player), blockedUntil: this.stillBlocked(row.blockedUntil) } : null;
  }

  private stillBlocked(until: number | null): number | null {
    return until !== null && until > this.now() ? until : null;
  }

  private async view(id: string): Promise<AccountView> {
    const [[p], games] = await Promise.all([
      this.db.query(
        `select name, avatar, lobby_map, rating, wins, losses, draws, ${BLOCKED} as blocked,
          case when ${played} then
            (select count(*)::int + 1 from players o where o.rating > p.rating and o.wins + o.losses + o.draws > 0)
          end as place
          from players p where id = $1`,
        [id],
      ),
      this.db.query(
        `select id, player0 = $1 as first, name0, name1, winner, end_reason, counted,
          before0, before1, after0, after1, (extract(epoch from ended_at) * 1000)::float8 as at
          from matches where player0 = $1 or player1 = $1 order by ended_at desc limit ${RECENT}`,
        [id],
      ),
    ]);
    if (!p) throw new ApiError('Please sign in first');
    const recent = games.map((g): RecentMatch => {
      const me = g.first ? 0 : 1;
      return {
        id: g.id,
        opponent: me === 0 ? g.name1 : g.name0,
        result: g.winner === null ? 'draw' : g.winner === me ? 'win' : 'loss',
        endReason: g.end_reason,
        change: g[`after${me}`] - g[`before${me}`],
        counted: g.counted,
        at: g.at,
      };
    });
    return {
      name: p.name,
      avatar: p.avatar,
      lobbyMap: cleanMap(p.lobby_map),
      rating: p.rating,
      wins: p.wins,
      losses: p.losses,
      draws: p.draws,
      place: p.place,
      blockedUntil: this.stillBlocked(p.blocked),
      recent,
    };
  }

  private async leaderboard(me: Player | null): Promise<LeaderboardRow[]> {
    const rows = await this.db.query(
      `select id, name, avatar, rating, wins, losses, draws, (rank() over (order by rating desc))::int as place
        from players where ${played} order by rating desc, name limit ${BOARD_SIZE}`,
    );
    return rows.map(({ id, ...r }) => ({ ...r, you: id === me?.id }) as LeaderboardRow);
  }

  /**
   * Saves a finished ranked game and moves both players' points, once: doing it again for
   * the same game only reads back what was saved.
   */
  async record(room: RoomData): Promise<R.RankedResult> {
    const { ranked, game, seats } = room;
    const [a, b] = seats;
    if (!ranked || !game || !a?.account || !b?.account || !game.endReason)
      throw new Error('Not a finished ranked game');
    const ids = [a.account.id, b.account.id];
    const ended = new Date(this.now()).toISOString();
    return this.db.tx(async (sql) => {
      // Locked in one order, so two games of the same players wait for each other instead of clashing.
      const found = await sql.query(
        'select id, name, rating from players where id = any($1::uuid[]) order by id for update',
        [ids],
      );
      const [p0, p1] = ids.map((id) => found.find((p) => p.id === id));
      const [made] = await sql.query(
        `insert into matches (id, player0, player1, name0, name1, winner, end_reason, map, first_player, setups, moves,
          started_at, ended_at) values ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13)
          on conflict do nothing returning id`,
        [
          ranked.matchId,
          p0?.id ?? null,
          p1?.id ?? null,
          p0?.name ?? 'Deleted player',
          p1?.name ?? 'Deleted player',
          game.winner,
          game.endReason,
          room.map ?? 'classic',
          room.firstPlayer,
          JSON.stringify([a.setup, b.setup]),
          JSON.stringify(game.history),
          new Date(ranked.startedAt).toISOString(),
          ended,
        ],
      );
      if (!made) return this.saved(sql, ranked.matchId);
      const before: [number, number] = [p0?.rating ?? a.account!.rating, p1?.rating ?? b.account!.rating];
      const counted = !!p0 && !!p1 && (await this.countedToday(sql, ids)) < PAIR_LIMIT;
      const score = game.winner === null ? 0.5 : game.winner === 0 ? 1 : 0;
      const after = counted ? rate(before[0], before[1], score) : before;
      await sql.query(
        'update matches set counted = $2, before0 = $3, before1 = $4, after0 = $5, after1 = $6 where id = $1',
        [ranked.matchId, counted, ...before, ...after],
      );
      if (counted) {
        for (const i of [0, 1] as const) {
          const column = game.winner === null ? 'draws' : game.winner === i ? 'wins' : 'losses';
          await sql.query(`update players set rating = $2, ${column} = ${column} + 1 where id = $1`, [
            ids[i],
            after[i],
          ]);
        }
      }
      const blockedUntil: [number | null, number | null] = [null, null];
      if (game.winner !== null && isEarlyQuit(game.endReason!, game.history.length)) {
        const quitter = game.winner === 0 ? 1 : 0;
        if (found.some((p) => p.id === ids[quitter])) {
          const until = this.now() + quitBlockMs(await this.earlyQuits(sql, ids[quitter]));
          blockedUntil[quitter] = until;
          await sql.query('update players set blocked_until = $2 where id = $1', [
            ids[quitter],
            new Date(until).toISOString(),
          ]);
          await sql.query('update matches set early_quit = true where id = $1', [ranked.matchId]);
        }
      }
      return { counted, before, after, blockedUntil };
    });
  }

  /** How many ranked games this player quit early lately. */
  private async earlyQuits(sql: Sql, id: string): Promise<number> {
    const [row] = await sql.query(
      `select count(*)::int as n from matches where early_quit and ended_at > $2
        and ((player0 = $1 and winner = 1) or (player1 = $1 and winner = 0))`,
      [id, new Date(this.now() - QUIT_MEMORY_MS).toISOString()],
    );
    return row.n;
  }

  private async countedToday(sql: Sql, [a, b]: string[]): Promise<number> {
    const since = new Date(this.now() - 24 * 60 * 60 * 1000).toISOString();
    const [row] = await sql.query(
      `select count(*)::int as n from matches where counted and ended_at > $3
        and ((player0 = $1 and player1 = $2) or (player0 = $2 and player1 = $1))`,
      [a, b, since],
    );
    return row.n;
  }

  private async saved(sql: Sql, matchId: string): Promise<R.RankedResult> {
    const [m] = await sql.query('select counted, before0, before1, after0, after1 from matches where id = $1', [
      matchId,
    ]);
    return {
      counted: m.counted,
      before: [m.before0, m.before1],
      after: [m.after0, m.after1],
      blockedUntil: [null, null],
    };
  }
}

/** A name others will see, or null if it cannot be used. */
function accountName(raw: unknown): string | null {
  const name = typeof raw === 'string' && raw.trim() ? R.cleanName(raw).replace(/\s+/g, ' ') : '';
  if (name.length < 3 || /^deleted player$/i.test(name) || cleanPublicText(name) !== name) return null;
  return name;
}

/**
 * Accounts need a database and a Google client id. Without them the game still runs, with guest
 * play only. A local server gets a throwaway database and a test sign-in instead.
 */
export async function accountsFromEnv(store: Store, env: NodeJS.ProcessEnv = process.env): Promise<Accounts | null> {
  const url = env.DATABASE_URL ?? env.POSTGRES_URL;
  const clientId = env.GOOGLE_CLIENT_ID;
  if (url && clientId) return new Accounts(postgresDb(url), googleVerifier(clientId), clientId, store);
  if (env.VERCEL || env.NODE_ENV === 'production') return null;
  const testSignIn: VerifyCredential = async (c) => (c.startsWith('dev:') ? c.split('#')[0] : null);
  return new Accounts(await memoryDb(), testSignIn, 'dev', store);
}
