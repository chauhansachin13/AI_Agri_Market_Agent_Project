import { useEffect, useState } from 'react';

import { LANGUAGE_OPTIONS } from '../components/LanguageSwitcher.jsx';
import { DistrictSelect, StateSelect } from '../components/Pickers.jsx';
import SignInPrompt from '../components/SignInPrompt.jsx';
import useCatalog from '../hooks/useCatalog.js';
import * as api from '../services/api.js';
import { useAuth } from '../context/AuthContext.jsx';
import { useSnackbar } from '../context/SnackbarContext.jsx';

export default function ProfilePage() {
  const { user, updateProfile } = useAuth();
  const catalog = useCatalog();
  const { show } = useSnackbar();
  const [form, setForm] = useState({
    name: user?.name || '',
    preferredLanguage: user?.preferredLanguage || 'auto',
    state: user?.location?.state || '',
    district: user?.location?.district || '',
    pincode: user?.location?.pincode || '',
    crops: (user?.crops || []).join(', '),
  });
  const [history, setHistory] = useState([]);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    let cancelled = false;
    api
      .queryHistory(10)
      .then((rows) => {
        if (!cancelled) setHistory(rows);
      })
      .catch(() => {
        /* history is a convenience; its absence should not block the page */
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const update = (field) => (event) => {
    setForm({ ...form, [field]: event.target.value });
    setSaved(false);
  };

  const submit = async (event) => {
    event.preventDefault();
    setError(null);
    try {
      await updateProfile({
        name: form.name,
        preferredLanguage: form.preferredLanguage,
        location: {
          state: form.state || undefined,
          district: form.district || undefined,
          pincode: form.pincode || undefined,
        },
        crops: form.crops
          .split(',')
          .map((crop) => crop.trim())
          .filter(Boolean),
      });
      setSaved(true);
      show('Profile saved · जानकारी सेव हो गई');
    } catch (caught) {
      setError(caught.message);
    }
  };

  if (!user) {
    return (
      <div className="mx-auto max-w-md px-4 py-6">
        <SignInPrompt
          icon="user"
          title="Sign in to see your profile"
          hi="अपनी जानकारी देखने के लिए लॉगिन करें"
          from="/profile"
        />
      </div>
    );
  }

  return (
    <div className="mx-auto grid max-w-4xl gap-4 px-4 py-4 md:grid-cols-2 md:gap-6 lg:py-8">
      <form onSubmit={submit} className="surface p-5">
        <h1 className="text-xl font-bold">Your profile</h1>
        <p lang="hi" className="muted text-sm">
          आपकी जानकारी
        </p>

        <div className="mt-5 space-y-4">
          <label className="block text-sm">
            <span className="label">Name · नाम</span>
            <input className="field" value={form.name} onChange={update('name')} />
          </label>

          <label className="block text-sm">
            <span className="label">Answer language · जवाब की भाषा</span>
            <select
              className="field"
              value={form.preferredLanguage}
              onChange={update('preferredLanguage')}
            >
              <option value="auto">अपने आप पहचानें · Same as my question</option>
              {LANGUAGE_OPTIONS.map((option) => (
                <option key={option.code} value={option.code}>
                  {option.name}
                  {option.english_name !== option.name ? ` · ${option.english_name}` : ''}
                </option>
              ))}
            </select>
          </label>

          <div className="grid grid-cols-2 gap-3">
            <label className="block text-sm">
              <span className="label">State · राज्य</span>
              <StateSelect
                catalog={catalog}
                value={form.state}
                emptyLabel="Choose · चुनें"
                onChange={(state) => {
                  setForm({ ...form, state, district: '' });
                  setSaved(false);
                }}
              />
            </label>
            <label className="block text-sm">
              <span className="label">District · जिला</span>
              <DistrictSelect
                catalog={catalog}
                state={form.state}
                value={form.district}
                emptyLabel="Choose · चुनें"
                onChange={(district) => {
                  setForm({ ...form, district });
                  setSaved(false);
                }}
              />
            </label>
          </div>

          <label className="block text-sm">
            <span className="label">Pincode · पिन कोड</span>
            <input
              className="field"
              value={form.pincode}
              onChange={update('pincode')}
              maxLength={6}
              inputMode="numeric"
            />
          </label>

          <label className="block text-sm">
            <span className="label">Your crops · आपकी फसलें</span>
            <input
              className="field"
              value={form.crops}
              onChange={update('crops')}
              placeholder="Wheat, Potato"
            />
          </label>
        </div>

        {error && (
          <p className="mt-3 rounded-lg bg-red-100 px-3 py-2 text-sm text-red-800 dark:bg-red-900/30 dark:text-red-200">
            {error}
          </p>
        )}
        {saved && (
          <p className="mt-3 text-sm text-mandi-700 dark:text-mandi-300">
            Saved · <span lang="hi">सेव हो गया</span>
          </p>
        )}

        <button type="submit" className="btn-primary mt-5 w-full">
          Save · सेव करें
        </button>
      </form>

      <section className="surface p-5">
        <h2 className="text-xl font-bold">Recent questions</h2>
        <p lang="hi" className="muted text-sm">
          आपके पिछले सवाल
        </p>

        {history.length === 0 ? (
          <p className="muted mt-4 text-sm">No questions yet.</p>
        ) : (
          <ul className="mt-4 space-y-3">
            {history.map((row) => (
              <li key={row._id} className="border-b border-black/5 pb-2 last:border-0 dark:border-white/10">
                <p className="text-sm">{row.text}</p>
                <p className="muted mt-0.5 text-xs">
                  {row.intent}
                  {row.recommendation ? ` · ${row.recommendation}` : ''}
                  {typeof row.confidenceScore === 'number'
                    ? ` · ${Math.round(row.confidenceScore * 100)}% confidence`
                    : ''}
                </p>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
