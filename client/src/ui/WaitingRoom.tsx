import type { RoomView } from '@gog/shared';
import { useLobby } from '../lobby.ts';
import { useGame } from '../store.ts';
import { ChatBar } from './Lounge.tsx';
import { themeInfo } from '../scene/themes.ts';

async function copyText(text: string) {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    // Fallback for insecure contexts / older browsers.
    const ta = document.createElement('textarea');
    ta.value = text;
    ta.style.position = 'fixed';
    ta.style.opacity = '0';
    document.body.appendChild(ta);
    ta.select();
    let ok = false;
    try {
      ok = document.execCommand('copy');
    } catch {
      ok = false;
    }
    ta.remove();
    return ok;
  }
}

export function WaitingRoom({ view }: { view: RoomView }) {
  const leave = useGame((s) => s.leave);
  const notify = useGame((s) => s.notify);
  const lobby = useLobby((s) => s.view);
  const invited = lobby?.sent.filter((i) => !i.declined).map((i) => i.name) ?? [];
  const link = `${location.origin}/?room=${view.code}`;

  const copy = async () => {
    if (await copyText(link)) notify('Invite link copied');
    else notify('Could not copy — share the code instead', 'error');
  };
  const canShare = typeof navigator.share === 'function';

  return (
    <div className="screen lobby">
      <div className="panel lobby-card waiting-card rise-in">
        <p className="eyebrow">Private room</p>
        <div className="room-code" aria-label={`Room code ${view.code.split('').join(' ')}`}>
          {view.code.split('').map((c, i) => (
            <span key={i}>{c}</span>
          ))}
        </div>
        <p className="muted">Send this code or the invite link to your opponent.</p>
        <p className="muted">
          Map: <strong>{themeInfo(view.map).name}</strong>
        </p>
        <div className="lobby-actions">
          <button className="btn btn-primary" onClick={copy}>
            Copy invite link
          </button>
          {canShare && (
            <button
              className="btn"
              onClick={() =>
                navigator.share({ title: 'Game of the Generals', text: 'Join my battle!', url: link }).catch(() => {})
              }
            >
              Share…
            </button>
          )}
        </div>
        <div className="queue">
          <div className="radar" aria-hidden="true">
            <span />
          </div>
          <p className="queue-text">
            {invited.length ? `Waiting for ${invited.join(', ')} to answer…` : 'Waiting for opponent…'}
          </p>
        </div>
        <ChatBar />
        <button className="btn btn-ghost" onClick={leave}>
          Leave
        </button>
      </div>
    </div>
  );
}
