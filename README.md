# OraliqTizim

Universitet uchun yozma oraliq nazorat tizimi. Talaba o'z guruhining savol bazasidan tasodifiy tanlangan savollarga javob yozadi, javobni AI dastlab tekshirib ball taklif qiladi, yakuniy bahoni esa **ustoz tasdiqlaydi**. Tizim TATU LMS uslubidagi interfeysga mos qilib yozilgan.

## Asosiy imkoniyatlar

**Talaba**

- LMS ID (login) va parol bilan kiradi, captcha va OneID bilan kirish ham ulangan (ixtiyoriy).
- Faqat o'z guruhiga ochilgan oraliqlarni ko'radi.
- Savollar guruhning savol bazasidan tasodifiy tanlanadi va talabaga biriktirib qo'yiladi (sahifani yangilasa ham o'zgarmaydi).
- Har savolga bitta katta maydonda javob yozadi, javob har 30 soniyada avtomatik saqlanadi.
- Vaqt serverda hisoblanadi, vaqt tugasa javoblar avtomatik topshiriladi.
- Oraliq tugagach ballni va ustoz izohini ko'radi. Yopilgan oraliq ro'yxatda qoladi.
- Interfeys tilini (o'zbek, rus, ingliz) va parolini profil sozlamalarida o'zgartiradi.

**Ustoz**

- Savollarni Excel fayldan yuklaydi va ularni o'z guruhlariga biriktiradi.
- Oraliq yaratadi: guruhlar, davomiylik, savollar soni, har savol o'rniga ball taqsimoti, savollar manbai (Excel to'plami yoki mavzu).
- Talaba javobini ko'radi, AI taklifini tasdiqlaydi, o'zgartiradi yoki o'zi baholaydi.
- Qoida buzilishlarini (boshqa oynaga o'tish, nusxalash urinishi va boshqalar) ko'radi.
- Oraliqni yopadi: talabalar uni bajara olmaydi, lekin natijani ko'radi.

**Admin**

- Foydalanuvchilar, guruhlar va rollarni Django admin panelida boshqaradi.

## Himoya va ishonchlilik

- Javob versiya raqami bilan saqlanadi: kechikib kelgan avtosaqlash topshirilgan javobni bosib keta olmaydi (poyga holatidan himoya).
- Javob maydonida nusxalash, qo'yish, o'ng tugma, chop etish va DevTools tugmalari bloklanadi va qayd etiladi. Boshqa oyna yoki tabga o'tilsa, ekran vaqtincha qulflanadi.
- Oraliq davom etayotgan talaba tizimdan chiqa olmaydi.
- Ustoz faqat o'z guruhini ko'radi, talaba esa faqat o'z urinishini.

Muhim: brauzer tomonidagi bloklar **qisman himoya va qayd**, mutlaq nazorat emas. Telefon kamerasi, boshqa qurilma yoki skrinshot vositalarini to'liq to'sib bo'lmaydi. Jiddiy imtihon kompyuter xonasida, kuzatuv ostida o'tkazilishi kerak.

## AI qanday ishlaydi

1. Talaba topshirgach, javob fon rejimida Gemini'ga yuboriladi (talabaning ismi va LMS ID si yuborilmaydi, faqat savol va javob matni).
2. AI har javobga ball va qisqa izoh **taklif** qiladi.
3. Ustoz baholash oynasida taklifni ko'radi va «Baholarni saqlash» ni bosgandagina baho qo'yiladi. Baho manbasi saqlanadi: o'zi baholagan, AI tasdiqlangan yoki AI o'zgartirilgan.
4. AI ishlamasa yoki o'chirilgan bo'lsa (`AI_ENABLED=False`), tizim ishlayveradi va ustoz qo'lda baholaydi.

## Texnologiyalar

| Qism               | Texnologiya                                                         |
| ------------------ | ------------------------------------------------------------------- |
| Til va freymvork   | Python, Django                                                      |
| Ma'lumotlar bazasi | PostgreSQL                                                          |
| Frontend           | Django shablonlari, oddiy JavaScript (`exam.js`, `app.js`), CSS |
| AI                 | Google Gemini API (`google-genai`)                                |
| Excel              | `openpyxl`                                                        |
| Captcha, OneID     | Google reCAPTCHA v2, OneID (`requests`)                           |

## Arxitektura

Qatlamli monolit (Django MTV + servis qatlami). Biznes qoidalar `services.py` da, ko'rinishlar (`views.py`) yupqa.

```
OraliqTizim/
├── manage.py
├── config/            sozlamalar (settings.py) va manzillar (urls.py)
├── apps/
│   ├── base/          umumiy model, rolga qarab yo'naltirish, alifbo o'tkazish skripti
│   ├── accounts/      foydalanuvchi, guruh, kirish (captcha, OneID), profil sozlamalari
│   ├── bank/          savollar bazasi, Excel yuklash, ustozning "Savollar bazasi"
│   └── exams/         oraliq, urinish, javob, baho, AI, qoida buzilishlari
├── templates/         HTML sahifalar (student/, teacher/, registration/, accounts/)
├── static/            css/, js/, img/
├── locale/            tarjima fayllari
├── data/              namuna Excel fayl
├── requirements.txt
└── .env.example
```

## O'rnatish (Windows, PowerShell)

Talab: Python 3.12 yoki yangiroq, PostgreSQL, Git.

```powershell
git clone <repozitoriy havolasi>
cd OraliqTizim
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

**1. Bazani yarating** (psql yoki pgAdmin'da), masalan `oraliqtizim_db` nomi bilan.

**2. `.env` faylini yarating:** `.env.example` dan nusxa oling va to'ldiring. `.env` ni hech qachon Git'ga yuklamang.

```
SECRET_KEY=
DEBUG=True
DB_NAME=oraliqtizim_db
DB_USER=postgres
DB_PASSWORD=
DB_HOST=localhost
DB_PORT=5432

AI_ENABLED=False
GEMINI_API_KEY=
AI_MODEL=gemini-3.5-flash
AI_THINKING_LEVEL=low

RECAPTCHA_SITE_KEY=
RECAPTCHA_SECRET_KEY=

ONEID_CLIENT_ID=
ONEID_CLIENT_SECRET=
ONEID_SCOPE=
ONEID_REDIRECT_URI=http://127.0.0.1:8000/accounts/oneid/callback/
```

`AI_ENABLED`, captcha va OneID kalitlari bo'sh qolsa, tegishli imkoniyat o'chiq turadi. `SECRET_KEY` uchun tasodifiy uzun qator yarating:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(50))"
```

**3. Migratsiya va birinchi administrator:**

```powershell
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Brauzerda `http://127.0.0.1:8000/` oching.

## Birinchi ishga tushirish tartibi

1. `/admin/` ga administrator bilan kiring.
2. **Guruhlar** bo'limida guruh yarating.
3. **Foydalanuvchilar** bo'limida ustoz yarating (rol: O'qituvchi) va guruhga biriktiring (guruhning "O'qituvchi" maydoniga qo'ying).
4. Talabalarni yarating: rol **Talaba**, login sifatida LMS ID (kichik harfda), guruhni tanlang.
5. Ustoz sifatida kirib, **Savollar bazasi → Excel dan yuklash** orqali savollarni guruhga yuklang.
6. **+ Yangi oraliq** orqali oraliq yarating: guruh, davomiylik, jami ball va uning savollarga taqsimoti, savollar manbai.
7. Talaba kirib, oraliqni bajaradi. Ustoz **Natijalar** sahifasida baholaydi.

Har bir rol uchun alohida brauzer oynasi (yoki inkognito) ishlating: bitta brauzerda bir vaqtda faqat bitta foydalanuvchi kirgan bo'ladi.

## Savollarni Excel dan yuklash

Namuna fayl: `data/savollar_namuna.xlsx`. Birinchi qator sarlavha, ma'lumot ikkinchi qatordan boshlanadi.

| Ustun                    | Mazmuni                                                |
| ------------------------ | ------------------------------------------------------ |
| `matn_uz`              | Savol matni (majburiy)                                 |
| `matn_ru`, `matn_en` | Tarjimalar (ixtiyoriy)                                 |
| `mavzu`                | Mavzu (oraliq yaratganda mavzu bo'yicha tanlash uchun) |
| `qiyinlik`             | `oson`, `o'rta` yoki `qiyin`                     |
| `faol`                 | `ha` yoki `yo'q`                                   |

Etalon javob yozish shart emas: AI savolni o'zi tahlil qilib baholaydi. Xatoli qatorlar qator raqami bilan ko'rsatiladi, takroriy savollar o'tkazib yuboriladi (mavjud savol faqat yangi guruhga ulanadi). Har yuklash alohida "to'plam" bo'ladi va oraliq yaratganda shu nom bilan tanlanadi.

## Foydali buyruqlar

```powershell
python manage.py check                     # sozlamalarni tekshirish
python manage.py test                      # testlarni ishga tushirish
python manage.py import_questions data\savollar_namuna.xlsx    # terminaldan savol yuklash
python apps\base\alphabet.py --dry-run templates               # yangi alifboga o'tkazishni sinash
```

`alphabet.py` shablonlarda faqat ko'rinadigan matnni yangi alifboga (`o'`→`ö`, `g'`→`ğ`, `sh`→`ş`, `ch`→`ç`) o'tkazadi, Django teglari va HTML kodiga tegmaydi. Ishlatishdan oldin o'zgarishlarni Git'ga saqlab qo'ying.

## Joylashtirish bo'yicha eslatma

Haqiqiy serverga chiqarishdan oldin:

- `DEBUG=False`, `ALLOWED_HOSTS` ni to'ldirish, kuchli `SECRET_KEY`.
- HTTPS va xavfsiz cookie sozlamalari, `python manage.py check --deploy` bilan tekshirish.
- Ish serveri (`gunicorn` yoki shunga o'xshash) va `nginx` orqali xizmat ko'rsatish, statik fayllar uchun `collectstatic`.
- Bazadan muntazam zaxira nusxa olish (`pg_dump`), zaxirani loyiha papkasidan tashqarida saqlash.
- Kirish urinishlarini cheklash (masalan, `django-axes`).
- Yuklama sinovini o'tkazish (reja: 500 ta bir vaqtdagi foydalanuvchi). Hozircha bu o'lchanmagan.

## Ma'lum cheklovlar

- AI tekshiruvi `threading` bilan fon rejimida ishlaydi. Server qayta ishga tushsa, jarayondagi tekshiruv "Tekshirilmoqda" holida qolishi mumkin, ustozda «AI bilan qayta tekshirish» tugmasi bor. Katta yuklama uchun navbat tizimiga (Celery) o'tish kerak.
- Ballni LMS ga uzatish va Excel eksport mavjud emas, natijalar tizimning o'zida ko'riladi.
- Ball savolning tartib raqamiga bog'langan (1-, 2-, 3-savol), savolning qiyinligiga emas.
- Ustozlar uchun urinishni qayta ochish va vaqt qo'shish imkoniyati hali yo'q.
- Ustoz paneli faqat o'zbek tilida, talaba interfeysi uch tilda.
- Avtotestlar hali yozilmagan.
