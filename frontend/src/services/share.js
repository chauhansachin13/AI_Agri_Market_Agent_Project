/**
 * Sharing a price or an answer the way people here pass them on: into a
 * WhatsApp group, a message or a note. A phone's share sheet does that; where
 * there is none, or it refuses plain text, the text goes to the clipboard to
 * paste. Returns what happened, so the caller can say so.
 */
export async function shareText({ title, text }) {
  if (typeof navigator === 'undefined') return 'failed';
  if (typeof navigator.share === 'function') {
    try {
      await navigator.share({ title, text });
      return 'shared';
    } catch (error) {
      if (error?.name === 'AbortError') return 'cancelled'; // closed the sheet
      // Fall through to the clipboard.
    }
  }
  try {
    await navigator.clipboard.writeText(text);
    return 'copied';
  } catch {
    return 'failed';
  }
}

const rupees = (value) =>
  new Intl.NumberFormat('en-IN', { maximumFractionDigits: 0 }).format(Number(value) || 0);

const niceDate = (iso) => {
  const date = new Date(iso);
  return Number.isNaN(date.getTime())
    ? String(iso || '')
    : date.toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' });
};

/**
 * A price board as a short message: the crop and place, then the best few
 * mandis with their price per quintal, and where the numbers came from.
 */
export function priceBoardText({ crop, cropHi, state, district, records, live }) {
  const top = [...records]
    .sort((a, b) => b.modal_price - a.modal_price)
    .slice(0, 5);
  const place = district ? `${district}, ${state}` : state;
  const day = top[0]?.arrival_date ? ` · ${niceDate(top[0].arrival_date)}` : '';
  const lines = [
    `${crop}${cropHi && cropHi !== crop ? ` · ${cropHi}` : ''} — ${place}`,
    `मंडी भाव · Mandi prices${day}`,
    '',
    ...top.map(
      (record, index) =>
        `${index + 1}. ${record.market} (${record.district}): ₹${rupees(record.modal_price)}/qtl` +
        ` · ₹${((Number(record.modal_price) || 0) / 100).toFixed(2)}/kg`,
    ),
    '',
    live ? 'Source: Agmarknet, via Agri Market AI' : 'Reference data (not live), via Agri Market AI',
  ];
  return lines.join('\n');
}

/** A trend summary as a short message. */
export function trendText({ crop, cropHi, place, latest, direction, ahead, days }) {
  const lines = [
    `${crop}${cropHi && cropHi !== crop ? ` · ${cropHi}` : ''} — ${place}`,
    `₹${rupees(latest.modal_price)}/qtl on ${niceDate(latest.date)}`,
  ];
  if (direction) lines.push(`Trend: ${direction}`);
  if (ahead) lines.push(`In ${days} days, about ₹${rupees(ahead)}/qtl (a forecast, not a promise)`);
  lines.push('', 'From Agri Market AI');
  return lines.join('\n');
}
