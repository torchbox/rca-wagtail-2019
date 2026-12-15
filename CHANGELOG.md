# Changelog

All notable changes to this project will be documented in this file.

## Unreleased

### Changed

- [R1-416](https://torchbox.atlassian.net/browse/R1-416) Register your interest enquiries are sent to QS's HubSpot API instead of the legacy Enquiry API, with each programme's course name instead of its QS code

### Fixed

- Fix the GitHub Pages docs build, which failed on Django template tags in the back-end testing docs
- [R1-415](https://torchbox.atlassian.net/browse/R1-415) Register your interest enquiries are sent to QS even when a programme's code isn't in the QS course list, and visitors see an error message instead of a server error if QS refuses one

## 2026-12-09

### Security

- [R1-413](https://torchbox.atlassian.net/browse/R1-413) Security update: Wagtail 8.1.1 (GHSA-mmv3-g3fm-h5p5, GHSA-88jr-pf7x-vj57, GHSA-8wrj-7wfc-w73m, GHSA-g96j-c96w-95m3, GHSA-8983-74gw-2w3c, GHSA-c5rv-9mj8-cg2c, GHSA-qwfp-r47x-x94x)
- [R1-391](https://torchbox.atlassian.net/browse/R1-391) The Cloudflare Worker no longer caches private responses
- [R1-403](https://torchbox.atlassian.net/browse/R1-403) Fix four medium Trivy findings in Node dev dependencies

### Fixed

- [R1-391](https://torchbox.atlassian.net/browse/R1-391) Personalisation segments record their enable date again, and segments missing one have been backfilled
- [R1-391](https://torchbox.atlassian.net/browse/R1-391) The session cookie no longer stops the CDN caching public pages and search results
- [R1-403](https://torchbox.atlassian.net/browse/R1-403) The programme finder's filter bar no longer shows through the mobile menu
- [R1-403](https://torchbox.atlassian.net/browse/R1-403) Fix the scroll icon's transition
- [R1-405](https://torchbox.atlassian.net/browse/R1-405) Reduce memory use and database queries on programme pages, search and listing pages
- [AHM-302](https://torchbox.atlassian.net/browse/AHM-302) The scholarships page shows results when only a fee status is selected

### Changed

- [R1-403](https://torchbox.atlassian.net/browse/R1-403) Wagtail 8.1 Quarterly Upgrade
- [R1-403](https://torchbox.atlassian.net/browse/R1-403) Python 3.15 and Node 26
- [R1-403](https://torchbox.atlassian.net/browse/R1-403) wagtail-personalisation now uses the upstream 1.0.0 release instead of the Torchbox fork
- [R1-403](https://torchbox.atlassian.net/browse/R1-403) Move the tooling to uv, ruff, pnpm and Biome, replacing Poetry, black, flake8, isort, npm and ESLint

## 2026-12-03

### Security

- [R1-410](https://torchbox.atlassian.net/browse/R1-410) Security update: Django 5.2.20 (CVE-2026-124827, CVE-2026-132092 and 5 others), oauthlib 4.0.1 (1 CVE) and soupsieve 4.1.3 (3 CVEs)

## 2026-11-24

### Fixed

- [AHM-291](https://torchbox.atlassian.net/browse/AHM-291) Pages that can show a personalised CTA are cached again: the page fetches its CTAs once it has loaded, and page views no longer set a session cookie
- [AHM-291](https://torchbox.atlassian.net/browse/AHM-291) Log ignored Redis errors as one line rather than a traceback

## 2026-11-17

### Security

- [R1-399](https://torchbox.atlassian.net/browse/R1-399) Security update: Django 5.2.19 and social-auth-app-django 7.2, which brings in social-auth-core 6.2.0 (CVE-2026-108147, CVE-2026-111211, CVE-2026-111362, CVE-2026-113593, CVE-2026-113733, CVE-2026-114582, CVE-2026-115910)

## 2026-10-26

### Security

- [R1-394](https://torchbox.atlassian.net/browse/R1-394) Security update: Wagtail 7.4.4, certifi 2026.10.19, Pillow 13.0.0 and Django REST framework 3.18.3 (GHSA-jm43-45cc-q9rr, GHSA-g6cr-c9h3-6j2m, GHSA-3xgh-xc8p-9h54, GHSA-4pg7-87vv-vrh7, GHSA-jrgm-fhgv-hmj9, GHSA-6q48-6c7w-9gw2, CVE-2026-112403, CVE-2026-112397, CVE-2026-112400, CVE-2026-112404, CVE-2026-112895, CVE-2026-112896, CVE-2026-112897, CVE-2026-112395, CVE-2026-112899, CVE-2026-114136, CVE-2026-114137, CVE-2026-114138)

## 2026-10-08

### Fixed

- [AHM-265](https://torchbox.atlassian.net/browse/AHM-265) Fix SSO login HTTP 405: the single sign-on button now POSTs, as social-auth-app-django 6 requires

## 2026-10-07

### Security

- [R1-382](https://torchbox.atlassian.net/browse/R1-382) Django 5.2.18 security update and dependency CVE fixes

## 2026-09-28

### Security

- [R1-367](https://torchbox.atlassian.net/browse/R1-367) Wagtail 7.4.3 security update and dependency CVE fixes

## 2026-07-27

- [R1-344](https://torchbox.atlassian.net/browse/R1-344) Wagtail 7.4 Quarterly Upgrade

## 2026 pre-changelog 26-03-2026

This changelog was started on 26-03-2026. Before that date, changes were not documented here.
