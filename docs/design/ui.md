# Mini App ko'rinishi

Yo'nalish egasi bilan kelishilgan. Ishlaydigan ilova `app/` da, egasining ko'rigini kutyapti.

## G'oya

**Ekranning rangi kuningizni aytadi.** Ilova ochilgan zahoti, hali o'qimasdan ahvol ma'lum bo'ladi.

| Holat | Rang | Qachon |
|---|---|---|
| `calm` | laym | kechikkan ish yo'q |
| `late` | marjon | kamida bitta ish kechikdi |

Rang yagona belgi emas: tepadagi gap doim shu ahvolni so'z bilan ham aytadi.

## Ilhom

Egasiga [flowre.io](https://flowre.io/) yoqadi, unga yaqin bo'lishini so'ragan. Undan olinadi: och fon, qoraga
yaqin yashil, laym va marjonning katta bloklari, yirik zich sarlavha, qiya kesilgan chegara. Olinmaydi: logotip,
shrift fayli, rasm, matn, sahifa nusxasi. [Higgsfield](https://higgsfield.ai/) ham yoqadi (qora fon, laym), lekin
u rasm va videoga tayanadi, bizda esa ekran matnli.

## Ranglar

| Token | Qiymat | Vazifa |
|---|---|---|
| `--paper` | `#F7F7F1` | fon, tungi rejimda matn |
| `--ink` | `#131811` | matn, tungi rejimda fon |
| `--lime` | `#C6F648` | `calm` maydoni, asosiy tugma belgisi |
| `--coral` | `#FD8358` | `late` maydoni |
| `--muted` | `#575D54`, tunda `#AAACA4` | ikkinchi darajali matn |
| `--sheet-dark` | `#1E221B` | tungi rejimda ro'yxat foni |

Kontrast hisoblangan: ink/laym 14.4, ink/marjon 7.4, muted/paper 6.3, muted/sheet tunda 7.0.
Marjon och fonda matn rangi bo'la olmaydi (2.3): kechikkan muddat ink rangda, marjon belgi bilan yoziladi.
Tungi rejimda laym va marjon maydonlari o'zgarmaydi.
Rejim Telegram'dan olinadi (`colorScheme`).

## Shrift

Bitta oila: **Onest** (lotin va kirill, `oʻ` uchun). Fayllar ilova bilan birga turadi, tashqaridan yuklanmaydi.
Tepadagi gap 40/40, 800, zich; task nomi 17/22, 600; matn 15/21, 400; kichik 13/18, 500. Eng kichigi 13.

## Tuzilish

```
┌──────────────────────────────┐
│ marjon                       │
│                              │
│ Bugun 3 ta ish.              │   chapga tekislangan
│ Bittasi kechikdi.            │
│                         ___/ │   qiya chegara
│ __________------             │
│                              │
│ Subscriptions                │
│ DD-6            2 kun kechikdi │
│ ──────────────────────────── │
│ Agni post-call tags          │
│ DD-4                   bugun │
│                              │
│ Sizdan javob kutyapti        │
│ Narxlar bo'yicha qaror nima? │
│ CTO, Billing    3 soat oldin │
│                              │
│  Bugun    Chatlar   Xabarlar │   bosh barmoq yetadigan joyda
└──────────────────────────────┘
```

- **Qiya chiziq ilovaning belgisi, u ufq.** Bir xil qiyalik uch joyda: maydon chegarasi, kechikkan muddat belgisi, tanlangan bo'lim ostidagi laym.
- Maydondagi doira quyosh: soat bilan ko'tariladi va botadi (06:00-20:00), tunda ko'rinmaydi.
- Butun jasorat bitta joyda: rangli maydon. Qolgani sokin va zich.
- Holat o'zgarganda rang bir marta oqib o'tadi (300 ms). Boshqa bezak harakat yo'q. `prefers-reduced-motion` da darhol almashadi.
- Bosiladigan joy kamida 44 px. Telegram'ning xavfsiz chegaralari hisobga olinadi.

## Bot xabarlari

- Tepada rasm: ilovadagi rangli maydon, ufq va o'sha kunning gapi (`uv run scripts/banners.py`, gap `lib/day.js` dan). Ko'rinish o'zgarsa
  `lib/banner.js` dagi `VERSION` oshiriladi. 9 tadan ko'p ish bo'lsa, rasm o'rniga matnli sarlavha.
- Ilovani ochadigan tugma hamma joyda **Dash**. Buyruq faqat `/start`: qolgani ilovada.
- Tasdiq so'raydigan xabar bitta: tugma bosilgach yangisi kelmaydi, o'sha xabar joyida o'zgaradi (`lib/notice.js`).
- Qaror kutayotgan narsa hamma joyda bir xil belgilanadi: marjon qiya belgi (qatorda ham, Xabarlar yorlig'ida ham).

## Tezlik

Egasining talabi: ochilganda kutdirmasin, silliq ishlasin. ⚠️ Raqamlar taxminiy chegara, 0-bosqich o'lchovidan keyin aniqlanadi.

- Ochilganda oxirgi ma'lumot `localStorage` dan **tarmoqni kutmasdan** chiziladi, yangisi orqada yuklanadi va joyida almashadi.
  Aylanma yuklanish belgisi va bo'sh oq ekran yo'q. Birinchi marta ochilganda rangli maydon HTML'ning o'zida turadi.
- Birinchi ko'rinish: qayta ochilganda 0,5 soniyagacha, birinchi marta 1,5 soniyagacha (egasining telefonida).
- JS va CSS birga 90 KB gacha (gzip). React'dan boshqa kutubxona yo'q. Bugun'dan boshqa sahifalar bosilganda yuklanadi,
  lekin birinchi ko'rinishdan keyin oldindan olib qo'yiladi.
- Shrift: bitta o'zgaruvchan `woff2`, faqat kerakli belgilar, 60 KB gacha, `font-display: swap`.
- `telegram-web-app.js` birinchi chizishni to'smaydi (`defer`).
- Bitta ekran bitta endpoint chaqiradi. Bot MCP'ni ekran ochilganda emas, jadvalda o'qiydi.
- Harakat faqat `transform` va `opacity` bilan. Tugma bosilgani darhol ko'rinadi, server javobi keyin tasdiqlaydi.

## Bo'lmasin

Gradient, bir xil yumaloq kartochkalar to'plami, kulrang soya, bezak emoji, BOSH HARFLI yorliqlar, `A · B · C`,
tugmada strelka, foydasiz raqam va diagrammalar, "Xush kelibsiz" kabi bo'sh gaplar.

## Matn

Sodda o'zbekcha, amal fe'l bilan: "Yubor", "Bajarildi", "To'xtat". Bitta amal hamma joyda bitta nom bilan. Xato nima
bo'lgani va nima qilishni aytadi: "Kompyuter o'chiq. Yoqilganda boshlanadi."
