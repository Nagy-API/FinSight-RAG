export const NAMES = { AAPL: ['Apple', 'أبل'], AMZN: ['Amazon', 'أمازون'], GOOGL: ['Alphabet', 'ألفابت'], META: ['Meta', 'ميتا'] };

// Fin speaks for himself. In Arabic his name is also the word for "where".
export const TEXT = {
  en: {
    brand: 'Fin', other: 'عربي', code: 'Code on GitHub', title: 'Ask me. I’ll pull the line.',
    lead: 'I’m Fin. I live under 36 pages of reports from Apple, Amazon, Alphabet and Meta. Ask for a number, and I bring you the line it was printed on.',
    label: 'Your question', ask: 'Ask', placeholder: 'How much did Meta earn?',
    and: ' and ', all: 'all four companies', pageOf: (c, p) => `${c}, page ${p}`, original: 'Open the original report',
    looking: 'Let me look.', wake: 'Swimming down', words: c => `Sorting the pages from ${c} by the words you used`, meaning: 'Sorting them again by what you meant', read: p => `Reading ${p}`, write: 'I have the pages. Working out the answer',
    here: 'Got it.', found: p => `Printed in ${p}`, lost: 'Not in my sea.', lostWhy: 'These reports don’t say, so my lamp stays off. I don’t guess.',
    proof: n => n === 1 ? 'Press the number to see its line again.' : 'Press any number and I’ll pull its line.',
    loose: n => n === 1 ? 'The dashed number is not printed on the page. I calculated or rounded it, so check it.' : 'The dashed numbers are not printed on the page. I calculated or rounded them, so check them.',
    limit: 'That’s a lot of questions. Let me rest a few minutes, or press one below.',
    busy: 'I can only take a couple of new questions a minute, and others got here first. Try again in a minute, or press one below.',
    down: 'I lost that one. Ask me again, or press one below.', long: 'Too long for me. Keep it under 300 characters.',
    poke: ['Careful. Teeth.', 'That tickles.', 'Ask me something instead.'], hold: 'Go on, hold it. Shine it on the pages.',
    advice: 'I summarize reports. I don’t give investment advice.', tested: 'How I was tested', by: 'Made by Youssef Nagy'
  },
  ar: {
    brand: 'فين', other: 'English', code: 'الكود على GitHub', title: 'الرقم فين؟ اسألني.',
    lead: 'اسمي فين، وشغلتي أقولك الرقم فين. عايش تحت 36 صفحة من تقارير أبل وأمازون وألفابت وميتا. اسألني عن رقم، وأشدّلك السطر اللي مكتوب فيه.',
    label: 'سؤالك', ask: 'اسأل', placeholder: 'ميتا كسبت كام؟',
    and: ' و', all: 'الشركات الأربعة', pageOf: (c, p) => `${c}، صفحة ${p}`, original: 'افتح التقرير الأصلي',
    looking: 'ثواني أدوّر.', wake: 'نازل تحت', words: c => `برتّب صفحات ${c} بالكلام اللي قلته`, meaning: 'وبرتّبها تاني باللي تقصده', read: p => `بقرا ${p}`, write: 'الصفحات معايا، بطلّع الإجابة',
    here: 'لقيتها.', found: p => `مكتوب في ${p}`, lost: 'مش في بحري.', lostWhy: 'التقارير دي ماقالتش، فطفيت الفانوس. أنا مابخمّنش.',
    proof: n => n === 1 ? 'دوس على الرقم تشوف سطره تاني.' : 'دوس على أي رقم وأشدّلك سطره.',
    loose: n => n === 1 ? 'الرقم اللي حواليه خط متقطع مش مكتوب في الصفحة. أنا حسبته أو قرّبته، فراجعه.' : 'الأرقام اللي حواليها خط متقطع مش مكتوبة في الصفحة. أنا حسبتها أو قرّبتها، فراجعها.',
    limit: 'أسئلة كتير عليّا. سيبني أرتاح كام دقيقة، أو دوس على سؤال من دول.',
    busy: 'بقدر على سؤالين جداد تقريباً في الدقيقة، وفيه ناس سبقتك. جرّب بعد دقيقة، أو دوس على سؤال من دول.',
    down: 'السؤال ده فلت مني. اسألني تاني، أو دوس على سؤال من دول.', long: 'طويل عليّا. خلّيه أقل من 300 حرف.',
    poke: ['حاسب، سنان.', 'بغير يا عم.', 'اسألني أحسن.'], hold: 'امسكه عادي، ونوّر بيه على الصفحات.',
    advice: 'أنا بلخّص تقارير، ومابنصحش في الاستثمار.', tested: 'اتجرّبت إزاي', by: 'من شغل يوسف ناجي'
  }
};
