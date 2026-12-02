import report from '../data/accuracy.json';

const percent = (value) => `${(value * 100).toFixed(value >= 0.995 || value === 0 ? 0 : 1)}%`;

const NLP_FIELDS = [
  ['query_accuracy', 'Whole question right', 'पूरा सवाल सही'],
  ['crop_accuracy', 'Crop', 'फसल'],
  ['location_accuracy', 'District / state', 'जिला / राज्य'],
  ['intent_accuracy', 'What is being asked', 'सवाल का मकसद'],
  ['language_accuracy', 'Language', 'भाषा'],
];

const RETRIEVAL_FIELDS = [
  ['crop_precision', 'Passages about the asked crop'],
  ['clean_rate', 'Answers with no wrong-crop evidence'],
  ['seasonal_recall', "Crop's seasonal pattern found (trend and sell questions)"],
  ['place_precision', 'Price history from the asked place'],
];

const RAG_FIELDS = [
  ['answer_accuracy', 'Whole answer right', 'पूरा जवाब सही'],
  ['knowledge_accuracy', 'MSP, season, storage… answered with the fact', 'सवाल का तथ्य मिला'],
  ['answer_language_accuracy', 'Answered in the language asked', 'उसी भाषा में जवाब'],
];

const ABLATION = [
  ['retrieval_hit1_dense', 'Dense vectors only'],
  ['retrieval_hit1_lexical', 'BM25 keywords only'],
  ['retrieval_hit1_hybrid', 'Hybrid: BM25 + dense'],
  ['retrieval_hit1', 'Hybrid + detected topic'],
];

/** One bar per variant, on the same 0–100% scale. */
function Bars({ rows }) {
  return (
    <div className="space-y-2">
      {rows.map(([label, value, best]) => (
        <div key={label}>
          <div className="flex items-baseline justify-between gap-3 text-sm">
            <span className={best ? 'font-semibold' : ''}>{label}</span>
            <span className="tabular-nums">{percent(value)}</span>
          </div>
          <div className="mt-1 h-1.5 rounded-full bg-soil-100 dark:bg-soil-800" aria-hidden="true">
            <div
              className={`h-1.5 rounded-full ${best ? 'bg-navy-600 dark:bg-navy-300' : 'bg-soil-400'}`}
              style={{ width: `${value * 100}%` }}
            />
          </div>
        </div>
      ))}
    </div>
  );
}

/** Two bars on one scale: before in grey, after in green. */
function Comparison({ label, hint, before, after }) {
  return (
    <div className="py-2.5">
      <div className="flex items-baseline justify-between gap-3 text-sm">
        <span className="font-medium">
          {label}
          {hint && (
            <span lang="hi" className="muted ml-2 text-xs">
              {hint}
            </span>
          )}
        </span>
        <span className="tabular-nums">
          <span className="muted">{percent(before)}</span>
          <span aria-hidden="true" className="muted mx-1.5">→</span>
          <span className="font-semibold text-navy-800 dark:text-navy-100">{percent(after)}</span>
        </span>
      </div>
      <div className="mt-1.5 space-y-1" aria-hidden="true">
        <div className="h-1.5 rounded-full bg-soil-100 dark:bg-soil-800">
          <div className="h-1.5 rounded-full bg-soil-400" style={{ width: `${before * 100}%` }} />
        </div>
        <div className="h-1.5 rounded-full bg-soil-100 dark:bg-soil-800">
          <div className="h-1.5 rounded-full bg-navy-600 dark:bg-navy-300" style={{ width: `${after * 100}%` }} />
        </div>
      </div>
    </div>
  );
}

function Legend({ before, after }) {
  return (
    <p className="muted flex flex-wrap gap-4 text-xs">
      <span className="flex items-center gap-1.5">
        <span className="inline-block h-2 w-4 rounded-full bg-soil-400" /> {before}
      </span>
      <span className="flex items-center gap-1.5">
        <span className="inline-block h-2 w-4 rounded-full bg-navy-600 dark:bg-navy-300" /> {after}
      </span>
    </p>
  );
}

function Section({ eyebrow, title, hi, children }) {
  return (
    <section className="surface p-5 sm:p-7">
      <p className="eyebrow">{eyebrow}</p>
      <h2 className="mt-1 text-xl sm:text-2xl">{title}</h2>
      {hi && (
        <p lang="hi" className="muted text-sm">
          {hi}
        </p>
      )}
      <div className="mt-5">{children}</div>
    </section>
  );
}

export default function AccuracyPage() {
  const { current, history } = report;
  const unseen = history.first_unseen_runs?.holdout;
  const original = history.original_parser?.holdout;
  const coverage = current.coverage || {};
  const forecast = current.forecast || {};
  const forecastBefore = history.forecast_before || {};
  const rag = history.rag;
  const ragNow = current.rag || {};
  const december = history.december_pass;

  return (
    <div className="mx-auto max-w-4xl space-y-4 px-4 py-4 sm:space-y-6 lg:py-8">
      <header>
        <h1 className="text-2xl">How accurate is it?</h1>
        <p lang="hi" className="muted">
          यह कितना सही है — और यह कैसे मापा गया
        </p>
        <p className="muted mt-3 max-w-2xl text-sm leading-relaxed">
          A test set written alongside a parser only shows it handles what it was built for. So
          the questions below were written the other way round — from how farmers ask, without
          looking at the vocabulary — and the headline figure comes from a holdout set scored
          once, before any fix was made against it.
        </p>
      </header>

      <section className="surface p-4" aria-labelledby="coverage-title">
        <h2 id="coverage-title" className="text-base">
          What it understands · <span lang="hi">यह क्या-क्या समझता है</span>
        </h2>
        <dl className="mt-3 grid grid-cols-3 gap-y-3 sm:grid-cols-5">
          {[
            [coverage.crops, 'Crops', 'फसलें'],
            [coverage.districts, 'Districts', 'जिले'],
            [coverage.states, 'States & UTs', 'राज्य'],
            [coverage.pincode_prefixes, 'PIN regions', 'पिन क्षेत्र'],
            [coverage.languages, 'Languages', 'भाषाएँ'],
          ].map(([value, en, hi]) => (
            <div key={en} className="text-center">
              <dt className="sr-only">{en}</dt>
              <dd>
                <p className="text-xl font-bold tabular-nums text-navy-700 dark:text-navy-200">
                  {value}
                </p>
                <p className="text-xs font-medium">{en}</p>
                <p lang="hi" className="muted text-xs">
                  {hi}
                </p>
              </dd>
            </div>
          ))}
        </dl>
      </section>

      {unseen && original && (
        <Section
          eyebrow={`Unseen questions · ${unseen.n} queries in 7 languages`}
          title="Understanding the question"
          hi="सवाल समझना — नए, अनदेखे सवालों पर"
        >
          <Legend before="Original parser" after="This version, first run on the holdout" />
          <div className="mt-2 divide-y">
            {NLP_FIELDS.map(([key, label, hint]) => (
              <Comparison
                key={key}
                label={label}
                hint={hint}
                before={original[key]}
                after={unseen[key]}
              />
            ))}
          </div>
          <p className="muted mt-4 text-xs leading-relaxed">
            Holdout v2, scored once before any fix was made against it. The misses include
            crops and market towns deliberately left out of the vocabulary (mushroom, makhana,
            Tiptur) so the figure shows real coverage limits. A blind development set of{' '}
            {current.nlp?.challenge?.n} questions went from{' '}
            {percent(history.original_parser.challenge.query_accuracy)} to{' '}
            {percent(current.nlp.challenge.query_accuracy)}.
          </p>
        </Section>
      )}

      {rag?.first_unseen_run && (
        <Section
          eyebrow={`Unseen questions · ${rag.first_unseen_run.n} questions in 7 languages`}
          title="Was the farmer told what they asked?"
          hi="क्या किसान को वही बताया गया जो उसने पूछा?"
        >
          <Legend before="Original system" after="Knowledge base + answer plan, first run" />
          <div className="mt-2 divide-y">
            {RAG_FIELDS.map(([key, label, hint]) => (
              <Comparison
                key={key}
                label={label}
                hint={hint}
                before={rag.original_system.holdout[key] ?? rag.first_unseen_run[key]}
                after={rag.first_unseen_run[key]}
              />
            ))}
          </div>
          <h3 className="mt-6 text-sm font-semibold">
            Finding the card that answers it — first in the list (Hit@1)
          </h3>
          <div className="mt-3">
            <Bars
              rows={ABLATION.map(([key, label]) => [
                label, rag.first_unseen_run[key], key === 'retrieval_hit1',
              ])}
            />
          </div>
          <p className="muted mt-4 text-xs leading-relaxed">
            The original system answered a question about the support price, the season or
            storage with a mandi rate. These {rag.first_unseen_run.n} questions were written
            before the new system saw them and scored once. Everything fixed after that run is
            development data: the same questions now score{' '}
            {percent(ragNow.former_holdout?.answer_accuracy ?? 0)}, and the{' '}
            {ragNow.dev?.n} development questions{' '}
            {percent(ragNow.dev?.answer_accuracy ?? 0)} (the original system:{' '}
            {percent(rag.original_system.dev.answer_accuracy)}).
          </p>
        </Section>
      )}

      {december && (
        <Section
          eyebrow={`Fresh questions · ${december.measured}`}
          title="Did the latest accuracy pass help on new questions?"
          hi="क्या सुधार नए सवालों पर भी दिखा?"
        >
          <Legend before="Before the pass" after="After the pass, not yet fixed against" />
          <h3 className="mt-4 text-sm font-semibold">
            Understanding the question · {december.nlp_holdout_v3.before.n} questions
          </h3>
          <div className="mt-1 divide-y">
            {NLP_FIELDS.map(([key, label, hint]) => (
              <Comparison
                key={key}
                label={label}
                hint={hint}
                before={december.nlp_holdout_v3.before[key]}
                after={december.nlp_holdout_v3.after[key]}
              />
            ))}
          </div>
          <h3 className="mt-5 text-sm font-semibold">
            Knowledge answers · {december.rag_holdout_v2.before.n} questions
          </h3>
          <div className="mt-1 divide-y">
            {[
              ['answer_accuracy', 'Whole answer right', 'पूरा जवाब सही'],
              ['lead_accuracy', 'Answered from the right card', 'सही जानकारी से जवाब'],
              ['answer_language_accuracy', 'Answered in the language asked', 'उसी भाषा में'],
            ].map(([key, label, hint]) => (
              <Comparison
                key={key}
                label={label}
                hint={hint}
                before={december.rag_holdout_v2.before[key]}
                after={december.rag_holdout_v2.after[key]}
              />
            ))}
          </div>
          <p className="muted mt-4 text-xs leading-relaxed">
            Both sets were written and committed before the pass changed any code, and scored
            once before it and once after, reading only totals in between. The same developer
            wrote the sets and the fixes, so the second figure is an optimistic estimate, not an
            independent test. Fixed against since, they now score{' '}
            {percent(current.nlp?.['holdout-v3']?.query_accuracy ?? 0)} and{' '}
            {percent(ragNow.holdout_v2?.answer_accuracy ?? 0)} as development data; the next
            honest figure needs another fresh set.
          </p>
        </Section>
      )}

      <Section
        eyebrow="Retrieval (RAG)"
        title="Is the evidence about your crop and your mandi?"
        hi="क्या मिला संदर्भ आपकी फसल और आपकी मंडी का है?"
      >
        <Legend before="Plain similarity search" after="Crop-, place- and intent-aware retrieval" />
        <div className="mt-2 divide-y">
          {RETRIEVAL_FIELDS.map(([key, label]) => (
            <Comparison
              key={key}
              label={label}
              before={history.retrieval_before?.[key] ?? 0}
              after={current.retrieval?.[key] ?? 0}
            />
          ))}
        </div>
      </Section>

      <Section
        eyebrow={`Forecasting · 600 forecasts, 12 monthly origins, 7 days ahead`}
        title="Does the forecast beat just repeating today's price?"
        hi="क्या अनुमान, आज के भाव को दोहराने से बेहतर है?"
      >
        <div className="grid gap-3 sm:grid-cols-3">
          {[
            ['Naive (last week’s average)', forecast.baseline_mape, 'neutral'],
            ['Ridge, as shipped', forecastBefore.mape, 'neutral'],
            ['Ridge, tuned per series', forecast.mape, 'mandi'],
          ].map(([label, value, tone]) => (
            <div key={label} className="rounded-xl border p-4">
              <p className="muted text-xs">{label}</p>
              <p
                className={`mt-1 text-2xl font-bold tabular-nums ${
                  tone === 'mandi' ? 'text-mandi-700 dark:text-mandi-400' : ''
                }`}
              >
                {value?.toFixed(2)}%
              </p>
              <p className="muted text-xs">mean absolute % error</p>
            </div>
          ))}
        </div>
        <ul className="muted mt-4 space-y-1.5 text-sm">
          <li>
            Beats the naive forecast on {percent(forecast.win_rate)} of individual forecasts and on
            every one of the 50 crop–district series on average.
          </li>
          <li>
            Its 95% price range held the actual price {percent(forecast.interval_coverage)} of the
            time (the shipped model’s range was wider than needed:{' '}
            {percent(forecastBefore.interval_coverage)}).
          </li>
          <li>
            Measured on the bundled reference series, which are smoother than real mandi prices —
            the comparison with the naive forecast is the meaningful number, not the absolute
            error.
          </li>
        </ul>
      </Section>

      <Section
        eyebrow="Grounding"
        title="No invented prices"
        hi="कोई मनगढ़ंत भाव नहीं"
      >
        <p className="text-sm">
          <span className="text-3xl font-bold text-navy-700 dark:text-navy-200">
            {percent(current.grounding?.grounded_rate ?? 0)}
          </span>
          <span className="muted ml-2">
            of rupee figures in answers trace to a record, the trend model, the forecast, or
            arithmetic over them — and {current.grounding?.leaked ?? 0} unsupported figures
            reached an answer.
          </span>
        </p>
      </Section>

      <p className="muted text-center text-xs">
        Figures generated {current.generated} by <code>python -m eval.report</code>. Full method
        and every caveat: <code>docs/ACCURACY.md</code>.
      </p>
    </div>
  );
}
