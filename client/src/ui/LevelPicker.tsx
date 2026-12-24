import { DIFFICULTIES, type Difficulty } from '@gog/shared';
import { useGame } from '../store.ts';
import { Modal } from './common.tsx';

const LEVELS: Record<Difficulty, { name: string; stars: number; text: string }> = {
  easy: { name: 'Easy', stars: 1, text: 'Makes mistakes and forgets what it learned. Good for a first game.' },
  normal: { name: 'Normal', stars: 2, text: 'Guards its Flag and remembers your challenges.' },
  hard: { name: 'Hard', stars: 3, text: 'Works out your ranks and plans ahead.' },
};

/** How well the computer should play. Picking a level starts the game. */
export function LevelPicker({ onPick, onClose }: { onPick: (level: Difficulty) => void; onClose: () => void }) {
  const last = useGame((s) => s.level);
  return (
    <Modal title="Play vs computer" onClose={onClose}>
      <div className="level-list">
        {DIFFICULTIES.map((id) => (
          <button
            key={id}
            className={`level-card ${last === id ? 'is-on' : ''}`}
            onClick={() => onPick(id)}
            autoFocus={last === id}
          >
            <span className="level-stars" aria-hidden="true">
              {'★'.repeat(LEVELS[id].stars)}
              <i>{'★'.repeat(3 - LEVELS[id].stars)}</i>
            </span>
            <span className="level-name">{LEVELS[id].name}</span>
            <span className="level-text">{LEVELS[id].text}</span>
          </button>
        ))}
      </div>
      <p className="muted small">The computer never sees your hidden ranks, on any level.</p>
    </Modal>
  );
}
