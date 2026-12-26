import { create } from 'zustand';
import type { AccountRequest, AccountResponse, AccountView, AvatarId, LeaderboardRow, MapId } from '@gog/shared';
import { useViewMode } from './scene/viewMode.ts';
import { useGame } from './store.ts';

/** The signed-in player. The proof of who they are is a cookie this code cannot read. */
export interface AccountStore {
  /** Google client id, 'dev' for the local test sign-in, or null while accounts are off. */
  clientId: string | null;
  account: AccountView | null;
  /** The server has answered once. */
  ready: boolean;
  board: LeaderboardRow[] | null;
  busy: boolean;
  refresh(): Promise<void>;
  signIn(credential: string): Promise<boolean>;
  signOut(): Promise<void>;
  rename(name: string): Promise<boolean>;
  setAvatar(avatar: AvatarId): Promise<boolean>;
  setLobbyMap(map: MapId): Promise<boolean>;
  remove(): Promise<boolean>;
  loadBoard(): Promise<void>;
}

async function ask(body: AccountRequest): Promise<AccountResponse> {
  const res = await fetch('/api/game', {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return (await res.json()) as AccountResponse;
}

export const useAccount = create<AccountStore>((set) => {
  /** Sends a request the player is waiting for, and says so when it fails. */
  const act = async (body: AccountRequest): Promise<boolean> => {
    set({ busy: true });
    try {
      const res = await ask(body);
      if (!res.ok) {
        useGame.getState().notify(res.error, 'error');
        return false;
      }
      if (res.account !== undefined) apply(res.account);
      if (res.leaderboard) set({ board: res.leaderboard });
      return true;
    } catch {
      useGame.getState().notify('Connection problem, please try again', 'error');
      return false;
    } finally {
      set({ busy: false });
    }
  };
  const apply = (account: AccountView | null) => {
    set({ account });
    if (!account) return;
    // Every kind of game and the public chat use the account's name and commander.
    useGame.getState().setName(account.name);
    useGame.getState().setAvatar(account.avatar);
    useViewMode.getState().setLobbyMap(account.lobbyMap);
  };

  return {
    clientId: null,
    account: null,
    ready: false,
    board: null,
    busy: false,
    async refresh() {
      try {
        const res = await ask({ action: 'account' });
        if (!res.ok) return;
        set({ clientId: res.clientId ?? null, ready: true });
        apply(res.account ?? null);
      } catch {
        /* Guests can play without it; the next visit to the lobby asks again. */
      }
    },
    signIn: (credential) =>
      act({ action: 'signIn', credential, name: useGame.getState().name, avatar: useGame.getState().avatar }),
    async signOut() {
      await act({ action: 'signOut' });
    },
    rename: (name) => act({ action: 'rename', name }),
    setAvatar: (avatar) => act({ action: 'setAvatar', avatar }),
    setLobbyMap: (map) => act({ action: 'setLobbyMap', map }),
    remove: () => act({ action: 'deleteAccount' }),
    async loadBoard() {
      await act({ action: 'leaderboard' });
    },
  };
});
