## December client redesign implementation order

Audit the existing Django apps, Render configuration, migration graph and baseline tests first. Preserve patient account workflows alongside the new public request path. Implement Bengali discovery, specialty artwork and profile sections, then doctor-plan entitlements, guest booking and private status. Integrate organization and service discovery, commercial placements and analytics. Validate on an isolated database, record credential dependencies and refresh the client matrix before deployment approval.

# Implementation plan

1. Inventory public pages, distinguish screenshots from observed interactions, and record gaps.
2. Configure Django, PostgreSQL, migrations and private/public storage.
3. Implement authentication, directory, filters, chamber schedules, registration and editorial review.
4. Add owner-scoped dashboards, bookings, moderated reviews, editorial content and contact flows.
5. Implement plan management, API resources, repeatable migration commands and reference fixtures.
6. Exercise permissions, concurrent-slot constraints, Unicode search and public routes. Verify responsive layouts and reconcile WordPress content before deployment.
7. Document local startup, production configuration, external prerequisites and remaining work.

Use the progress report as the handoff between sessions. Credentials, production payment activation and live cutover require operator configuration.


## Patient platform delivery sequence, November 2026

1. Preserve doctor listing plans and implement independent patient plan terms, entitlement checks, payment snapshots, settlement and renewal.
2. Route booking and review creation through shared HTML/API services and enforce calendar, ownership and eligibility invariants.
3. Extend the existing directory with bilingual medical term relationships, chamber contact controls, doctor leave and profile availability.
4. Integrate dashboard actions, reminders, payment audit history and operational reports.
5. Rehearse migrations and tests on independent databases. Validate the release against a backed-up, version-compatible copy of the operator's PostgreSQL 19 cluster before cutover.

## Verified implementation phases

The directory, booking, profiles, support, billing and review workflows have local implementations. The second checkpoint added search and reporting controls, annual pricing, moderated doctor responses, support-facility mapping, mobile filters and batched schedule lookups. Use CLIENT_REQUIREMENTS_CHECKLIST.md as the release matrix. Live integration acceptance, client data review, legacy-screen translation, production-scale performance checks and staging deployment verification remain.
