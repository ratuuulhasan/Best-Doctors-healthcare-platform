# Best Doctors client acceptance checklist

Updated 3 December 2026. Existing implementations and new local changes are listed together. A feature awaiting verification is not release-complete.

| Master brief | Current local implementation | Outstanding acceptance work |
|---|---|---|
| 1–3, 30–33 · Audit, compatibility and delivery | Repository inventory, existing migrations and Render settings reviewed. Implementation order in docs/IMPLEMENTATION_PLAN.md. | Rehearse migrations and verify integrations on staging. Client approval before deployment. |
| 4–7, 24–26 · Design, language, navigation and home | Bengali default and switch, discovery hero, public directory links, searchable specialty artwork, contact information, articles and booking instructions. | Complete translation of legacy views, mobile and keyboard walkthrough and screenshot review. |
| 8–9 · Listings and cards | Real location, hospital, specialty, fee, experience, rating and verification queries, ordering and pagination. | Verify date and earliest-slot filters, mobile layout and card permissions. |
| 10 and additional profile brief | Structured clinical and professional entries, active chambers, photo and verification, approved review metrics, guest comparison, related doctors and FAQ. | Validate guest survey, ratings, comparison and moderation through browser. Verify credential provenance with client. |
| 11 · Scheduling | Guest requests, consent, private reference, pending status, configurable slot length, special sessions, closures, cutoff, capacity and cross-chamber conflicts. Existing paid patient route retained. | Test old/new routes concurrently on PostgreSQL. Verify owner rescheduling and calendar states. |
| 12 · WhatsApp | Encoded manual WhatsApp draft and optional server messaging adapters. | Approved templates, verified business identity, opt-in, delivery callbacks and end-to-end delivery. |
| 13–14 · Organizations and support | Four organization categories, hierarchical filter and profile, surgery/emergency/cardiac coordination forms and staff contact queue. | Organization gallery, fees, opening hours, reviews and service-specific organization matching. |
| 15–16 · Commercial | Doctor plans with configurable booking, contact and enhanced profile, settled terms, staff reconciliation, separate patient plans. | Client pricing, billing periods, live provider verification and purpose-specific checkout. |
| 17–18 · Reviews and advertising | Moderated reviews and consultation-linked feedback, time-bounded campaigns with aggregate counts and labels. | Moderation and tracking tests, comments and delivery acceptance. |
| 19–20, 23 · Dashboards and analytics | Staff/owner authorization, booking and payment workflows, profile view counts and date-filtered operations reports. | Complete acquisition, conversion and search reports; validate privacy and dashboard usability. |
| 21–22, 27–29 · Publishing, backend, privacy and QA | Existing content management, sitemap, structured data, private uploads, CSRF and throttling. | Verify full regression suite, external integrations, responsive breakpoints, accessibility and production settings. |

See docs/PROGRESS.md for executed checks. No production clinical content, pricing or verification status may be inferred from the reference images.
