/**
 * Crop, state and district pickers, driven by the catalog the AI service
 * publishes — so the interface offers exactly the crops and places the
 * assistant understands, not a hand-kept list of seven.
 *
 * Native selects on purpose: on a low-end Android phone they open the
 * system picker, which is faster and more legible than any custom dropdown.
 */

const GROUPS = [
  ['cereal', 'Cereals · अनाज'],
  ['pulse', 'Pulses · दालें'],
  ['oilseed', 'Oilseeds · तिलहन'],
  ['vegetable', 'Vegetables · सब्ज़ियाँ'],
  ['fruit', 'Fruit · फल'],
  ['spice', 'Spices · मसाले'],
  ['fibre', 'Fibre · रेशा'],
  ['cane', 'Cane & jaggery · गन्ना'],
  ['plantation', 'Plantation · बागान'],
  ['dryfruit', 'Dry fruit · मेवे'],
  ['flower', 'Flowers · फूल'],
];

export function cropName(crop) {
  const en = crop.labels?.en || crop.commodity;
  const hi = crop.labels?.hi;
  return hi && hi !== en ? `${en} · ${hi}` : en;
}

export function CropSelect({ catalog, value, onChange, id, required = false, allLabel }) {
  const grouped = GROUPS.map(([key, title]) => [
    title,
    catalog.crops.filter((crop) => crop.group === key),
  ]).filter(([, crops]) => crops.length);
  const known = new Set(catalog.crops.map((crop) => crop.commodity));
  const ungrouped = catalog.crops.filter((crop) => !GROUPS.some(([key]) => key === crop.group));

  return (
    <select
      id={id}
      className="field"
      value={value}
      required={required}
      onChange={(event) => onChange(event.target.value)}
    >
      {allLabel && <option value="">{allLabel}</option>}
      {!known.has(value) && value && <option value={value}>{value}</option>}
      {grouped.map(([title, crops]) => (
        <optgroup key={title} label={title}>
          {crops.map((crop) => (
            <option key={crop.commodity} value={crop.commodity}>
              {cropName(crop)}
            </option>
          ))}
        </optgroup>
      ))}
      {ungrouped.map((crop) => (
        <option key={crop.commodity} value={crop.commodity}>
          {cropName(crop)}
        </option>
      ))}
    </select>
  );
}

export function StateSelect({ catalog, value, onChange, id, emptyLabel }) {
  return (
    <select id={id} className="field" value={value} onChange={(event) => onChange(event.target.value)}>
      {emptyLabel && <option value="">{emptyLabel}</option>}
      {!catalog.states.some((state) => state.name === value) && value && (
        <option value={value}>{value}</option>
      )}
      {catalog.states.map((state) => (
        <option key={state.name} value={state.name}>
          {state.labels?.deva ? `${state.name} · ${state.labels.deva}` : state.name}
        </option>
      ))}
    </select>
  );
}

export function DistrictSelect({
  catalog,
  state,
  value,
  onChange,
  id,
  allowAll = true,
  emptyLabel = 'All districts · सभी जिले',
}) {
  const districts = catalog.states.find((entry) => entry.name === state)?.districts || [];
  return (
    <select id={id} className="field" value={value} onChange={(event) => onChange(event.target.value)}>
      {allowAll && <option value="">{emptyLabel}</option>}
      {value && !districts.includes(value) && <option value={value}>{value}</option>}
      {districts.map((district) => (
        <option key={district} value={district}>
          {district}
        </option>
      ))}
    </select>
  );
}
