/**
 * A help bubble next to a question or a choice: a small button that shows its text on hover, on keyboard focus and on a
 * tap, and closes with Escape. The text is the button's description, so a screen reader reads it with the button.
 */
import { useEffect, useId, useState, type ReactNode } from 'react';
import { Icon } from '@/shared/pixel/icons';

export function InfoTip({ label, children, className }: { label: string; children: ReactNode; className?: string }) {
  const id = useId();
  const [open, setOpen] = useState(false);
  const [pinned, setPinned] = useState(false);
  useEffect(() => {
    if (!open) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key !== 'Escape') return;
      setOpen(false);
      setPinned(false);
    };
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [open]);
  return (
    <span
      className={`tip ${className ?? ''} ${open ? 'open' : ''}`}
      onMouseEnter={() => setOpen(true)}
      onMouseLeave={() => pinned || setOpen(false)}
    >
      <button
        type="button"
        className="tip-button"
        aria-label={label}
        aria-describedby={id}
        onFocus={() => setOpen(true)}
        onBlur={() => {
          setOpen(false);
          setPinned(false);
        }}
        onClick={(event) => {
          event.preventDefault();
          event.stopPropagation();
          setPinned(!pinned);
          setOpen(!pinned);
        }}
      >
        <Icon name="question" size={12} />
      </button>
      <span role="tooltip" id={id} className="tip-bubble" hidden={!open}>
        {children}
      </span>
    </span>
  );
}

/** The badge of the answer the guild advises; the choice's own bubble says why. */
export function Recommended({ children = 'Recommandé' }: { children?: ReactNode }) {
  return (
    <span className="recommended">
      <Icon name="spark" size={11} /> {children}
    </span>
  );
}
