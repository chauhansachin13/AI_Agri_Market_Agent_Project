import { useCallback, useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';

import Icon from '../components/Icon.jsx';
import PageHeader from '../components/PageHeader.jsx';
import { CropSelect } from '../components/Pickers.jsx';
import SignInPrompt from '../components/SignInPrompt.jsx';
import useCatalog from '../hooks/useCatalog.js';
import * as api from '../services/api.js';
import { useAuth } from '../context/AuthContext.jsx';
import { useSnackbar } from '../context/SnackbarContext.jsx';
import { stagger } from '../motion/stagger.js';

const STATUS = {
  active: { en: 'Watching', hi: 'देख रहे हैं', className: 'chip-mandi' },
  triggered: { en: 'Price reached', hi: 'भाव पहुँचा', className: 'chip-harvest' },
  paused: { en: 'Paused', hi: 'रुका हुआ', className: 'chip-neutral' },
};

const DIRECTIONS = [
  { value: 'above', icon: 'arrowUp', en: 'At or above', hi: 'इससे ऊपर' },
  { value: 'below', icon: 'arrowDown', en: 'At or below', hi: 'इससे नीचे' },
];

const rupees = (value) =>
  typeof value === 'number'
    ? `₹${new Intl.NumberFormat('en-IN', { maximumFractionDigits: 0 }).format(value)}`
    : '—';

export default function AlertsPage() {
  const { isAuthenticated, user } = useAuth();
  const catalog = useCatalog();
  const { show } = useSnackbar();
  // "Alert" on the price board arrives here with that crop already chosen.
  const [searchParams] = useSearchParams();
  const [alerts, setAlerts] = useState([]);
  const [form, setForm] = useState({
    crop: searchParams.get('crop') || 'Wheat',
    targetPrice: '',
    direction: 'above',
  });
  const [status, setStatus] = useState('idle');
  const [error, setError] = useState(null);
  const [checkResult, setCheckResult] = useState(null);

  const load = useCallback(async () => {
    if (!isAuthenticated) return;
    setStatus('loading');
    try {
      const data = await api.listAlerts();
      setAlerts(data.alerts || []);
      setStatus('ready');
    } catch (caught) {
      setError(caught.message);
      setStatus('error');
    }
  }, [isAuthenticated]);

  useEffect(() => {
    load();
  }, [load]);

  const submit = async (event) => {
    event.preventDefault();
    setError(null);
    const target = Number(form.targetPrice);
    if (!Number.isFinite(target) || target <= 0) {
      setError('Enter the price you are waiting for · जिस भाव का इंतज़ार है, वह लिखें।');
      return;
    }
    try {
      await api.createAlert({ ...form, targetPrice: target });
      setForm({ ...form, targetPrice: '' });
      show(`Alert added: we will tell you when it reaches ${rupees(target)} · अलर्ट जुड़ गया`);
      await load();
    } catch (caught) {
      setError(caught.message);
    }
  };

  const check = async () => {
    setError(null);
    try {
      setCheckResult(await api.checkAlerts());
      await load();
    } catch (caught) {
      setError(caught.message);
    }
  };

  const act = async (alert, action) => {
    try {
      if (action === 'delete') await api.deleteAlert(alert.id);
      else await api.updateAlert(alert.id, { status: action });
      show(
        {
          delete: 'Alert removed · अलर्ट हटा दिया',
          paused: 'Alert paused · अलर्ट रोका',
          active: 'Alert is watching again · अलर्ट फिर चालू',
        }[action],
      );
      await load();
    } catch (caught) {
      setError(caught.message);
    }
  };

  const label = (commodity) => {
    const crop = catalog.crops.find((item) => item.commodity === commodity);
    const en =
      crop?.labels?.en ||
      String(commodity || '')
        .split('(')[0]
        .trim();
    const hi = crop?.labels?.hi;
    return hi && hi !== en ? `${en} · ${hi}` : en;
  };

  if (!isAuthenticated) {
    return (
      <div className="container-page py-4 lg:py-8">
        <PageHeader title="Price alerts" hi="भाव पहुँचते ही खबर पाइए" />
        <div className="mx-auto max-w-md">
          <SignInPrompt
            icon="bell"
            title="Get told when your price arrives"
            hi="भाव पहुँचते ही खबर पाइए"
            from="/alerts"
          >
            Tell us the price you are waiting for. We watch the mandi feed so you do not have to
            check every morning.
          </SignInPrompt>
        </div>
      </div>
    );
  }

  return (
    <div className="container-page py-4 lg:py-8">
      <PageHeader title="Price alerts" hi="भाव पहुँचते ही खबर — रोज़ देखने की ज़रूरत नहीं" />

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-[340px_minmax(0,1fr)] lg:items-start">
        <form onSubmit={submit} className="surface p-4" aria-labelledby="new-alert-title">
          <h2 id="new-alert-title" className="text-base">
            New alert · <span lang="hi">नया अलर्ट</span>
          </h2>

          <label className="mt-3 block text-sm">
            <span className="label">Crop · फसल</span>
            <CropSelect
              catalog={catalog}
              value={form.crop}
              onChange={(crop) => setForm({ ...form, crop })}
            />
          </label>

          <fieldset className="mt-3">
            <legend className="label">Tell me when the price is · मुझे बताएँ जब भाव</legend>
            <div className="grid grid-cols-2 gap-2">
              {DIRECTIONS.map((option) => (
                <label key={option.value} className="cursor-pointer">
                  <input
                    type="radio"
                    name="direction"
                    value={option.value}
                    checked={form.direction === option.value}
                    onChange={() => setForm({ ...form, direction: option.value })}
                    className="peer sr-only"
                  />
                  <span className="flex items-center justify-center gap-1.5 rounded-xl border px-2 py-2.5 text-sm font-medium transition-colors hover:bg-soil-50 peer-checked:border-navy-600 peer-checked:bg-navy-50 peer-checked:text-navy-800 peer-focus-visible:ring-2 peer-focus-visible:ring-navy-500 dark:hover:bg-white/5 dark:peer-checked:border-navy-300 dark:peer-checked:bg-navy-500/15 dark:peer-checked:text-white">
                    <Icon name={option.icon} className="h-4 w-4 shrink-0" />
                    <span className="leading-tight">
                      {option.en}
                      <span lang="hi" className="block text-xs font-normal">
                        {option.hi}
                      </span>
                    </span>
                  </span>
                </label>
              ))}
            </div>
          </fieldset>

          <label className="mt-3 block text-sm">
            <span className="label">Price per quintal · रुपये प्रति क्विंटल</span>
            <span className="relative block">
              <span
                aria-hidden="true"
                className="pointer-events-none absolute left-4 top-1/2 -translate-y-1/2 text-soil-500"
              >
                ₹
              </span>
              <input
                className="field pl-8"
                inputMode="numeric"
                value={form.targetPrice}
                onChange={(e) => setForm({ ...form, targetPrice: e.target.value })}
                placeholder="2600"
              />
            </span>
          </label>

          <p className="muted mt-2 text-xs">
            Watching {user?.location?.district || 'your district'} and nearby mandis.
          </p>

          {error && (
            <p className="mt-3 rounded-lg bg-red-100 px-3 py-2 text-sm text-red-800 dark:bg-red-500/15 dark:text-red-300">
              {error}
            </p>
          )}

          <button type="submit" className="btn-primary mt-4 w-full">
            <Icon name="bell" className="h-4 w-4" />
            Add alert · जोड़ें
          </button>
        </form>

        <section aria-labelledby="alerts-title" className="min-w-0">
          <div className="mb-2 flex items-center gap-2 pl-1">
            <h2 id="alerts-title" className="min-w-0 text-sm font-semibold">
              Your alerts · <span lang="hi">आपके अलर्ट</span>
              <span className="muted font-normal"> ({alerts.length})</span>
            </h2>
            <button
              type="button"
              onClick={check}
              aria-label="Check now · अभी जाँचें"
              className="btn-ghost ml-auto min-h-[2.25rem] shrink-0 whitespace-nowrap px-3 py-1.5 text-xs"
            >
              <Icon name="refresh" className="h-4 w-4" />
              Check · जाँचें
            </button>
          </div>

          {checkResult && (
            <p
              className={`mb-3 rounded-xl px-4 py-3 text-sm ${
                checkResult.triggered.length
                  ? 'bg-mandi-100 text-mandi-900 dark:bg-mandi-500/15 dark:text-mandi-200'
                  : 'muted border'
              }`}
              data-testid="check-result"
            >
              {checkResult.triggered.length
                ? `${checkResult.triggered.length} alert(s) reached their price.`
                : `Checked ${checkResult.checked} alert(s) — none have reached their price yet.`}
            </p>
          )}

          {status === 'ready' && alerts.length === 0 && (
            <div className="surface p-8 text-center text-sm">
              <span className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-full bg-navy-50 text-navy-700 dark:bg-navy-500/15 dark:text-navy-200">
                <Icon name="bell" />
              </span>
              <p>No alerts yet. Add the price you are waiting for and we will watch it.</p>
              <p lang="hi" className="muted mt-1">
                अभी कोई अलर्ट नहीं। जिस भाव का इंतज़ार है, वह जोड़ दीजिए।
              </p>
            </div>
          )}

          {alerts.length > 0 && (
            <ul className="surface divide-y overflow-hidden">
              {alerts.map((alert, index) => {
                const mark = STATUS[alert.status] || STATUS.paused;
                const below = alert.direction === 'below';
                return (
                  <li
                    key={alert.id}
                    className="flex animate-rise-in items-start gap-3 px-4 py-3"
                    style={stagger(index)}
                    data-testid="alert-row"
                  >
                    <span
                      aria-hidden="true"
                      className={`mt-0.5 flex h-10 w-10 shrink-0 items-center justify-center rounded-xl ${
                        alert.status === 'triggered'
                          ? 'bg-harvest-100 text-harvest-700 dark:bg-harvest-500/15 dark:text-harvest-300'
                          : 'bg-navy-50 text-navy-700 dark:bg-navy-500/15 dark:text-navy-200'
                      }`}
                    >
                      <Icon name="bell" />
                    </span>
                    <div className="min-w-0 flex-1 leading-tight">
                      <div className="flex flex-wrap items-start justify-between gap-2">
                        <p className="font-semibold">{label(alert.crop)}</p>
                        <span className={mark.className}>
                          {mark.en} · <span lang="hi">{mark.hi}</span>
                        </span>
                      </div>
                      <p className="mt-1 flex items-center gap-1 text-sm">
                        <Icon
                          name={below ? 'arrowDown' : 'arrowUp'}
                          className="h-4 w-4 text-navy-700 dark:text-navy-200"
                        />
                        <span className="font-semibold tabular-nums">
                          {rupees(alert.targetPrice)}
                        </span>
                        <span className="muted">
                          {below ? 'at or below · या कम' : 'at or above · या ज़्यादा'}
                        </span>
                      </p>
                      <p className="muted mt-0.5 text-xs">
                        {[alert.district, alert.state].filter(Boolean).join(', ') || 'Any district'}
                        {alert.lastSeenPrice ? ` · last seen ${rupees(alert.lastSeenPrice)}` : ''}
                      </p>
                      <div className="mt-2 flex flex-wrap gap-2">
                        {alert.status !== 'paused' && (
                          <button
                            type="button"
                            onClick={() => act(alert, 'paused')}
                            className="btn-ghost min-h-[2.25rem] px-3 py-1 text-xs"
                          >
                            <Icon name="pause" className="h-3.5 w-3.5" />
                            Pause · रोकें
                          </button>
                        )}
                        {alert.status !== 'active' && (
                          <button
                            type="button"
                            onClick={() => act(alert, 'active')}
                            className="btn-ghost min-h-[2.25rem] px-3 py-1 text-xs"
                          >
                            <Icon name="play" className="h-3.5 w-3.5" />
                            Resume · चालू करें
                          </button>
                        )}
                        <button
                          type="button"
                          onClick={() => act(alert, 'delete')}
                          className="btn-ghost min-h-[2.25rem] px-3 py-1 text-xs text-red-700 dark:text-red-300"
                        >
                          <Icon name="trash" className="h-3.5 w-3.5" />
                          Remove · हटाएँ
                        </button>
                      </div>
                    </div>
                  </li>
                );
              })}
            </ul>
          )}
        </section>
      </div>
    </div>
  );
}
