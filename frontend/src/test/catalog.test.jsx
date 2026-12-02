import { render, screen, within } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it } from 'vitest';

import { CropSelect, DistrictSelect } from '../components/Pickers.jsx';
import AccuracyPage from '../pages/AccuracyPage.jsx';
import report from '../data/accuracy.json';

const catalog = {
  crops: [
    { commodity: 'Wheat', group: 'cereal', labels: { en: 'Wheat', hi: 'गेहूं' } },
    { commodity: 'Onion', group: 'vegetable', labels: { en: 'Onion', hi: 'प्याज' } },
  ],
  states: [{ name: 'Maharashtra', labels: { deva: 'महाराष्ट्र' }, districts: ['Nashik', 'Pune'] }],
};

describe('catalog pickers', () => {
  it('groups crops and shows both names', () => {
    render(<CropSelect catalog={catalog} value="Onion" onChange={() => {}} />);
    const select = screen.getByRole('combobox');
    expect(within(select).getByRole('option', { name: 'Onion · प्याज' }).selected).toBe(true);
    expect(select.querySelectorAll('optgroup')).toHaveLength(2);
  });

  it('keeps a value the catalog does not list rather than silently changing it', () => {
    render(<CropSelect catalog={catalog} value="Cardamoms" onChange={() => {}} />);
    expect(screen.getByRole('option', { name: 'Cardamoms' }).selected).toBe(true);
  });

  it('lists the districts of the chosen state', () => {
    render(<DistrictSelect catalog={catalog} state="Maharashtra" value="" onChange={() => {}} />);
    expect(screen.getByRole('option', { name: 'Nashik' })).toBeInTheDocument();
    expect(screen.getByRole('option', { name: /All districts/ })).toBeInTheDocument();
  });
});

describe('Accuracy page', () => {
  it('shows the first unseen holdout run next to the original parser', () => {
    render(
      <MemoryRouter>
        <AccuracyPage />
      </MemoryRouter>,
    );
    const unseen = report.history.first_unseen_runs.holdout.query_accuracy;
    const original = report.history.original_parser.holdout.query_accuracy;
    expect(screen.getAllByText('Whole question right').length).toBeGreaterThan(0);
    expect(screen.getAllByText(`${(unseen * 100).toFixed(1)}%`).length).toBeGreaterThan(0);
    expect(screen.getAllByText(`${(original * 100).toFixed(1)}%`).length).toBeGreaterThan(0);
  });

  it('shows the fresh sets before and after the December pass, with the caveat', () => {
    render(
      <MemoryRouter>
        <AccuracyPage />
      </MemoryRouter>,
    );
    const { before, after } = report.history.december_pass.nlp_holdout_v3;
    expect(screen.getByText('Did the latest accuracy pass help on new questions?')).toBeInTheDocument();
    expect(screen.getAllByText(`${(before.query_accuracy * 100).toFixed(1)}%`).length).toBeGreaterThan(0);
    expect(screen.getAllByText(`${(after.query_accuracy * 100).toFixed(1)}%`).length).toBeGreaterThan(0);
    expect(screen.getByText(/optimistic estimate, not an\s+independent test/)).toBeInTheDocument();
  });
});
