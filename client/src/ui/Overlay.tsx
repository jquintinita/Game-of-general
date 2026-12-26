import { useCallback, useState, type PointerEvent } from 'react';
import { CPU_CODE, useGame } from '../store.ts';
import { usePage } from '../page.ts';
import { LeaderboardPage, ProfilePage } from './Account.tsx';
import { Chat } from './Chat.tsx';
import { ConnectionBanner, Notices, UtilityButtons } from './common.tsx';
import { GameOver } from './GameOver.tsx';
import { useSoundEffects } from './hooks.ts';
import { HowToPlay } from './HowToPlay.tsx';
import { LoadingScreen } from './LoadingScreen.tsx';
import { Lobby } from './Lobby.tsx';
import { Lounge } from './Lounge.tsx';
import { PlayingHud } from './PlayingHud.tsx';
import { Settings } from './Settings.tsx';
import { SetupHud } from './SetupHud.tsx';
import { sfx } from './sound.ts';
import { TurnPhone } from './TurnPhone.tsx';
import { WaitingRoom } from './WaitingRoom.tsx';

export function Overlay() {
  const view = useGame((s) => s.view);
  // A game that starts meanwhile, such as a ranked match, comes first.
  const page = usePage();
  const [rules, setRules] = useState(false);
  const openRules = useCallback(() => setRules(true), []);
  const [settings, setSettings] = useState(false);
  const closeSettings = useCallback(() => setSettings(false), []);
  const closeRules = useCallback(() => setRules(false), []);
  useSoundEffects();

  const onPointerDown = (e: PointerEvent<HTMLDivElement>) => {
    const btn = (e.target as Element).closest?.('button');
    if (btn && !(btn as HTMLButtonElement).disabled) sfx.click();
  };

  let screen;
  if (!view && page === 'profile') screen = <ProfilePage />;
  else if (!view && page === 'leaderboard') screen = <LeaderboardPage />;
  else if (!view) screen = <Lobby onRules={openRules} />;
  else if (view.phase === 'waiting') screen = <WaitingRoom view={view} />;
  else if (view.phase === 'setup') screen = <SetupHud view={view} />;
  else if (view.phase === 'playing') screen = <PlayingHud view={view} />;
  else screen = <GameOver view={view} />;

  // Two people only: there is nobody to talk to in a game against the computer.
  const chat = view && view.phase !== 'waiting' && view.code !== CPU_CODE;

  return (
    <div
      className={`ui-root phase-${view?.phase ?? 'lobby'} ${chat ? 'has-chat' : ''}`}
      onPointerDownCapture={onPointerDown}
    >
      <ConnectionBanner />
      {screen}
      {chat && <Chat key={view.code} view={view} />}
      {(view ? view.phase === 'waiting' : page === 'lobby') && <Lounge />}
      <UtilityButtons onSettings={() => setSettings(true)} />
      <Notices />
      <LoadingScreen />
      <TurnPhone />
      {settings && (
        <Settings
          onClose={closeSettings}
          onRules={() => {
            closeSettings();
            openRules();
          }}
        />
      )}
      {rules && <HowToPlay onClose={closeRules} />}
    </div>
  );
}
