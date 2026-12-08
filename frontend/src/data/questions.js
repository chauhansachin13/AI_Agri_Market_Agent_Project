/**
 * Questions and voice settings shared by the home page and the chat, kept
 * apart from both so the home page can offer them without loading the chat.
 */

// Recognition tags per language. Bhojpuri and Maithili have no dedicated
// recogniser, so they borrow Hindi — imperfect, and better than nothing.
export const SPEECH_TAGS = {
  en: 'en-IN', hi: 'hi-IN', bho: 'hi-IN', mai: 'hi-IN',
  mr: 'mr-IN', bn: 'bn-IN', ta: 'ta-IN',
};

// One tap asks the question. Each language gets questions about its own
// region's crops and mandis; Bhojpuri and Maithili use the Hindi set.
const SUGGESTIONS = {
  en: [
    'What is the tomato price in Warangal?',
    'Should I sell onions now or wait?',
    'What is the MSP of wheat this year?',
    'How do I store onions so they do not rot?',
    'Who is buying maize near Warangal?',
    'What will the weather be in Warangal this week?',
  ],
  hi: [
    'वारंगल में टमाटर का क्या रेट है?',
    'क्या मुझे अभी प्याज बेच देना चाहिए?',
    'इस साल गेहूं का MSP कितना है?',
    'प्याज को सड़ने से कैसे बचाएं?',
    'वारंगल के पास मक्का कौन खरीद रहा है?',
    'इस हफ्ते वारंगल में मौसम कैसा रहेगा?',
  ],
  mr: [
    'नाशिकमध्ये कांद्याचा भाव काय आहे?',
    'कांदा आता विकू की थांबू?',
    'यंदा सोयाबीनचा हमीभाव किती आहे?',
    'कांदा जास्त दिवस कसा साठवावा?',
    'नाशिकमध्ये कांदा कोण खरेदी करतो?',
    'या आठवड्यात पुण्यात हवामान कसे राहील?',
  ],
  bn: [
    'হুগলিতে আলুর দাম কত?',
    'আলু এখন বিক্রি করব নাকি অপেক্ষা করব?',
    'এ বছর ধানের এমএসপি কত?',
    'আলু কীভাবে রাখব যাতে নষ্ট না হয়?',
    'বর্ধমানে ধান কে কিনছে?',
    'এই সপ্তাহে কলকাতায় আবহাওয়া কেমন থাকবে?',
  ],
  ta: [
    'கோயம்புத்தூரில் தக்காளி விலை என்ன?',
    'இப்போது வெங்காயம் விற்கலாமா, காத்திருக்கலாமா?',
    'இந்த ஆண்டு நெல்லுக்கு ஆதரவு விலை என்ன?',
    'வெங்காயம் அழுகாமல் எப்படி சேமிப்பது?',
    'தஞ்சாவூரில் நெல் யார் வாங்குகிறார்கள்?',
    'இந்த வாரம் மதுரையில் வானிலை எப்படி இருக்கும்?',
  ],
};

export const suggestionsFor = (language) =>
  SUGGESTIONS[language] || SUGGESTIONS[language === 'en' ? 'en' : 'hi'];
