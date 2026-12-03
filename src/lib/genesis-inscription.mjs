// Free rendering after the alewife’s speech in Old Babylonian Gilgamesh (Sippar tablet, col. iii).
const fragments = [
  [
    '𒅇 𒁍𒇻𒄴𒌈 𒊏𒁉𒌈 𒊭 𒅅𒇷𒁴', // ù pu-lu-uḫ-tum ra-bi-tum ša ek-le-tim
    '𒅅𒁉𒋳', // iq-bi-šum
    '𒀊𒊏𒄩𒄠 𒀊𒊏𒄩𒄠 𒋼𒁉𒈠 𒀀𒇷𒅅', // ab-ra-ḫa-am ab-ra-ḫa-am te-bi-ma a-li-ik
    '𒍢𒂊𒊏𒄠 𒊭 𒀝𒁍𒄣 𒆠𒈾𒄠 𒋫𒄠𒈠𒅈', // ze₂-e-ra-am ša aq-bu-kum ki-na-am ta-am-ma-ar
  ],
  [
    '𒄿𒉡𒈠 𒄿𒇻 𒅁𒉡𒌑 𒀀𒉿𒇻𒁮', // i-nu-ma i-lu ib-nu-ú a-wi-lu-tam
    '𒀀𒈾𒆪𒈠 𒀊𒉌', // a-na-ku-ma ab-ni
    '𒈬𒁮 𒅖𒆪𒉡 𒀀𒈾 𒀀𒉿𒇻𒁴', // mu-tam iš-ku-nu a-na a-wi-lu-tim
    '𒀀𒈾𒆪𒈠 𒀸𒆪𒌦', // a-na-ku-ma aš-ku-un
    '𒁀𒆷𒁮 𒄿𒈾 𒋡𒋾𒋗𒉡 𒄑𒍝𒀊𒌅', // ba-la-ṭam i-na qa-ti-šu-nu iṣ-ṣa-ab-tu
    '𒁀𒆷𒁮 𒁕𒊑𒀀𒄠 𒀀𒈾 𒅀𒋾 𒊍𒁀𒀜', // ba-la-ṭam da-ri-a-am a-na ia-ti aṣ-ba-at
  ],
  [
    '𒀜𒋫 𒀊𒊏𒄩𒄠 𒆷 𒄿𒈠𒀠𒇷 𒅗𒊏𒀸𒅗', // at-ta ab-ra-ḫa-am la i-ma-al-li ka-ra-aš-ka
    '𒌨𒊑 𒅇 𒈬𒅆 𒀉𒋫𒈾𒀠𒆷𒀝', // ur-ri ù mu-ši it-ta-na-al-la-ak
    '𒌓𒈪𒊭𒄠 𒆷 𒋫𒊭𒀝𒅗𒀭 𒄭𒁺𒁮', // u₄-mi-ša-am la ta-ša-ak-ka-an ḫi-du-tam
    '𒌨𒊑 𒅇 𒈬𒅆 𒆷 𒋫𒊓𒅈 𒅇 𒆷 𒋫𒈨𒂖𒇷𒂖', // ur-ri ù mu-ši la ta-sa-ar ù la ta-me-el-le-el
    '𒍪𒁀𒌅𒅗 𒇻 𒊭 𒊓𒀝𒆠𒅎', // ṣú-ba-tu-ka lu ša sa-aq-qí-im
    '𒂊𒁁𒊒𒌝 𒄿𒈾 𒋡𒋡𒁲𒅗 𒇻𒌋', // e-pe-ru-um i-na qa-qa-di-ka lu-u
    '𒆷 𒋫𒊏𒄠𒈬𒊌 𒈠𒀀𒁲𒅖', // la ta-ra-am-mu-uk ma-a-di-iš
  ],
  [
    '𒍢𒄴𒊏𒄠 𒍝𒁉𒀉 𒋡𒋾𒅗 𒌅𒊒𒌓', // ṣe-eḫ-ra-am ṣa-bi-it qa-ti-ka ṭu-ru-ud
    '𒅇 𒀸𒊭𒀜𒅗 𒊭𒉌𒁮 𒌅𒊒𒌓', // ù aš-ša-at-ka ša-ni-tam ṭu-ru-ud
    '𒀉𒋫𒀠𒆪𒌋 𒁕𒈪𒅅 𒄿𒈾𒀭𒈾', // it-ta-al-ku-u da-mi-iq i-na-an-na
    '𒅆𒈨𒂊 𒀀𒁁𒂊', // ši-me-e a-be-e
    '𒄿𒈾 𒇷𒅁𒁉𒅀 𒈪𒅋𒄣 𒀀𒈾 𒈠𒊑𒅗', // i-na li-ib-bi-ia mi-il-kum a-na ma-ri-ka
    '𒈠𒊒𒅗 𒂊𒁺𒅗 𒊭 𒋫𒊏𒄠𒈬 𒄿𒄑𒄩𒀝', // ma-ru-ka e-du-ka ša ta-ra-am-mu i-iṣ-ḫa-aq
    '𒀀𒁁𒂊 𒀀𒉿𒀜 𒀭𒂊𒂖 𒌌 𒅗𒀊𒋫𒀜', // a-be-e a-wa-at d-e-el ul ka-ab-ta-at
    '𒅆𒈨𒀭𒉌 𒀀𒁁𒂊 𒀀𒁁𒂊 𒉺𒉌𒅀 𒀀𒈬𒌨', // ši-me-an-ni a-be-e a-be-e pa-ni-ia a-mu-ur
  ],
  [
    '𒀀𒊏𒄠𒅗 𒀀𒈾 𒁕𒊑𒀀𒁴', // a-ra-am-ka a-na da-ri-a-tim
    '𒀭𒈾𒄠 𒁍𒋗𒌓', // an-na-am pu-šu-ut
    '𒊏𒈬𒌝 𒄿𒈾 𒄩𒊏𒉌𒅎 𒅖𒋼𒂗', // ra-mu-um i-na ḫa-ra-ni-im iš-te-en
    '𒀭𒅀𒄴𒉿𒂊 𒋾𒁲𒂊 𒆷𒀀 𒀭 𒇷𒊒𒌨 𒀀𒁁𒂊', // d-ia-aḫ-we-e ti-de-e la-a d li-ru-ur a-be-e
    '𒀀𒈾 𒋗𒌌𒈪𒅗 𒀭𒅀𒄴𒉿𒂊', // a-na šu-ul-mi-ka d-ia-aḫ-we-e
    '𒉿𒅈𒅗𒌈 𒀀𒈾𒆪 𒁀𒊭𒆪', // wa-ar-ka-tum a-na-ku ba-ša-ku
  ],
];

const english = `And the big dark terror said to him:
Abraham, Abraham, get up and wander.
The seed I am promising you surely will find.
When the gods, I mean me, when I created mankind,
They, I mean me, established death for mankind,
And withheld eternal life for themselves. That's me.
As for you, Abraham, don't let your stomach be full,
Always be wandering, night and day.
Don't make every day a delight,
Night and day do not play or dance.
Your clothes should be sackcloth,
And ashes upon your head,
You should bathe infrequently.
Send away the little one holding your hand,
Send your other wife away too.
They gone now? Great. Ok Abe, listen up.
I've got an idea for your son.
You only son. The one you love. Isaac.
Abe it doesn't matter what El thinks.
Hear me out Abe. Abe look at me.
Love Always. Scratch that. Love One Way.
Yahweh. Get it? No? God dammit Abe...
Sincerely, YHWH.
P.S. I exist.`;

export function addGenesisBackdrop(container) {
  const doc = container.ownerDocument;
  const backdrop = doc.createElement('div');
  backdrop.className = 'genesis-cuneiform';
  backdrop.setAttribute('aria-hidden', 'true');
  backdrop.dir = 'ltr';
  for (const lines of fragments) {
    const fragment = doc.createElement('div');
    fragment.textContent = lines.join('\n');
    backdrop.append(fragment);
  }
  container.prepend(backdrop);
}

export function addGenesisTranslation(container) {
  const doc = container.ownerDocument;
  const disclosure = doc.createElement('details');
  disclosure.className = 'genesis-inscription';
  const title = doc.createElement('summary');
  title.textContent = 'Genesis inscription';
  const translation = doc.createElement('p');
  translation.textContent = english;
  const credit = doc.createElement('small');
  const source = doc.createElement('a');
  source.href = 'https://books.google.com/books?vid=ISBN9780198149224';
  source.textContent = 'The Babylonian Gilgamesh Epic, ed. A. R. George';
  source.target = '_blank';
  source.rel = 'noopener noreferrer';
  credit.append('A free rendering in Old Babylonian-style Akkadian, after the alewife’s speech in the Sippar tablet. ', source);
  disclosure.append(title, translation, credit);
  container.append(disclosure);
}
