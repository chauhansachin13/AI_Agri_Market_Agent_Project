# Regional languages

The report ships Hindi and English and states the gap directly: over 60% of
target farmers speak Bhojpuri, Maithili, Bengali, Marathi or Tamil, and an
interface in formal Hindi alone excludes them. Section 6.3 asks for that
expansion.

## Supported languages

| Code | Language | Script | Speech tag |
|---|---|---|---|
| `en` | English | Latin | `en-IN` |
| `hi` | हिंदी | Devanagari | `hi-IN` |
| `bho` | भोजपुरी | Devanagari | `hi-IN` ¹ |
| `mai` | मैथिली | Devanagari | `hi-IN` ¹ |
| `mr` | मराठी | Devanagari | `mr-IN` |
| `bn` | বাংলা | Bengali | `bn-IN` |
| `ta` | தமிழ் | Tamil | `ta-IN` |

¹ No browser recogniser exists for Bhojpuri or Maithili, so they borrow Hindi.
This is imperfect — Section 6.2 already records that Hindi recognition degrades
on these accents — and it is better than having no voice input at all. The
typed path is never taken away.

## Adding a language

Add one `LanguageSpec` to `app/i18n/registry.py`, and the language's crop
names as one more column in `app/nlp/crops.py`.

```python
GUJARATI = LanguageSpec(
    code="gu",
    name="ગુજરાતી",
    english_name="Gujarati",
    script="gujarati",
    speech_tag="gu-IN",
    markers=("કેટલું", "છે", "ભાવ"),
    crop_names=labels_for("gu"),   # from the commodity table
    intent_triggers={"price_query": ("ભાવ", "કિંમત"), ...},
    templates={"price": "...", "sell": "...", ...},
)
```

A test enforces that every registered language can fill every template slot, so
a half-finished entry fails the suite rather than silently emitting empty
sentences.

## Detection

Two stages, in order.

**1. Script.** Bengali and Tamil own their Unicode blocks, so a query in either
is settled immediately.

Presence of an Indic script decides the language even when Latin characters
outnumber it. Romanised place names and English loanwords are long — *"Patna
में tomato का rate क्या है"* is majority-Latin by character count — and
answering that in English is exactly the exclusion this system exists to remove.

**2. Markers.** Hindi, Bhojpuri, Maithili and Marathi all use Devanagari, so
script cannot separate them. Diagnostic function words decide: `बा` is
Bhojpuri, `अछि` is Maithili, `आहे` is Marathi, and none appears in standard
Hindi. Hindi wins ties, being both the most common input and the safest
fallback for the group.

### Morphology, and two traps in it

Some of the strongest signals are inflections rather than words.

**Bhojpuri's `-ईं` imperative** (बेचीं, रुकीं, बताईं) is matched by regex —
enumerating every verb would be endless. But `नहीं`, `कहीं` and `यहीं` are
extremely common Hindi words with the same ending, so the pattern carries a
negative lookbehind on `ह`. Python's `\b` is also unreliable straight after a
Devanagari combining mark, so the word end is asserted explicitly.

**Maithili's `-ब` verbal** (बेचब "will sell", रुकब "will wait") is the opposite
case: here the regex is the trap. `खराब`, `जवाब` and `मतलब` are ordinary Hindi
words ending in `-ब`, and `खराब` in particular is very likely in a crop query.
So the verb forms are enumerated instead.

Both traps have regression tests.

## Crop and place extraction

Crops come from one table (`app/nlp/crops.py`: 108 Agmarknet commodities, each
named in all seven languages with its romanised and inflected forms) and places
from the gazetteer (`app/nlp/gazetteer.py`: 555 districts in every state and
union territory with mandis, with old names, market towns and 369 PIN
prefixes). Both are matched by `app/nlp/textnorm.py`.

**Spelling folding.** Both the vocabulary and the query are folded to one key:
Devanagari and Bengali lose the nukta, anusvara and chandrabindu and merge long
and short i/u; श/ष fold to स and ळ to ल; Latin collapses doubled letters, merges
aa/ee/oo and drops the aspirate h. गेहूं, गेहूँ, गेंहू and गेहू become one word;
so do pyaz/pyaaz, gobi/gobhi and Nasik/Nashik.

**Inflection.** Indic case endings fuse to the word and often replace its final
vowel sign: Marathi कांदा (onion) becomes कांद्याचा, Tamil சேலம் (Salem) becomes
சேலத்தில். The matcher adds the stems inflection produces (कांद, the Marathi
oblique मक्य, the Tamil doubled stop சேலத்) and lets a long form take any
ending. A short form — three letters is not enough to tell तूर (pigeon pea) from
तुरंत (immediately) — must stand alone or take a listed ending.

**Words inside words.** Places are found first and blanked out before crops are
matched, so পাট (jute) is not read inside পাটনা (Patna); multi-word crop names
are blanked before places, so शिमला मिर्च is capsicum, not Shimla. A place name
that is also an ordinary word (गया is "went", गुना "times", mandi "market") needs a
place context — a locative after it, a preposition before it, or its state in
the same question.

**Typos.** A Latin word one edit away from a vocabulary form (two for long
words; transpositions count once) is accepted when it is not a common query
word: "oinon", "tomatoe", "wheet", "musterd".

English plurals are handled separately, including the `-oes` cases: farmers
write "tomatoes" and "onions", and the lexicon stores singulars.

## Answer generation

Answers are assembled from per-language templates whose slots hold only numbers
and proper nouns. **Nothing that matters is machine-translated.** A
mistranslated sentence containing "₹2,714 per quintal" is a real risk to a
farmer, and the template path removes it by construction.

NLLB-200 is used only for free text with no template — an LLM-written answer,
for instance — and only when `transformers` is installed. Otherwise the text is
returned untranslated and marked as such, which is better than emitting a
mangled price.

Three languages are always produced: the farmer's own, plus English and Hindi,
so `english_answer` and `hindi_answer` stay populated for clients written
against the report's Section 4.7 schema even when the farmer wrote in Tamil.

## Place names

State and district names render in Devanagari for `hi`, `bho`, `mai` and `mr`,
in Bengali and Tamil where the gazetteer has a form (every district of West
Bengal and Tamil Nadu, and the major cities elsewhere), and in English
otherwise — never as a guessed transliteration. **Mandi names are never transliterated** — a farmer
looks for the name painted on the yard gate, which is the one Agmarknet
publishes.
