import { useState } from 'react';

import { useSnackbar } from '../context/SnackbarContext.jsx';
import { shareText } from '../services/share.js';
import Icon from './Icon.jsx';

const NOTE = {
  copied: 'Copied — paste it into WhatsApp · कॉपी हो गया, व्हाट्सऐप में पेस्ट करें',
  failed: 'Could not share · साझा नहीं हो सका',
};

/**
 * "Share": opens the phone's share sheet with the text, or copies it where
 * there is no sheet, and says which happened. Pass `hi={null}` when the label
 * is already in the reader's language.
 */
export default function ShareButton({
  text,
  title,
  label = 'Share',
  hi = 'साझा करें',
  className = 'btn-ghost',
}) {
  const { show } = useSnackbar();
  const [busy, setBusy] = useState(false);
  const name = hi ? `${label} · ${hi}` : label;

  const onClick = async () => {
    if (busy) return;
    setBusy(true);
    const result = await shareText({ title, text });
    setBusy(false);
    if (result === 'copied') show(NOTE.copied);
    if (result === 'failed') show(NOTE.failed, { tone: 'error' });
  };

  return (
    <button
      type="button"
      onClick={onClick}
      disabled={busy}
      aria-label={name}
      title={name}
      className={className}
      data-testid="share"
    >
      <Icon name="share" className="h-4 w-4" />
      <span>
        {label}
        {hi && (
          <span lang="hi" className="font-normal">
            {' '}
            · {hi}
          </span>
        )}
      </span>
    </button>
  );
}
