import { Suspense } from 'react';
import { GameScene } from './scene/GameScene.tsx';
import { Overlay } from './ui/Overlay.tsx';

export function App() {
  return (
    <div className="app">
      <Suspense fallback={<div className="loading">Loading battlefield…</div>}>
        <GameScene />
      </Suspense>
      <Overlay />
    </div>
  );
}
