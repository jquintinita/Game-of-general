import { Pool, types } from 'pg';

type Row = Record<string, any>;
export interface Sql {
  query(text: string, params?: unknown[]): Promise<Row[]>;
}
/** The permanent database: accounts, ratings and finished ranked games. */
export interface Db extends Sql {
  /** Runs `fn` in one transaction; anything thrown undoes it all. */
  tx<T>(fn: (sql: Sql) => Promise<T>): Promise<T>;
}

/** Only additions: a change to an existing table goes in a new statement at the end. */
const SCHEMA = `
create table if not exists players (
  id uuid primary key default gen_random_uuid(),
  google_id text not null unique,
  name text not null,
  rating integer not null default 1200,
  wins integer not null default 0,
  losses integer not null default 0,
  draws integer not null default 0,
  blocked_until timestamptz,
  created_at timestamptz not null default now()
);
create unique index if not exists players_name on players (lower(name));
create index if not exists players_rating on players (rating desc);
create table if not exists sessions (
  token_hash text primary key,
  player_id uuid not null references players(id) on delete cascade,
  expires_at timestamptz not null
);
create index if not exists sessions_player on sessions (player_id);
create table if not exists matches (
  id uuid primary key,
  player0 uuid references players(id) on delete set null,
  player1 uuid references players(id) on delete set null,
  name0 text not null,
  name1 text not null,
  winner smallint,
  end_reason text not null,
  counted boolean not null default false,
  before0 integer not null default 0,
  before1 integer not null default 0,
  after0 integer not null default 0,
  after1 integer not null default 0,
  early_quit boolean not null default false,
  map text not null,
  first_player smallint not null,
  setups jsonb not null,
  moves jsonb not null,
  started_at timestamptz not null,
  ended_at timestamptz not null
);
create index if not exists matches_player0 on matches (player0, ended_at desc);
create index if not exists matches_player1 on matches (player1, ended_at desc);
alter table players add column if not exists avatar text not null default 'army';
alter table players add column if not exists lobby_map text not null default 'classic';
`;
/** Any fixed number: makes two servers starting together create the tables one after the other. */
const SCHEMA_LOCK = 712_001;

/** Creates missing tables before the first query of this server instance. */
function withSchema(raw: Db, create: () => Promise<unknown>): Db {
  let ready: Promise<unknown> | null = null;
  const prepare = () =>
    (ready ??= create().catch((e) => {
      ready = null; // try again on the next request
      throw e;
    }));
  return {
    query: async (text, params) => (await prepare(), raw.query(text, params)),
    tx: async (fn) => (await prepare(), raw.tx(fn)),
  };
}

export function postgresDb(url: string): Db {
  types.setTypeParser(types.builtins.INT8, Number);
  const pool = new Pool({
    connectionString: url,
    max: 3,
    idleTimeoutMillis: 10_000,
    connectionTimeoutMillis: 3000,
    query_timeout: 3000,
  });
  // An idle connection closed by the database is not an error for anyone.
  pool.on('error', (e) => console.warn('Database connection closed:', e.message));
  const raw: Db = {
    query: async (text, params) => (await pool.query(text, params)).rows,
    async tx(fn) {
      const client = await pool.connect();
      try {
        await client.query('begin');
        const out = await fn({ query: async (text, params) => (await client.query(text, params)).rows });
        await client.query('commit');
        client.release();
        return out;
      } catch (e) {
        await client.query('rollback').then(
          () => client.release(),
          (broken) => client.release(broken),
        );
        throw e;
      }
    },
  };
  return withSchema(raw, () =>
    raw.tx(async (sql) => {
      await sql.query('select pg_advisory_xact_lock($1)', [SCHEMA_LOCK]);
      await sql.query(SCHEMA);
    }),
  );
}

/** Postgres inside this process, for tests and local play. Nothing is kept. */
export async function memoryDb(): Promise<Db> {
  const { PGlite } = await import('@electric-sql/pglite');
  const lite = new PGlite();
  return withSchema(
    {
      query: async (text, params) => (await lite.query<Row>(text, params as any[])).rows,
      tx: (fn) =>
        lite.transaction((t) =>
          fn({ query: async (text, params) => (await t.query<Row>(text, params as any[])).rows }),
        ) as Promise<any>,
    },
    () => lite.exec(SCHEMA),
  );
}
