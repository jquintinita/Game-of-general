import { useAmbienceVolume, useMusicVolume } from './ambience.ts';
import { Modal } from './common.tsx';
import { useEffectsVolume, useMuted } from './hooks.ts';
import { LABEL_SIZE_MAX, LABEL_SIZE_MIN, useViewMode } from '../scene/viewMode.ts';

function Check({ label, checked, onChange }: { label: string; checked: boolean; onChange: () => void }) {
  return (
    <label className="setting-check">
      <span>{label}</span>
      <input type="checkbox" checked={checked} onChange={onChange} />
    </label>
  );
}

function Slider({
  label,
  value,
  onChange,
  min = 0,
  max = 1,
  step = 0.01,
  disabled,
}: {
  label: string;
  value: number;
  onChange: (value: number) => void;
  min?: number;
  max?: number;
  step?: number;
  disabled?: boolean;
}) {
  return (
    <label className="setting-slider">
      <span>
        {label} <span className="setting-value">{Math.round(value * 100)}%</span>
      </span>
      <input
        type="range"
        min={min}
        max={max}
        step={step}
        value={value}
        disabled={disabled}
        onChange={(e) => onChange(Number(e.target.value))}
      />
    </label>
  );
}

/** Sound, music and what shows on the board. The choices stay in this browser. */
export function Settings({ onClose, onRules }: { onClose: () => void; onRules: () => void }) {
  const [muted, setMuted] = useMuted();
  const [ambience, setAmbience] = useAmbienceVolume();
  const [music, setMusic] = useMusicVolume();
  const [effects, setEffects] = useEffectsVolume();
  const { labels, moves, labelSize, toggleLabels, toggleMoves, setLabelSize } = useViewMode();
  // Turning a volume up says that the player wants to hear it.
  const volume = (set: (v: number) => void) => (v: number) => {
    set(v);
    if (muted && v > 0) setMuted(false);
  };
  return (
    <Modal
      title="Settings"
      onClose={onClose}
      wide
      footer={
        <button className="btn" onClick={onRules}>
          How to play
        </button>
      }
    >
      <div className="settings">
        <section>
          <h3 className="field-label">Sound</h3>
          <Check label="Sound on" checked={!muted} onChange={() => setMuted(!muted)} />
          <Slider label="Music" value={music} onChange={volume(setMusic)} />
          <Slider label="Map sound" value={ambience} onChange={volume(setAmbience)} />
          <Slider label="Game sounds" value={effects} onChange={volume(setEffects)} />
        </section>
        <section>
          <h3 className="field-label">Battle</h3>
          <Check label="Show the list of moves" checked={moves} onChange={toggleMoves} />
          <Check label="Show rank labels" checked={labels} onChange={toggleLabels} />
          <Slider
            label="Label size"
            value={labelSize}
            onChange={setLabelSize}
            min={LABEL_SIZE_MIN}
            max={LABEL_SIZE_MAX}
            step={0.1}
            disabled={!labels}
          />
        </section>
      </div>
    </Modal>
  );
}
