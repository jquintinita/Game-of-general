import { AVATAR_IDS, type AvatarId } from '@gog/shared';
import { useGame } from '../store.ts';

/** Display names for the commander-in-chief avatars. */
export const AVATAR_NAMES: Record<AvatarId, string> = {
  army: 'Army',
  navy: 'Navy',
  marines: 'Marines',
  airforce: 'Air Force',
};

export const avatarThumb = (a: AvatarId): string => `${import.meta.env.BASE_URL}avatars/${a}.webp`;

/** Pick your commander in chief: shown beside the board and to your opponent. */
export function AvatarPicker({ disabled = false }: { disabled?: boolean }) {
  const avatar = useGame((s) => s.avatar);
  const setAvatar = useGame((s) => s.setAvatar);
  return (
    <div className="field">
      <span className="field-label">Your commander</span>
      <div className="avatar-pick" role="radiogroup" aria-label="Your commander">
        {AVATAR_IDS.map((a) => (
          <button
            key={a}
            role="radio"
            aria-checked={avatar === a}
            className={`avatar-opt ${avatar === a ? 'is-on' : ''}`}
            onClick={() => setAvatar(a)}
            disabled={disabled}
          >
            <img src={avatarThumb(a)} alt="" />
            <span>{AVATAR_NAMES[a]}</span>
          </button>
        ))}
      </div>
    </div>
  );
}
