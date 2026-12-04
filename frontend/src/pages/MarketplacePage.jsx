import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';

import ErrorNote from '../components/ErrorNote.jsx';
import Icon from '../components/Icon.jsx';
import PageHeader from '../components/PageHeader.jsx';
import { CropSelect } from '../components/Pickers.jsx';
import Sheet from '../components/Sheet.jsx';
import SignInPrompt from '../components/SignInPrompt.jsx';
import useCatalog from '../hooks/useCatalog.js';
import * as api from '../services/api.js';
import { useAuth } from '../context/AuthContext.jsx';
import { useSnackbar } from '../context/SnackbarContext.jsx';
import { stagger } from '../motion/stagger.js';
import { firstLetter } from '../utils/text.js';

const rupees = (value) =>
  `₹${new Intl.NumberFormat('en-IN', { maximumFractionDigits: 0 }).format(value || 0)}`;

const LISTING_STATUS = {
  open: { en: 'For sale', hi: 'बिक्री के लिए', className: 'chip-mandi' },
  reserved: { en: 'Reserved', hi: 'बात चल रही', className: 'chip-harvest' },
  sold: { en: 'Sold', hi: 'बिक गया', className: 'chip-neutral' },
  withdrawn: { en: 'Withdrawn', hi: 'हटा लिया', className: 'chip-neutral' },
  expired: { en: 'Expired', hi: 'समय खत्म', className: 'chip-neutral' },
};

const OFFER_STATUS = {
  pending: { en: 'Waiting', hi: 'जवाब बाकी', className: 'chip-harvest' },
  accepted: { en: 'Accepted', hi: 'मंज़ूर', className: 'chip-mandi' },
  rejected: { en: 'Rejected', hi: 'मना', className: 'chip-danger' },
  withdrawn: { en: 'Withdrawn', hi: 'वापस लिया', className: 'chip-neutral' },
};

const EMPTY_FORM = {
  crop: 'Wheat',
  quantityQuintal: '',
  askPricePerQuintal: '',
  notes: '',
};

function cropLabel(catalog, commodity) {
  const crop = catalog.crops.find((item) => item.commodity === commodity);
  const en =
    crop?.labels?.en ||
    String(commodity || '')
      .split('(')[0]
      .trim();
  const hi = crop?.labels?.hi;
  return { en, hi: hi && hi !== en ? hi : null };
}

function StatusChip({ status, table }) {
  const mark = table[status] || {
    en: status,
    hi: '',
    className: 'chip-neutral',
  };
  return (
    <span className={mark.className}>
      {mark.en}
      {mark.hi && <span lang="hi"> · {mark.hi}</span>}
    </span>
  );
}

/** How the ask compares with the mandi rate recorded when the lot was listed. */
function AskVsMandi({ ask, reference }) {
  if (!reference) return null;
  const delta = ((ask - reference) / reference) * 100;
  const above = delta > 0;
  return (
    <span
      className={above ? 'chip-harvest' : 'chip-mandi'}
      title={`Mandi rate when listed: ${rupees(reference)}`}
    >
      <Icon name={above ? 'arrowUp' : 'arrowDown'} className="h-3.5 w-3.5" />
      {Math.abs(delta).toFixed(0)}% {above ? 'above' : 'below'} mandi
    </span>
  );
}

function ListingCard({ listing, label, onSelect, index = 0 }) {
  const place = [listing.location?.district, listing.location?.state].filter(Boolean).join(', ');
  return (
    <li className="animate-rise-in" style={stagger(index)}>
      <button
        type="button"
        onClick={() => onSelect(listing)}
        data-testid="listing-card"
        className="surface ripple flex w-full items-start gap-3 p-4 text-left transition-[border-color,transform] duration-150 hover:border-navy-300 active:scale-[0.99]"
      >
        <span
          aria-hidden="true"
          className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-harvest-100 text-lg font-bold text-harvest-700 dark:bg-harvest-500/15 dark:text-harvest-300"
        >
          {firstLetter(label.hi || label.en)}
        </span>
        <span className="min-w-0 flex-1 leading-tight">
          <span className="block font-semibold">
            {label.en}
            {label.hi && (
              <span lang="hi" className="font-normal">
                {' · '}
                {label.hi}
              </span>
            )}
          </span>
          <span className="muted block truncate text-xs">
            {place || 'Location not given'} · {listing.grade}
          </span>
          <span className="mt-1.5 flex flex-wrap gap-1">
            <StatusChip status={listing.status} table={LISTING_STATUS} />
            <AskVsMandi ask={listing.askPricePerQuintal} reference={listing.mandiReferencePrice} />
          </span>
        </span>
        <span className="shrink-0 text-right leading-tight">
          <span className="block text-lg font-bold tabular-nums text-navy-800 dark:text-white">
            {rupees(listing.askPricePerQuintal)}
          </span>
          <span className="muted block text-xs">per quintal</span>
          <span className="muted mt-1 block text-xs tabular-nums">
            {listing.quantityQuintal} qtl
          </span>
        </span>
      </button>
    </li>
  );
}

export default function MarketplacePage() {
  const { user, isAuthenticated } = useAuth();
  const catalog = useCatalog();
  const [listings, setListings] = useState([]);
  const [selected, setSelected] = useState(null);
  const [offers, setOffers] = useState([]);
  const [crop, setCrop] = useState('');
  const [district, setDistrict] = useState('');
  const [status, setStatus] = useState('idle');
  const [error, setError] = useState(null);
  const [selling, setSelling] = useState(false);
  const [form, setForm] = useState(EMPTY_FORM);
  const { show } = useSnackbar();
  const [bid, setBid] = useState('');

  const load = useCallback(async () => {
    setStatus('loading');
    setError(null);
    try {
      const data = await api.listListings({
        crop: crop || undefined,
        district: district || undefined,
      });
      setListings(data.listings || []);
      setStatus('ready');
    } catch (caught) {
      setError(caught.message);
      setStatus('error');
    }
  }, [crop, district]);

  useEffect(() => {
    load();
  }, [load]);

  const openListing = async (listing) => {
    setError(null);
    try {
      const data = await api.getListing(listing._id);
      setSelected(data.listing);
      setOffers(data.offers || []);
    } catch (caught) {
      setError(caught.message);
    }
  };

  const closeListing = useCallback(() => {
    setSelected(null);
    setBid('');
    setError(null);
  }, []);

  const submitListing = async (event) => {
    event.preventDefault();
    setError(null);
    try {
      await api.createListing({
        crop: form.crop,
        quantityQuintal: Number(form.quantityQuintal),
        askPricePerQuintal: Number(form.askPricePerQuintal),
        notes: form.notes || undefined,
      });
      setForm(EMPTY_FORM);
      setSelling(false);
      show('Listed. Buyers can now send you offers · आपकी फसल सूची में आ गई');
      await load();
    } catch (caught) {
      setError(caught.message);
    }
  };

  const submitOffer = async (event) => {
    event.preventDefault();
    setError(null);
    try {
      await api.makeOffer(selected._id, { pricePerQuintal: Number(bid) });
      setBid('');
      show('Offer sent · ऑफर भेज दिया');
      await openListing(selected);
    } catch (caught) {
      setError(caught.message);
    }
  };

  const resolveOffer = async (offer, action) => {
    setError(null);
    try {
      if (action === 'accept') await api.acceptOffer(offer._id);
      else if (action === 'reject') await api.rejectOffer(offer._id);
      else await api.withdrawOffer(offer._id);
      show(
        {
          accept: 'Offer accepted · ऑफर मंज़ूर',
          reject: 'Offer declined · ऑफर मना किया',
          withdraw: 'Offer withdrawn · ऑफर वापस लिया',
        }[action],
      );
      await openListing(selected);
      await load();
    } catch (caught) {
      setError(caught.message);
    }
  };

  const isOwner = selected && user && String(selected.farmer) === String(user.id);
  const selectedLabel = selected ? cropLabel(catalog, selected.crop) : null;

  return (
    <div className="container-page py-4 lg:py-8">
      <PageHeader title="Market" hi="अपनी फसल सीधे खरीदार को बेचें" />

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-[320px_minmax(0,1fr)] lg:items-start">
        <aside className="space-y-4">
          {!isAuthenticated && (
            <SignInPrompt
              compact
              icon="store"
              title="Sign in to sell or make offers"
              hi="बेचने या ऑफर देने के लिए लॉगिन करें"
              from="/market"
            />
          )}

          {isAuthenticated && !selling && (
            <button type="button" onClick={() => setSelling(true)} className="btn-primary w-full">
              <Icon name="plus" />
              Sell your crop · फसल बेचें
            </button>
          )}

          {isAuthenticated && selling && (
            <form onSubmit={submitListing} className="surface p-4" aria-labelledby="sell-title">
              <header className="mb-3 flex items-start gap-2">
                <div className="min-w-0 flex-1">
                  <h2 id="sell-title" className="text-base">
                    Sell your crop · <span lang="hi">फसल बेचें</span>
                  </h2>
                  <p className="muted text-xs">
                    Buyers send offers; you choose · <span lang="hi">खरीदार ऑफर भेजेंगे, आप चुनेंगे</span>
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => setSelling(false)}
                  aria-label="Cancel · रद्द करें"
                  title="Cancel · रद्द करें"
                  className="-mr-1 flex h-9 w-9 shrink-0 items-center justify-center rounded-full text-soil-500 hover:bg-soil-100 dark:hover:bg-white/10"
                >
                  <Icon name="close" />
                </button>
              </header>

              <label className="block text-sm">
                <span className="label">Crop · फसल</span>
                <CropSelect
                  catalog={catalog}
                  value={form.crop}
                  onChange={(next) => setForm({ ...form, crop: next })}
                />
              </label>

              <div className="mt-3 grid grid-cols-2 gap-3">
                <label className="block min-w-0 text-sm">
                  <span className="label">Quantity (qtl) · मात्रा</span>
                  <input
                    className="field"
                    type="number"
                    inputMode="decimal"
                    min="0.1"
                    step="0.1"
                    required
                    value={form.quantityQuintal}
                    onChange={(e) => setForm({ ...form, quantityQuintal: e.target.value })}
                  />
                </label>
                <label className="block min-w-0 text-sm">
                  <span className="label">₹ per quintal · भाव</span>
                  <input
                    className="field"
                    type="number"
                    inputMode="numeric"
                    min="1"
                    required
                    value={form.askPricePerQuintal}
                    onChange={(e) => setForm({ ...form, askPricePerQuintal: e.target.value })}
                  />
                </label>
              </div>

              <label className="mt-3 block text-sm">
                <span className="label">Notes · जानकारी (optional)</span>
                <input
                  className="field"
                  maxLength={500}
                  value={form.notes}
                  onChange={(e) => setForm({ ...form, notes: e.target.value })}
                  placeholder="Grade, pickup, storage…"
                />
              </label>

              <button type="submit" className="btn-primary mt-4 w-full">
                List it · डालें
              </button>
            </form>
          )}

          <div className="surface grid grid-cols-2 gap-3 p-4">
            <label className="block min-w-0 text-sm">
              <span className="label">Crop · फसल</span>
              <CropSelect catalog={catalog} value={crop} onChange={setCrop} allLabel="All · सभी" />
            </label>
            <label className="block min-w-0 text-sm">
              <span className="label">District · जिला</span>
              <input
                className="field"
                value={district}
                onChange={(e) => setDistrict(e.target.value)}
                placeholder="All · सभी"
                list="market-districts"
              />
              <datalist id="market-districts">
                {catalog.states.flatMap((state) =>
                  state.districts.map((name) => (
                    <option key={`${state.name}-${name}`} value={name}>
                      {state.name}
                    </option>
                  )),
                )}
              </datalist>
            </label>
          </div>
        </aside>

        <section aria-labelledby="listings-title" className="min-w-0 space-y-3">
          <h2 id="listings-title" className="pl-1 text-sm font-semibold">
            Crops for sale · <span lang="hi">बिक्री के लिए फसलें</span>
            {status === 'ready' && <span className="muted font-normal"> ({listings.length})</span>}
          </h2>

          {error && !selected && (
            <ErrorNote title="Something went wrong" hi="कुछ गड़बड़ हुई" detail={error} onRetry={load} />
          )}

          {status === 'loading' && listings.length === 0 && (
            <ul aria-label="Loading · लोड हो रहा है" className="space-y-3">
              {[0, 1, 2].map((index) => (
                <li key={index} className="skeleton h-24 rounded-2xl" />
              ))}
            </ul>
          )}

          {status === 'ready' && listings.length === 0 && (
            <div className="surface p-8 text-center text-sm">
              <span className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-full bg-navy-50 text-navy-700 dark:bg-navy-500/15 dark:text-navy-200">
                <Icon name="basket" />
              </span>
              <p>No crops listed yet for this choice.</p>
              <p lang="hi" className="muted mt-1">
                अभी कोई फसल सूची में नहीं है।
              </p>
              {isAuthenticated && !selling && (
                <button type="button" onClick={() => setSelling(true)} className="btn-subtle mt-4">
                  <Icon name="plus" className="h-4 w-4" />
                  Be the first to sell · पहले आप बेचें
                </button>
              )}
            </div>
          )}

          {listings.length > 0 && (
            <ul className="grid grid-cols-1 gap-3 xl:grid-cols-2">
              {listings.map((listing, index) => (
                <ListingCard
                  key={listing._id}
                  index={index}
                  listing={listing}
                  label={cropLabel(catalog, listing.crop)}
                  onSelect={openListing}
                />
              ))}
            </ul>
          )}
        </section>
      </div>

      {selected && (
        <Sheet
          title={`${selectedLabel.en} · ${rupees(selected.askPricePerQuintal)}/qtl`}
          onClose={closeListing}
          testId="listing-detail"
        >
          <p className="muted text-sm">
            {selected.quantityQuintal} quintal
            {selected.location?.district ? ` · ${selected.location.district}` : ''}
            {selected.grade ? ` · ${selected.grade}` : ''}
          </p>
          <p className="mt-2 flex flex-wrap gap-1">
            <StatusChip status={selected.status} table={LISTING_STATUS} />
            <AskVsMandi
              ask={selected.askPricePerQuintal}
              reference={selected.mandiReferencePrice}
            />
          </p>
          {selected.notes && (
            <p className="mt-3 rounded-xl bg-soil-50 px-3 py-2 text-sm dark:bg-white/[0.04]">
              {selected.notes}
            </p>
          )}

          {isAuthenticated && !isOwner && selected.status === 'open' && (
            <form onSubmit={submitOffer} className="mt-4">
              <label htmlFor="offer-price" className="label">
                Your offer, ₹ per quintal · आपका भाव
              </label>
              <div className="flex gap-2">
                <input
                  id="offer-price"
                  className="field"
                  type="number"
                  inputMode="numeric"
                  min="1"
                  required
                  value={bid}
                  onChange={(e) => setBid(e.target.value)}
                />
                <button type="submit" className="btn-primary shrink-0">
                  Offer · ऑफर दें
                </button>
              </div>
            </form>
          )}

          {!isAuthenticated && selected.status === 'open' && (
            <Link to="/login" state={{ from: '/market' }} className="btn-subtle mt-4 w-full">
              Sign in to make an offer · ऑफर देने के लिए लॉगिन करें
            </Link>
          )}

          {error && (
            <p className="mt-3 rounded-lg bg-red-100 px-3 py-2 text-sm text-red-800 dark:bg-red-500/15 dark:text-red-300">
              {error}
            </p>
          )}

          <h3 className="mt-5 text-sm font-semibold">
            Offers · <span lang="hi">ऑफर</span> ({offers.length})
          </h3>
          {offers.length === 0 ? (
            <p className="muted mt-1 text-sm">
              No offers yet · <span lang="hi">अभी कोई ऑफर नहीं</span>
            </p>
          ) : (
            <ul className="mt-2 divide-y rounded-xl border">
              {offers.map((offer) => (
                <li
                  key={offer._id}
                  className="flex flex-wrap items-center gap-2 px-3 py-2.5 text-sm"
                >
                  <span className="font-semibold tabular-nums">
                    {rupees(offer.pricePerQuintal)}/qtl
                  </span>
                  {offer.quantityQuintal != null && (
                    <span className="muted tabular-nums">{offer.quantityQuintal} qtl</span>
                  )}
                  <StatusChip status={offer.status} table={OFFER_STATUS} />
                  {offer.message && <span className="muted w-full text-xs">{offer.message}</span>}

                  {isOwner && offer.status === 'pending' && (
                    <span className="ml-auto flex gap-2">
                      <button
                        type="button"
                        className="btn-primary min-h-[2.25rem] px-3 py-1 text-xs"
                        onClick={() => resolveOffer(offer, 'accept')}
                      >
                        Accept · मंज़ूर
                      </button>
                      <button
                        type="button"
                        className="btn-ghost min-h-[2.25rem] px-3 py-1 text-xs"
                        onClick={() => resolveOffer(offer, 'reject')}
                      >
                        Reject · मना
                      </button>
                    </span>
                  )}

                  {!isOwner &&
                    user &&
                    String(offer.buyer) === String(user.id) &&
                    offer.status === 'pending' && (
                      <button
                        type="button"
                        className="btn-ghost ml-auto min-h-[2.25rem] px-3 py-1 text-xs"
                        onClick={() => resolveOffer(offer, 'withdraw')}
                      >
                        Withdraw · वापस लें
                      </button>
                    )}
                </li>
              ))}
            </ul>
          )}
        </Sheet>
      )}
    </div>
  );
}
