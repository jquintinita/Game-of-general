import { useCallback, useState, type PointerEvent } from 'react';
import { useGame } from '../store.ts';
import { ConnectionBanner, Notices, UtilityButtons } from './common.tsx';
import { GameOver } from './GameOver.tsx';
import { useSoundEffects } from './hooks.ts';
import { HowToPlay } from './HowToPlay.tsx';
import { Lobby } from './Lobby.tsx';
import { PlayingHud } from './PlayingHud.tsx';
import { SetupHud } from './SetupHud.tsx';
import { sfx } from './sound.ts';
import { WaitingRoom } from './WaitingRoom.tsx';

export function Overlay() {
  const view = useGame((s) => s.view);
  const [rules, setRules] = useState(false);
  const openRules = useCallback(() => setRules(true), []);
  const closeRules = useCallback(() => setRules(false), []);
  useSoundEffects();

  const onPointerDown = (e: PointerEvent<HTMLDivElement>) => {
    const btn = (e.target as Element).closest?.('button');
    if (btn && !(btn as HTMLButtonElement).disabled) sfx.click();
  };

  let screen;
  if (!view) screen = <Lobby onRules={openRules} />;
  else if (view.phase === 'waiting') screen = <WaitingRoom view={view} />;
  else if (view.phase === 'setup') screen = <SetupHud view={view} />;
  else if (view.phase === 'playing') screen = <PlayingHud view={view} />;
  else screen = <GameOver view={view} />;

  return (
    <div className={`ui-root phase-${view?.phase ?? 'lobby'}`} onPointerDownCapture={onPointerDown}>
      <ConnectionBanner />
      {screen}
      <UtilityButtons onRules={openRules} />
      <Notices />
      {rules && <HowToPlay onClose={closeRules} />}
    </div>
  );
}
