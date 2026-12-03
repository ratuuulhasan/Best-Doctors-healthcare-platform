# Best Doctors client acceptance checklist

Updated 3 December 2026. Existing implementations and new local changes are listed together. A feature awaiting verification is not release-complete.

| Master brief | Current local implementation | Outstanding acceptance work |
|---|---|---|
| 1–3, 30–33 · Audit, compatibility and delivery | Repository inventory, existing migrations and Render settings reviewed. Implementation order in docs/IMPLEMENTATION_PLAN.md. | Rehearse migrations and verify integrations on staging. Client approval before deployment. |
| 4–7, 24–26 · Design, language, navigation and home | Bengali default and switch, discovery hero, public directory links, searchable specialty artwork, contact information, articles and booking instructions. | Desktop and mobile screenshots captured. Complete translation of older account and staff pages and a full keyboard/screen-reader audit. |
| 8–9 · Listings and cards | Real location, hospital, specialty, fee, experience, rating and verification queries, ordering and pagination. | Date and earliest-slot filters use chamber inventory. Added desktop sidebar, mobile filter drawer, active filter chips and clear actions. Production-scale query benchmarks remain open. |
| 10 and additional profile brief | Structured clinical and professional entries, active chambers, photo and verification, approved review metrics, guest comparison, related doctors and FAQ. | Validate guest survey, ratings, comparison and moderation through browser. Verify credential provenance with client. |
| 11 · Scheduling | Guest requests, consent, private reference, pending status, configurable slot length, special sessions, closures, cutoff, capacity and cross-chamber conflicts. Existing paid patient route retained. | PostgreSQL concurrency regression passed. Responsive guest calendar and private status flow checked. A mixed guest/patient concurrency regression passed on PostgreSQL 19. Staging load testing remains. |
| 12 · WhatsApp | Encoded manual WhatsApp draft and optional server messaging adapters. | Template sending and signed delivery callbacks implemented. Awaiting business identity, credentials, recipient consent and an approved template for live acceptance. |
| 13–14 · Organizations and support | Four organization categories, hierarchical filter and profile, surgery/emergency/cardiac coordination forms and staff contact queue. | Admin-managed gallery, service fees, hours and service-specific organizations implemented. Completed visits at affiliated chambers can submit a moderated facility review. Client-verified facility information remains open. |
| 15–16 · Commercial | Doctor plans with configurable booking, contact and enhanced profile, settled terms, staff reconciliation, separate patient plans. | Optional yearly prices, recommended plans, pending invoices for all four purposes and provider validation implemented. Awaiting client pricing, approved provider account and sandbox settlement. Non-subscription placements are fulfilled by staff. |
| 17–18 · Reviews and advertising | Moderated reviews and consultation-linked feedback, time-bounded campaigns with aggregate counts and labels. | Campaign selection, validation and counter tests passed. Optional physician replies require moderation. Verify editorial workflows with client staff. |
| 19–20, 23 · Dashboards and analytics | Staff/owner authorization, booking and payment workflows, profile view counts and date-filtered operations reports. | Date-filtered discovery, confirmation cohort, click, advertisement, feedback and payment summaries, aggregate CSV export and owner activity added. Validate reporting definitions with the client. |
| 21–22, 27–29 · Publishing, backend, privacy and QA | Existing content management, sitemap, structured data, private uploads, CSRF and throttling. | PostgreSQL and SQLite suite results in docs/PROGRESS.md. External credentials, staging integration, production settings and full accessibility review remain open. |

See docs/PROGRESS.md for executed checks. No production clinical content, pricing or verification status may be inferred from the reference images.

### Release status by dependency

| Status | Scope |
|---|---|
| Implemented and tested | Public booking, consent and private references, cross-chamber concurrency, calendar exceptions, search, patient and doctor access, receipt reconciliation, campaign selection and tracking, and owner-scoped billing. |
| Implemented but awaiting credentials | SSLCommerz merchant acceptance and WhatsApp Business template delivery. Provider-signed webhook and transaction-validation logic are covered locally. |
| Requires client approval | Plan prices and rights, verified doctor and facility content, editorial moderation rules, finalized policy text and production release. |
| Not completed | Full Bengali translation of older administrative screens, comprehensive assistive-technology audit, production-scale load testing and staging acceptance with client data. |
