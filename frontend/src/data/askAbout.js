/**
 * The questions people ask next about a price they are looking at, worded in
 * the language the answer will come in: Hindi for Hindi and its sisters,
 * English otherwise. (The language picked still decides the answer's
 * language; the wording only has to be something the assistant understands.)
 */
export function questionsAbout({ crop, cropHi, place, language = 'auto' }) {
  const hindi = ['auto', 'hi', 'bho', 'mai'].includes(language);
  const name = hindi ? cropHi || crop : crop;
  return hindi
    ? [
        `${place} में ${name} अभी बेचें या रुकें?`,
        `${place} के पास ${name} का सबसे अच्छा भाव किस मंडी में है?`,
        `अगले हफ्ते ${place} में ${name} का भाव बढ़ेगा या घटेगा?`,
        `${name} का MSP कितना है?`,
      ]
    : [
        `Should I sell ${crop} in ${place} now or wait?`,
        `Which mandi near ${place} pays the most for ${crop}?`,
        `Will ${crop} prices in ${place} rise or fall next week?`,
        `What is the MSP for ${crop}?`,
      ];
}

// 'auto' means: let the service detect the language; anything else is fixed.
export const overrideFor = (language) => (language === 'auto' ? undefined : language);
