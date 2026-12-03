# Setup and deployment

Use the existing Django 5.2 app, requirements.txt, PostgreSQL and Gunicorn. See docs/DEPLOYMENT.md for storage, backup, restore, HTTPS and production controls. The repository contains no live merchant credentials.

## Local verification

Use an interpreter with the dependencies in requirements.txt. On this checkout the matching environment is .venv-old. For an independent Windows preview, copy local.sqlite3 to a temporary path, set LOCAL_SQLITE=1 and LOCAL_SQLITE_PATH to that copy, then run the following commands with that interpreter.

```powershell
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py migrate --plan
python manage.py migrate --noinput
python manage.py test tests
python manage.py runserver 127.0.0.1:8000
```

Run tests against a dedicated PostgreSQL database to exercise the row-lock concurrency test. Database migrations are required before serving the new application. Never seed sample doctors in production. Review old demo users and approved profiles before enabling live booking.

## Integration settings

- Use .env.example for database, origin, secret, SMTP, Redis and provider variable names. Set DJANGO_ENV=production, DJANGO_SECRET_KEY, DJANGO_ALLOWED_HOSTS, PUBLIC_ORIGIN and DATABASE_URL or the PG variables through the deployment secret store.
- SSLCommerz uses SSLCOMMERZ_STORE_ID, SSLCOMMERZ_STORE_PASSWORD and SSLCOMMERZ_SANDBOX. Finish merchant sandbox acceptance before changing the sandbox switch. The hosted checkout verifies the provider response, BDT currency, transaction reference, amount and risk status before settlement. Doctor subscription callbacks activate a term. Staff issue advertisement, featured-placement and consultation invoices in admin. Fulfilment of commercial placements is a separate staff action.
- For click-to-chat, configure the support_whatsapp setting in Django administration or an eligible doctor/chamber contact. The user opens a draft and sends it. For automated booking alerts, configure WHATSAPP_API_TOKEN, WHATSAPP_PHONE_NUMBER_ID, WHATSAPP_API_VERSION, WHATSAPP_BOOKING_RECIPIENT, WHATSAPP_BOOKING_TEMPLATE, WHATSAPP_TEMPLATE_LANGUAGE, WHATSAPP_APP_SECRET and WHATSAPP_VERIFY_TOKEN. Set WHATSAPP_RECIPIENT_OPT_IN=1 only after the business recipient has agreed. The approved body template takes clinician, date, time, chamber and short booking reference in that order. Subscribe the provider to message statuses at /notifications/whatsapp/. Delivery status is visible in Django admin.
- Approve plan prices and rights in Billing → Plans. Existing Standard and Pro plans initially permit booking, enhanced details and direct contact. Basic routes patients to platform support. Existing patient memberships continue on the separate patient-plan workflow. To enable clinician replies to published reviews, set doctor_review_responses to 1. Staff must approve each reply. Configure contact_phone and contact_email in Publishing → Settings.

## Client demonstration

1. Open the homepage in a fresh session, switch languages, search for a specialty and compare two published profiles.
2. In a disposable environment, enable booking on a doctor’s active plan, configure an active chamber, consultation type and a future session. Visit the profile without signing in. Choose a date and time and submit the consent form.
3. Save the private status URL. Confirm the request from the doctor's dashboard and refresh the private page. After the completed visit, submit a review, moderate it, and inspect the profile summary.
4. Open a support page, send a test request and locate it in the admin contact queue. Create a scheduled test advertisement with licensed artwork and inspect its daily counters.
5. Configure sandbox billing before demonstrating payment. Verify callbacks and duplicate delivery in staging using test accounts and test amounts.

## Authorized production rollout

Back up the database and media, rehearse a restore, apply migrations on staging and review the acceptance checklist. After deployment approval run the repository build script and the existing Gunicorn start command in Render. Preserve the prior release and backup through the rollback window.

Facility reviews are available through the private feedback page for a completed visit when the selected chamber has a linked facility. Staff approve these separately under Care → Facility reviews. The public facility page shows approved aggregate ratings and comments.

The footer policy pages provide bilingual platform information. To replace a page with client-approved policy content, publish a Pages article using the slug privacy, terms or disclaimer.
