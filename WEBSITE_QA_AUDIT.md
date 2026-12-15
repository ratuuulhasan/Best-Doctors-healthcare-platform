# BEST DOCTORS — Website QA audit

১৬ ডিসেম্বর ২০২৬ · Local development · baseline 1de0d41

## সিদ্ধান্ত

পরীক্ষিত booking, checkout, doctor onboarding, search ও navigation flow-তে নিচের সংশোধনগুলো যাচাই করা হয়েছে। এটি production sign-off নয়। কোনো production deploy, আসল লেনদেন, credential পরিবর্তন বা database migration করা হয়নি।

## পদ্ধতি ও ফল

- Git inventory-তে ১০০টি পূর্ববর্তী HTML template, shared static assets এবং accounts, directory, care, billing, publishing, config, migration ও tests পাওয়া যায়। Django template loader দিয়ে HTML compile এবং config/urls.py ও config/api.py ধরে route inventory পরীক্ষা করা হয়েছে। প্রতিটি ফাইলের প্রতিটি লাইন manual review করা হয়নি।
- শুরুতে directory/views.py, static/conditions.css, templates/directory/finder_header.html ও tests/test_specialists_module4.py-তে স্থানীয় specialty suggestion ও layout-এর কাজ ছিল। এই চারটি ফাইল commit থেকে বাদ। কোনো কাজ মুছে ফেলা হয়নি।
- Baseline ১৩১ tests — ১২৬ pass, ৪ fail, ১ skip। ব্যর্থতার বিষয় Q03, Q04, Q05, Q06। প্রথম সংশোধনের পর ৬৮টির মধ্যে তিনটি ব্যর্থতার একটি ছিল guest login link নিয়ে পরস্পরবিরোধী assertion। সংশোধনের পর targeted ৬৯/৬৯ pass।
- শেষ working tree suite ১৩৪টির মধ্যে ১৩৩ pass, ০ fail, ১ skip। Django check-এ সমস্যা নেই। makemigrations --check --dry-run-এ পরিবর্তন নেই। Project JS-এ node --check pass। প্রথম staged snapshot-এ Q14 ব্যর্থ হয়েছিল। সংশোধনের পর নতুন অস্থায়ী ফোল্ডারে staged source দিয়ে ১৩৫টির মধ্যে ১৩৪ pass, ০ fail, ১ PostgreSQL-only skip।
- Django development settings, in-memory SQLite, test-only fast password hasher ও প্রতি test-এ পরিষ্কার local-memory cache ব্যবহৃত হয়েছে। External payment ও messaging-এর জন্য existing test doubles ব্যবহার করা হয়েছে। PostgreSQL row-lock নির্ভর ParallelBookings বাদ গেছে।
- Chrome headless-এ isolated Django Client-এর rendered HTML বসিয়ে local static assets দিয়ে layout ও interaction পরীক্ষা করা হয়েছে। এটি প্রতিটি route-এ live browser login থেকে checkout পর্যন্ত পূর্ণাঙ্গ E2E নয়।
- প্রথম পর্যায়ে দুই ভাষা মিলিয়ে ১২৮টি rendered state। পরের পর্যায়ে doctor checkout সহ ১৩০ state × ৯ widths = ১,১৭০ layout checks। Widths 320, 375, 390, 414, 768, 1024, 1280, 1440, 1920 CSS px। ১px-এর বেশি document overflow ধরা পড়েনি। ২১০টি আলাদা internal path Django resolver-এ মিলেছে। Query, permission বা সব link-এর destination data এর দ্বারা প্রমাণিত হয় না। Guest /patient-support/ login redirect 302।
- অতিরিক্ত ১৮টি bilingual state-এ dashboard, patient/doctor consultation, home, services ও 400/403/404/500 templates পুনরায় পরীক্ষা। একই নয়টি width-এ overflow বা console error ধরা পড়েনি। Error template rendering এবং actual server failure আলাদা বিষয়।
- Services-এ 390 ও 1440px এ language trigger ও menu দুটিই 110px, বাম প্রান্তের পার্থক্য 0px। Escape, focus ফেরত, FAQ open/close, loading spinner, aria-disabled pointer আচরণ পরীক্ষা হয়েছে। Home quick links দুই ভাষায় এক সারিতে horizontal scroll, search results ও diseases-এ multiple rows। Header logo ও gradient বাদ দিয়ে সমতল background-এ নির্বাচিত text elements-এর computed contrast পরীক্ষা হয়েছে। সব WCAG criterion যাচাই হয়নি।

## কোন পেজগুলো দেখা হয়েছে

- Guest — /, /?q=Headache, /doctors/ ও empty result, /hospitals/, /specialties/ ও detail, /diseases/ ও result, /services/, /plans/, /about/, /blog/, /contact/, doctor profile ও booking, patient/doctor/admin login, patient signup, doctor join, resend ও password reset।
- Patient — dashboard, account, password change, phone verification, notifications/preferences, booking, payment ও consultation।
- Doctor — নতুন অ্যাকাউন্ট, onboarding, personal/professional/address/practice/documents/review, approved dashboard, profile edit, chambers, leave, subscription, checkout, settings, notifications ও consultation।
- Admin — dashboard, operations, doctor registrations/detail, payment lists, appointment list/detail, activity, notifications/templates, reports, hospitals, specialties, create admin ও Django admin index।
- Automated coverage — hospital detail, বাংলা/English matching, filters, booking validation, schedule conflicts, cancellation, refund ও history, chamber collection ও receipt, payment verification/duplicate callbacks, admin permissions ও notices, registration, portrait review, restricted access, subscription, WhatsApp routing ও retry। কোনো live gateway, WhatsApp বা video server-এ এই ফল প্রযোজ্য নয়।

## Issue tracker

১৪টি বিষয়। Critical ০, High ২, Medium ৭, Low ৫। ১৩টির সংশোধন commit-এর অন্তর্ভুক্ত। Q13 শুধু local।

| ID | Severity | পুনরুৎপাদন ও কারণ | সমাধান | যাচাই ও অবস্থা |
|---|---|---|---|---|
| Q01 | Medium | Services-এর Find a Doctor ও online CTA-তে hover করলে .sv i সবুজ রং ধরে রাখত | Button-এর সরাসরি Bootstrap icon currentColor নেয়, decorative icon আলাদা | Chrome default, hover, focus-visible ও active-এ text ও icon সাদা। Fixed |
| Q02 | Medium | Home tag-এ 999px radius, heading ছিল না, result-এও একই strip | 10px কোণ, bilingual heading, homepage scroll ও results-এ disease grid | বাংলা ও ইংরেজি query, selected state, browser ও test। Fixed |
| Q03 | High | Slot নির্বাচন করে account login/register করতে গেলে ফেরার link ও signed selection অসম্পূর্ণ ছিল | শুধুমাত্র chamber/date/time ও signed fee snapshot দিয়ে resume। Guest form বহাল | Login, signup, fee change, unavailable slot ও duplicate booking tests। Fixed |
| Q04 | Medium | Admin mapping বদলানোর পরও পুরোনো alias অতিরিক্ত specialty ফেরাত | একক mapped term ও home tag-এ configured mapping অগ্রাধিকার। নতুন medical mapping যোগ হয়নি | Bilingual directory mapping test। Fixed |
| Q05 | Low | Configured Blog link doctor registration exclusion-এ পড়েছিল | Header-এ জায়গা না নিলে footer-এ configured link | দুই ভাষার navigation test। Fixed |
| Q06 | Low | পুরোনো test অনুমোদিত Pro-কে home থেকে বাদ দিতে বলত, অন্য test guest form-এ optional login নিষিদ্ধ করত | বর্তমান অনুমোদিত Pro priority ও সরাসরি guest review দুটোই assert করা হয়েছে | Pending doctor exclusion ও guest payment test-ও pass। Fixed test expectations |
| Q07 | Medium | কিছু secondary text, aqua ও teal badge হালকা background-এ কম contrast | Shared ink ও teal এবং নির্দিষ্ট badge foreground গাঢ় করা হয়েছে | নির্বাচিত solid background পুনঃপরীক্ষা। Fixed in sampled states |
| Q08 | Medium | Mobile menu Escape দিয়ে বন্ধ হতো না | Nested dropdown আগে বন্ধ, তারপর menu ও trigger focus। বাইরে click করলে বন্ধ | Chrome keyboard check। Fixed |
| Q09 | Low | Browser /favicon.ico চাইলে 404 | বিদ্যমান SVG-তে redirect | Restart-এর পর HTTP 200 ও clean browser rerun। Fixed |
| Q10 | High | Consultation view ও dashboard-এর online eligibility এক ছিল না | একই can_join_online gate, inactive link suppression ও private no-store response | In-clinic, unpaid, settled, inactive ও unrelated role checks, chat POST। Fixed |
| Q11 | Medium | Chat input-এ শুধু placeholder, unavailable meeting এবং access wording অস্পষ্ট | Accessible name, responsive input, text fallback ও bilingual channel labels | Rendered session ও chat regression। Fixed |
| Q12 | Low | English নির্বাচনেও error pages বাংলায় ছিল | Shared bilingual template, 500-তে DB ছাড়াই language cookie | চারটি template, zero-query 500 test। Fixed |
| Q13 | Low | Directory search-এ অব্যবহৃত tag গণনায় সব public doctor পড়া হতো এবং detail-এ আলাদা relation fetch হতো | অব্যবহৃত scan বাদ, specialty ও hospital select_related | Working tree suite pass। একই ফাইলে পূর্ববর্তী কাজ থাকায় automatic review আংশিক staging প্রত্যাখ্যান করেছে। Local only, push বাকি |
| Q14 | Medium | SQLite-এ Basic subscription তৈরি করেই active() চালালে একবার false এসেছে। SQL clock ও Python-এর মাঝে ৪০১ µs ব্যবধান মাপা হয়েছে, যা সম্ভাব্য কারণ | SQLite-এ SQL compilation-এর সময় microsecond-সহ সময় নেওয়া হয়। PostgreSQL-এ Now অপরিবর্তিত | Start inclusive, expiry exclusive-এর regression test। Fixed |

## পরিবর্তিত ফাইল

- Backend — billing/models.py, care/booking.py, care/views.py, config/dashboard.py, config/urls.py, directory/conditions.py, directory/homepage.py, publishing/context.py, publishing/templatetags/appointment_copy.py। Local only directory/views.py।
- UI — static/controls.css, static/home.css, static/services.css, static/site.css, static/site.js, templates/error_base.html, templates/400.html, templates/403.html, templates/404.html, templates/500.html, templates/care/book.html, templates/care/session.html, templates/dashboard.html, templates/directory/hero_tags.html, templates/directory/home.html, templates/directory/home_landing.html।
- Tests — tests/test_doctor_workspace.py, tests/test_home_search.py, tests/test_platform.py।
- Local evidence — screenshots/services-before.png ও screenshots/services-after.png। এগুলো Git-এ অন্তর্ভুক্ত নয়। Hover-এ আগে icon #0a7d6c এবং background #075e51 ছিল। পরে icon ও text #ffffff, background #075e51।

Chrome-এ favicon.ico প্রথমবার 404 ছিল। Server restart-এর পর redirect অনুসরণ করে HTTP 200 পাওয়া যায়।

## বাকি যাচাই

- PostgreSQL-এ আলাদা disposable database দিয়ে parallel booking test চালানো প্রয়োজন। Production database ব্যবহার করা হয়নি।
- Live WooCommerce, বাস্তব OTP/email, WhatsApp delivery, audio/video এবং external provider outage পরীক্ষা হয়নি। আলাদা staging credentials ও অনুমোদিত sandbox প্রয়োজন।
- Middleware, permission checks, payment status gating, upload review, CSRF logout ও private history-এর test coverage দেখা হয়েছে। Full security assessment, infrastructure configuration, dependency vulnerability review ও production load test হয়নি।
- প্রতিটি dynamic record, প্রতিটি admin edit/delete action, সব translation string, visited/pressed/disabled combination, screen reader, native mobile browser, zoom ও reduced motion-এর manual verification বাকি। কোনো নির্দিষ্ট সংখ্যাকে সম্পূর্ণ সাইটের bug count হিসেবে ধরা যাবে না।
