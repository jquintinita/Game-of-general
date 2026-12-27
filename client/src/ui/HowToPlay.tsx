import { MOVE_SECONDS, RANKS, Rank, SETUP_SECONDS } from '@gog/shared';
import { Modal, PieceImg } from './common.tsx';

function note(rank: Rank) {
  switch (rank) {
    case Rank.Spy:
      return 'Eliminates every officer from Sergeant up, including Generals. Loses to a Private.';
    case Rank.Private:
      return 'Lowest rank, but eliminates the Spy.';
    case Rank.Flag:
      return 'Captured by any piece. Protect it at all costs.';
    case Rank.FiveStarGeneral:
      return 'Highest officer. Falls only to a Spy.';
    default:
      return '';
  }
}

export function HowToPlay({ onClose }: { onClose: () => void }) {
  return (
    <Modal title="How to play" onClose={onClose} wide="full">
      <section className="rules">
        <p className="lede">
          Two armies face each other on a <b>9 × 8</b> board. Each commander has <b>21 pieces</b> whose ranks stay
          hidden from the enemy. Wit, bluff and memory win the war.
        </p>

        <div className="rules-cols">
          <div>
            <h3>Setup</h3>
            <p>
              Arrange your pieces anywhere in your <b>3 home rows</b>. You have {SETUP_SECONDS / 60} minutes; if time
              runs out, your army is deployed at random.
            </p>

            <h3>Moving</h3>
            <p>
              Players alternate turns. Move one piece <b>one square</b> forward, backward, left or right — never
              diagonally. You have {MOVE_SECONDS} seconds per move or you lose the game.
            </p>
          </div>
          <div>
            <h3>Challenges</h3>
            <p>
              Moving onto an enemy piece starts a challenge. The arbiter decides it secretly — only the result is
              revealed:
            </p>
            <ul>
              <li>The higher rank wins and stays; the lower rank is removed.</li>
              <li>Equal ranks: both pieces are removed.</li>
              <li>The Spy eliminates every officer from Sergeant up, Generals included.</li>
              <li>A Private eliminates the Spy.</li>
              <li>Any piece captures the Flag. A Flag attacking the enemy Flag wins.</li>
              <li>A Flag attacking any other piece is lost, and the game with it.</li>
            </ul>
          </div>
          <div>
            <h3>Victory</h3>
            <ul>
              <li>Capture the enemy Flag, or</li>
              <li>
                Bring your Flag to the far row. If an enemy piece is adjacent when it arrives, your Flag must survive
                one enemy turn.
              </li>
              <li>A draw can be offered and accepted at any time. Resigning concedes the game.</li>
            </ul>
          </div>
        </div>

        <h3>Ranks</h3>
        <p className="muted small ranks-note">Listed strongest first. The Spy and Flag follow special rules.</p>
        <div className="ranks-table" role="table">
          {RANKS.map((r) => (
            <div className="rank-row" role="row" key={r.rank}>
              <PieceImg art={r.art} alt={r.name} className="rank-img" />
              <div className="rank-name" role="cell">
                <span>{r.name}</span>
                {note(r.rank) && <small>{note(r.rank)}</small>}
              </div>
              <div className="rank-count" role="cell">
                ×{r.count}
              </div>
            </div>
          ))}
        </div>
      </section>
    </Modal>
  );
}
