import { AVATAR_IDS, type AvatarId } from '@gog/shared';

/** Display names for the commander-in-chief avatars. */
export const AVATAR_NAMES: Record<AvatarId, string> = {
  army: 'Army',
  navy: 'Navy',
  marines: 'Marines',
  airforce: 'Air Force',
};

export const avatarThumb = (a: AvatarId): string => `${import.meta.env.BASE_URL}avatars/${a}.webp`;

/** Pick your commander in chief: shown beside the board and to your opponent. */
export function AvatarPicker({
  value,
  onPick,
  disabled = false,
}: {
  value: AvatarId;
  onPick: (avatar: AvatarId) => void;
  disabled?: boolean;
}) {
  return (
    <div className="field">
      <span className="field-label">Your commander</span>
      <div className="avatar-pick" role="radiogroup" aria-label="Your commander">
        {AVATAR_IDS.map((a) => (
          <button
            key={a}
            role="radio"
            aria-checked={value === a}
            className={`avatar-opt ${value === a ? 'is-on' : ''}`}
            onClick={() => onPick(a)}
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
