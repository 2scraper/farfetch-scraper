# Farfetch Scraper — Product Listings, Prices and Sizes in Python

[![release](https://img.shields.io/github/v/release/2scraper/farfetch-scraper?style=flat-square)](https://github.com/2scraper/farfetch-scraper/releases)
[![tests](https://github.com/2scraper/farfetch-scraper/actions/workflows/tests.yml/badge.svg)](https://github.com/2scraper/farfetch-scraper/actions/workflows/tests.yml)
[![canary](https://github.com/2scraper/farfetch-scraper/actions/workflows/canary.yml/badge.svg)](https://github.com/2scraper/farfetch-scraper/actions/workflows/canary.yml)
[![Python](https://img.shields.io/badge/python-3.9%2B-blue?style=flat-square)](https://python.org)
[![licence](https://img.shields.io/badge/licence-MIT-green?style=flat-square)](LICENSE)
[![engines](https://img.shields.io/badge/engines-Playwright%20%C2%B7%20Selenium%20%C2%B7%20Puppeteer-orange?style=flat-square)](#engines)
[![runs without an account](https://img.shields.io/badge/runs%20without-an%20account-brightgreen?style=flat-square)](#do-you-need-a-paid-service-for-this)

**Farfetch scraper** — an open-source (MIT) Python tool that reads farfetch.com category, hub, search and brand listing pages and writes products — brand, price, original price, discount and stock — to JSON or CSV, with one row per size in `--mode detail`. On 2026-09-07 an ordinary local Chromium on a clean residential IP cleared Akamai Bot Manager and returned all 96 products of a category page with no key and no proxy; a datacentre address gets Akamai's `Access Denied` (re-checked 2026-12-11), and so did the residential proxy the weekly canary uses (2026-12-07). See [Requirements and access](#requirements-and-access). Use it for price and discount monitoring, or compare two runs with the included diff tool to see what changed or disappeared.

A working scraper for **farfetch.com** listing pages — category, hub, search and
brand. Not a client for a hosted API: the code in this repo opens the site,
handles the page itself, and writes JSON and CSV. Run it on your own machine, on
your own IP, and read every line of what it does.

**Clone and run.** No account, no API key, no signup. On 2026-09-07 a browser
it launches itself cleared Farfetch's bot management on a clean residential
IP, and a filtered category page yielded 96 products; no access path has been
verified working since 2026-10-15 — see
[Requirements and access](#requirements-and-access). Optional 2Captcha integrations
(solving, managed browser, proxies, fingerprints — all paid, each billed
separately) are there for when you outgrow that; see
[do you need a paid service for this](#do-you-need-a-paid-service-for-this).

## Requirements and access

| | |
|---|---|
| Runtime | Python 3.9+; Playwright is the primary engine, Selenium or pyppeteer as alternatives, one engine per virtualenv (see [Engines](#engines)) |
| Coverage | farfetch.com category, hub, search and brand listing pages: brand, price, original price, discount and stock per product; one row per size with `--mode detail` (Playwright only). A bare hub URL returns zero products — use a filtered category URL |
| Required for the documented scenario | **An address Akamai serves, and a real browser.** No 2Captcha key. A clean residential connection with a local Chromium was served on 2026-09-07. Datacentre addresses are refused (HTTP 403, re-checked 2026-12-11). No access path has been verified working since 2026-10-15 |
| Optional: residential proxies | Not verified sufficient: the 2Captcha residential exit used by the canary, with headless Chromium on a GitHub runner, got the same 403 on 2026-11-05 and 2026-12-07. Other exit countries were not tested |
| Optional: 2Captcha Scraping Browser API | Supported via `--cdp-endpoint`, **not verified** against farfetch.com |
| Optional: captcha solving, fingerprint | The refusal carries no challenge, so captcha solving does not get past it; fingerprints were not tested against it |
| Measured | Served: 2026-09-07 (v0.2.0). Refusals: 2026-11-05, 2026-12-07 (canary at `2f43d63`), 2026-12-11 (`2f43d63`). See [Verification](#verification) |

## Quick start

```bash
git clone https://github.com/2scraper/farfetch-scraper && cd farfetch-scraper
pip install -r requirements.txt
pip install -r requirements-playwright.txt && playwright install chromium

python3 smoke_test.py          # offline checks, ~1s, no network, no key

python3 playwright_scraper.py \
  --url "https://www.farfetch.com/shopping/kids/girls-clothing-4/items.aspx" \
  --pages 1 --format both --out girls_clothing
```

Or install it as a command, or pull the image:

```bash
pip install '.[playwright]' && playwright install chromium
farfetch-scraper --url "$URL" --pages 1        # same tool, on your PATH

docker run --rm -v "$PWD/out:/out" ghcr.io/2scraper/farfetch-scraper \
  --url "$URL" --pages 1 --out /out/girls_clothing
```

Install exactly **one** engine extra (`playwright`, `selenium` or
`puppeteer`): the three pin mutually unsatisfiable versions of `pyee` and
`urllib3`, so pip resolves a conflict by quietly downgrading one of them. The
commands for the engines you did not install say so and name the extra, rather
than failing with an import traceback.

Output shape: [`sample_output.json`](sample_output.json) /
[`sample_output.csv`](sample_output.csv) — three rows cut from a real run, so you
can see the exact fields before installing anything.

If a run returns 0 products, the usual cause is a hub URL rather than a filtered
category URL — see [Troubleshooting](TROUBLESHOOTING.md).

---

## Contents

- [Requirements and access](#requirements-and-access) · [Quick start](#quick-start)
- [What people use it for](#what-people-use-it-for)
- [Do you need a paid service for this](#do-you-need-a-paid-service-for-this)
- [Engines](#engines)
- [Configuration](#configuration)
- [Flags](#flags) · [Exit codes](#exit-codes) · [Concurrency](#concurrency) · [Run metadata](#run-metadata)
- [Product detail mode](#product-detail-mode) · [Resuming a run](#resuming-a-run-that-stopped-early)
- [Output](#output)
- [Diffing two runs](#diffing-two-runs) · [Verification](#verification)
- [Using 2Captcha](#using-2captcha)
- [How the parser works](#how-the-parser-works)
- [Site-specific behaviour](#site-specific-behaviour)
- [Contributing](CONTRIBUTING.md) · [Troubleshooting](TROUBLESHOOTING.md) · [Changelog](CHANGELOG.md) · [Legal](#legal)

---

## What people use it for

- **Price and discount monitoring** — `price`, `original_price` and
  `discount_pct` per SKU. Re-run on a schedule and diff on `sku` — see
  [`diff_runs.py`](#diffing-two-runs).
- **Assortment tracking** for a brand or category — what is listed, and what
  disappeared since the last run, via the same diff.
- **Availability** — `in_stock` per product.
- **Resale premium checks** — Farfetch retail price against a marketplace price
  for the same item.
- **Currency and market comparison** — the same category priced from a different
  country, by changing the exit IP rather than the URL. A fresh, cookie-less
  visit is geo-redirected on exit IP; verify the market in the output rather
  than assuming it — see [Geo-redirect](#site-specific-behaviour).

Listing-level by default. `--mode detail` opens each product page as well and
emits **one row per size** — see [Product detail mode](#product-detail-mode).

---

## Do you need a paid service for this?

Straight answer, because it decides whether you should keep reading:

**For one category page, once — not necessarily.** On 2026-09-07 an ordinary
local Chromium on a clean residential IP cleared Akamai Bot Manager silently
and returned all 96 products, with no key and no proxy. That was measured, not
assumed — but it has not been re-measured since, and no path has been verified
working since 2026-10-15.

**That answer depends on where the request comes from.** For the listing
route (a filtered category page), the measurements so far:

| Run from | Result on a filtered category page | Measured |
|---|---|---|
| A clean residential connection, local Chromium, no key, no proxy | 96 products | by 2026-09-07 (v0.2.0; a German connection, so EUR prices) |
| A datacentre address (cloud server, CI runner), no proxy | Akamai `Access Denied`, HTTP 403, ~335 bytes, exit 3 | 2026-11-05 (a Hetzner server; also the weekly canary's free job on a GitHub runner) |
| A GitHub runner, headless Chromium, behind a US residential proxy | the same `Access Denied`, exit 3 | 2026-11-05 (one run of the canary's proxy job) |
| A GitHub runner, headless Chromium, behind the canary's 2Captcha residential proxy | `Access Denied`, HTTP 403, 335 bytes, exit 3 | 2026-12-07 (weekly canary, `2f43d63`) |
| A datacentre address (Hetzner), Playwright, no proxy, no `.env` | `Access Denied`, HTTP 403, 335 bytes, exit 3, nothing written | 2026-12-11 (`2f43d63`) |
| The 2Captcha Scraping Browser API | not measured | — |

The refusal carries no challenge, so captcha solving cannot get past it; only
a different exit (or a different client on it) can. So a clean residential
connection was enough on its own when measured, a server address is not, and
putting one residential proxy in front of a headless runner was not enough
either on 2026-11-05 or 2026-12-07.

**The canary badge** at the top runs every Monday at 06:17 UTC and on manual
dispatch, as two jobs. The free job runs from a GitHub runner with no proxy;
there the refusal above is expected and reported as a notice, not a failure.
The production-like job goes through the residential proxy in the
`FARFETCH_PROXY` repository secret and fails on anything short of real
products: a block, an empty page, a dead proxy, or a missing secret. It is
never skipped green, so a red badge means that job did not get the data, and
the run's annotation says which of those it was.

**At volume, or from a specific country, or when a challenge does appear — yes,
and the honest list is short.** What a paid service actually buys:

| You need | Why your own setup runs out | What covers it |
|---|---|---|
| Many requests per hour | Behavioural scoring degrades as one address repeats. Your own IP is the one you cannot rotate. | [Proxies](#3-proxies) — not verified here: the residential exit tested was refused (2026-12-07) |
| A specific country's prices | A fresh visit is geo-redirected on exit IP, and your address gives you exactly one market. | [Proxies](#3-proxies) or the [Scraping Browser API](#2-scraping-browser-api) `country-` segment — neither verified against farfetch.com |
| A challenge that does not clear | A real browser usually clears it; when it does not, something has to answer. | [Captcha solving](#1-captcha-solving), or the browser solving it in-session |
| No browser infrastructure to run | Managing Chromium, versions and concurrency is its own job. | [Scraping Browser API](#2-scraping-browser-api) |
| Consistent device identity | A default automation fingerprint is uniform and therefore distinctive. | [Fingerprints](#4-fingerprints) |

All four are 2Captcha products and all four are paid, each billed separately;
one API key covers them. Nothing in this repo requires any of them, and every
integration is a flag you can leave unset.

### Compared with a managed scraping API

Different tools, and the honest trade is not "open source is better":

| | This repo | A hosted scraping API |
|---|---|---|
| Cost to start | Nothing | A subscription, typically per-record or per-month |
| Runs offline / on your own machine | Yes | No |
| You can read and change the extraction | Yes — one parser file, ~500 lines | No |
| Someone else fixes it when the site changes | No, you or a PR | Yes, that is what you pay for |
| Concurrency and IP pool | Yours to build | Included |
| Vendor lock-in | None, MIT | The output schema is theirs |

If your team does not want to own a scraper, buy one. If you want to know exactly
what is being requested and how the data is derived, this is that.

---
---

## Engines

Same parsing core, same output schema, same exit codes. The CLI is shared but
**not identical** — see the table below the engine list.

Pick by how you want to reach a browser.

| Script | Engine | Own browser | Remote browser over CDP |
|---|---|---|---|
| `playwright_scraper.py` | Playwright | ✅ recommended | ✅ |
| `puppeteer_scraper.py` | pyppeteer | ✅ | ✅ |
| `selenium_scraper.py` | Selenium | ✅ | ❌ see below |
| `scraper_api_client.py` | HTTP API, no local browser | — | ✅ via `--cdp-url` |

**Eighteen flags are shared by all three.** These are not:

| Flag | Where | Why |
|---|---|---|
| `--concurrency` | Playwright only | The sync API ties a browser to its creating thread, so the worker model is not portable as it stands |
| `--mode detail`, `--max-products` | Playwright only | The detail crawl was written for the primary engine and not yet ported |
| `--resume` | Playwright only | Same — the checkpoint itself is engine-agnostic, only the wiring is missing |
| `--dump-html`, `--fingerprint`, `--fp-tags`, `--fp-country` | Playwright only | Not yet ported |
| `--proxy-file`, `--proxy-rotate`, `--proxy-shuffle`, `--proxy-block-retries` | Playwright only | The pool and rotation live in the Playwright loop; the others take a single `--proxy` |
| `--chromedriver`, `--chrome-binary`, `--disable-build-check`, `--driver-timeout` | Selenium only | It launches a separate chromedriver process; the other two do not |

The list is asserted in the offline suite **in both directions**: a new
unshared flag fails the build, and so does closing a difference this table
documents. A table nobody executes is how a README comes to describe
something that stopped being true.

**Selenium cannot use an authenticated remote CDP endpoint.** Playwright's
`connect_over_cdp` and Puppeteer's `browserWSEndpoint` take a full
`ws://user:pass@host:port` and authenticate on the WebSocket upgrade.
chromedriver's `debuggerAddress` takes a bare `host:port` and has nowhere to put
a password — it is not a generic "connect to CDP" option. Use Playwright or
pyppeteer for a remote endpoint; Selenium is fine against a browser it launches
itself, or a local `--remote-debugging-port`.

**Farfetch listing pages need a rendered browser.** The product data is in
JSON-LD the page builds client-side, and the product tiles render client-side
too. A plain HTTP fetch of the HTML — no browser — is not enough on this site,
whichever client performs it. Use a browser engine, or the Scraper API client
with `--cdp-url` pointed at a browser.

```bash
# your own browser
python3 playwright_scraper.py --url "$URL" --pages 1 --out girls

# a remote browser over CDP
python3 playwright_scraper.py --url "$URL" --pages 1 --out girls \
  --cdp-endpoint "ws://USER:PASS@HOST:9222"
```

`pip install .[playwright]` (or `.[puppeteer]` / `.[selenium]`) is equivalent to
`pip install -r requirements.txt -r requirements-<engine>.txt`, if you'd rather
install this as a package than clone-and-run. A `Dockerfile` builds the
Playwright engine with Chromium already installed, for a container-based
schedule or CI job:

```bash
docker build -t farfetch-scraper .
docker run --rm -v "$PWD/out:/out" farfetch-scraper \
  --url "$URL" --pages 1 --out /out/girls_clothing
```

---

## Configuration

Credentials go in a `.env` file next to the scripts, not on the command line:

```bash
cp .env.example .env
$EDITOR .env
python3 env_config.py     # reports what got picked up, without printing secrets
```

| Variable | Backs | Needed for |
|---|---|---|
| `TWOCAPTCHA_KEY` | `--twocaptcha-key`, `--key` | Solving, fingerprints, `scraper_api_client.py` |
| `FARFETCH_CDP_ENDPOINT` | `--cdp-endpoint`, `--cdp-url` | Reaching a remote browser |
| `FARFETCH_PROXY` | `--proxy` | A proxy for a locally launched browser |
| `FARFETCH_URL` | `--url` | Convenience only |

Precedence, highest first: **explicit flag → exported environment variable →
`.env` → default.** An already-exported variable is never clobbered by the file,
so a CI secret keeps working.

`.env` is in `.gitignore`. There is no new dependency for this —
`env_config.py` parses the file itself, and defers to `python-dotenv` only if you
already have it.

**Prefer this over `--twocaptcha-key` on the command line.** A secret in `argv`
is readable by anything on the machine that can run `ps`, and it lands in your
shell history.

---

## Flags

The three browser engines share these:

| Flag | Default | Description |
|---|---|---|
| `--url` | *(required)* | Listing URL |
| `--pages` | `1` | Listing pages to paginate through |
| `--category` | derived from the URL | Free-text label written into every row |
| `--format` | `both` | `json`, `csv`, `both` |
| `--out` | `farfetch_products` | Output prefix, also used for debug dumps |
| `--delay` | `2.0` | Seconds between pages |
| `--cdp-endpoint` | – | Attach to a running browser instead of launching one |
| `--proxy` | – | Proxy for a self-launched browser; ignored with `--cdp-endpoint`. Pre-checked before the browser starts ([traffic savers](#traffic-savers-pre-check-and-media-blocking)) |
| `--load-media` | off | Load images, video and web fonts behind `--proxy` too (by default they are blocked there) |
| `--proxy-budget-mb` | 10 | Stop once this many MB have gone through `--proxy` / `--proxy-file`; `0` = unlimited (see [Traffic budget](#traffic-budget)) |
| `--retries` | `3` | Attempts per page load, pause doubling each time |
| `--concurrency` | `1` | Playwright only — fetch pages through N parallel workers ([details](#concurrency)) |
| `--twocaptcha-key` | – | 2Captcha API key (or set `TWOCAPTCHA_KEY`) |
| `--captcha-api` | `v2` | `v2` (current JSON API) or `v1` (legacy `in.php`) |
| `--min-score` | `0.7` | reCAPTCHA v3 score to request — `0.3`, `0.7` or `0.9` only |
| `--allow-empty` | off | Write output even when 0 products were found |
| `--mode listing\|detail` | `listing` | `detail` opens each product page and emits one row per **size** |
| `--max-products N` | 0 (no limit) | In `--mode detail`, stop after N product pages |
| `--resume` | off | Continue a run that stopped early, from the checkpoint every multi-page run writes |
| `--webhook URL` | — | POST the run summary when the run finishes, including when it fails |
| `--dump-html` | – | Save the exact HTML the parser was given, on success too |
| `--headless` / `--headful` | headless | Local browser only |

Playwright also takes `--fingerprint`, `--fp-tags`, `--fp-country`
([fingerprints](#4-fingerprints)) and the proxy-pool flags `--proxy-file`,
`--proxy-rotate`, `--proxy-shuffle`, `--proxy-block-retries`
([proxies](#3-proxies)). Selenium also takes `--chrome-binary`,
`--chromedriver`, `--disable-build-check` and `--driver-timeout` — see
[Troubleshooting](TROUBLESHOOTING.md) if a local Selenium run will not start.

`scraper_api_client.py` takes `--url`, `--key`, `--cdp-url`, `--wait-text`,
`--timeout`, `--retries`, `--dump-html`, `--out`, `--format`.

### Exit codes

A contract, not decoration — the harness and any pipeline can branch on these.

| Code | Meaning |
|---|---|
| `0` | Products written |
| `1` | Unhandled error |
| `2` | Bad usage |
| `3` | **Blocked before parsing** — a challenge page, or an outright refusal |
| `4` | Fetched the page fine, parsed **0 products**, and the page links to no products either |
| `5` | **No content obtained** — navigation timeout, dead proxy, a browser that closed mid-run (`stop_reason: browser_closed`), a proxy gateway that refused the pre-check with 407/402 (`stop_reason: proxy_auth_failed`), 4xx/5xx, a failed `--cdp-endpoint` connect, a Scraper API error, or a page that links to products and parsed to none (`stop_reason: parse_drift` — a parser problem, not a network one), or the proxy budget ran out before any product was read (`stop_reason: proxy_budget_exceeded`) |
| `6` | **Partial run** — products written, but the page loop stopped early (including at `--proxy-budget-mb`: `stop_reason: proxy_budget_exceeded`) |
| `124` | Selenium only: chromedriver could not be **started** within the watchdog |

**Exit 4 means the page loaded.** This is the one code that says something
about the catalogue, and it only fires when the run really got the page,
really parsed it, and it really held nothing. A run that was refused exits 3;
a run that never obtained the page exits 5. Those three used to be one value,
so a dead proxy and an empty category were indistinguishable to an automated
caller — which wants three different responses:

| Code | What to do about it |
|---|---|
| `3` | Change exit address. Retrying the same one only confirms the block. |
| `4` | Accept the answer, or check the URL — a bare hub URL legitimately returns 0. |
| `5` | Check your own side first: the proxy, the network, the endpoint. Retry is usually reasonable. |

Exit 3 covers both shapes a block takes, and the log says which. A **challenge**
page ships a widget and may be solvable; a **refusal** (Akamai's 318-byte
`Access Denied`, which is what farfetch.com returns to a datacentre address)
has nothing to solve, so only a different exit changes it.

**Exit 4 writes nothing.** A run that finds nothing leaves the previous output
file intact rather than replacing it with `[]`, because a consumer cannot tell an
empty category from a failed run. Pass `--allow-empty` when empty is the expected
answer; it writes the file and still exits 4. Exits 3 and 5 write nothing
either, and for the same reason.

**Exit 6 writes what it got.** A timeout or a challenge on page 3 of 10 still
saves the first two pages — discarding good data would be worse — but the result
is not a complete view of the category, and a consumer that cannot tell the
difference will read the pages that were never fetched as products that
disappeared from the catalogue. That is what the [run metadata
sidecar](#run-metadata) is for. The site's own pagination simply running out is
**not** a partial run: there was nothing more to fetch, so that still exits 0.

### Concurrency

`--concurrency N` (Playwright only) fetches pages through N parallel workers.
It defaults to **1**, so the default run is exactly the sequential one.

```bash
python3 playwright_scraper.py --url "$URL" --pages 20 \
  --concurrency 4 --proxy-file exits.txt
```

Measured on a live 4-page run: **57s at `--concurrency 3` against 98s
sequential**, with byte-identical output — same 333 products, in the same
order, with no field differing.

Three things worth knowing before raising it:

**Each worker owns a browser and one exit for its lifetime.** Not one browser
shared between workers: with Playwright's sync API a browser belongs to the
thread that created it. And not an exit that changes per page either — the
invariant from [proxies](#3-proxies) is that a *session* must not change
address mid-flight, and a worker is one session. Workers start on different
exits from the pool and can walk the rest of it if one gets blocked.

**`--concurrency 4` without `--proxy-file` sends four times the traffic from
one address**, which is a faster way to get that address scored than to gather
data. The run warns and continues rather than refusing, because it is
occasionally what you want on a small job.

**Page 1 is always fetched on its own**, because its content is what decides
whether pages 2..N can be addressed independently at all — see
[Pagination](#site-specific-behaviour). A listing paginated with a cursor or
token falls back to one page at a time and says so.

Ignored with `--cdp-endpoint`: the Scraping Browser API allows one live
connection per profile, so several workers would collide on it
(`profile_locked`). Use several `pid`s, one run each.

### Run metadata

Every run that writes output also writes `<out>.meta.json` beside it:

```json
{
  "source": "farfetch.com",
  "status": "partial",
  "stop_reason": "page_load_timeout",
  "pages_requested": 10,
  "pages_completed": 2,
  "pages_failed": [3],
  "products": 192,
  "start_url": "https://www.farfetch.com/shopping/kids/girls-clothing-4/items.aspx",
  "final_url": "https://www.farfetch.com/de/shopping/kids/girls-clothing-4/items.aspx?page=2",
  "run_id": "3e4df617423b",
  "started_at": "2026-09-07T12:45:27.700000+00:00",
  "finished_at": "2026-09-07T12:45:31.199634+00:00",
  "duration_s": 3.5,
  "quality": {
    "rows": 192,
    "priced": 0.995,
    "with_currency": 1.0,
    "with_title": 1.0,
    "with_brand": 1.0,
    "with_image": 0.99,
    "with_sku": 1.0,
    "discounted": 0.43,
    "dom_confirmed_price": 0.87
  }
}
```

`quality` is coverage of the columns that are allowed to be null, as
fractions. A run can return the right NUMBER of rows with a column silently
empty — "96 products" says nothing about whether their prices rendered — so
the shares are recorded rather than left for each consumer to recompute.
`dom_confirmed_price` is the one that is provenance rather than coverage: how
much of the price data was confirmed against a rendered tile instead of taken
from JSON-LD alone. A drop there is how a snapshot taken too early announces
itself.

`run_id` is one id per run, logged on the first line and written here, so a
log line and an artefact can be tied together — "the run that failed" stops
being identifying once a scraper is on a schedule.

### Product detail mode

`--mode detail` fetches the listing as usual, then opens each product page and
emits **one row per size**:

```bash
python3 playwright_scraper.py --url "$URL" --pages 1 --mode detail --out sizes
```

```
sku          size       price  was   stock  color  composition
36899289-19  4 Jahre    60.00  —     true   Weiß   Bio-Baumwolle 100%
36899289-21  6 Jahre    60.00  —     true   Weiß   Bio-Baumwolle 100%
33056780-19  4 Jahre    33.00  65.00 true   Blau   Baumwolle 100%
```

The key is the **variant** sku (`36899289-19`); `product_id` (`36899289`)
groups a product's sizes. It is a different row shape from listing mode, so
the run's `mode` is recorded in the sidecar and `diff_runs.py` refuses to
compare the two — `--force` does not apply to that one, because every line of
such a diff would be an artefact of the comparison.

It costs **one request per product**, so a page of ~18 products is ~18 extra
fetches. `--max-products N` caps that, and a capped run is reported as
`partial` with `stop_reason: max_products_reached` rather than as a complete
view of the catalogue.

What a detail page gives that a listing page does not: per-size availability,
the material composition, the colour, the full image set, and — the one that
matters most for price monitoring — an **honest discount**. A listing
publishes one price, and on a discounted item it is the middle of the chain,
which is why listing mode reconciles it against the rendered tile. A detail
page publishes the whole chain as structured data, so `price` and
`original_price` are facts there and `price_source` says `jsonld-variant`.

What it does **not** give, measured across seven captured product pages rather
than assumed: no ratings (`aggregateRating` appears nowhere), no merchant or
boutique, and no shipping details. Those are not columns, because a column
that is null on every row of every run is worse than a missing one.

**Across markets, join on `sku`.** The same four products were captured on a
DE and a US exit. The variant sku is byte-identical on both (`36899289-19`);
everything readable is not — `4 Jahre` becomes `4 yrs`, `3-6 M.` becomes
`3-6 mth`, `Bio-Baumwolle 100%` becomes `Organic Cotton 100%`, and the colour
`Nude` becomes `Neutrals`, which is a different taxonomy value rather than a
translation. A bare numeric size scale (`5`, `10`, `12`) is identical, having
nothing to translate.

Prices are **set per market, not converted**: the same t-shirt is 60 EUR and
90 USD, and one dress is 1020 EUR against 598 USD. Read a cross-market
difference as pricing, not as arbitrage.

**`in_stock` has never been observed False.** 100 variants, 19 products, two
markets, including an entire sale section — every one in stock. The size
picker was also opened in a live browser on one product and showed exactly the
sizes the structured data carried. Either everything was genuinely in stock,
or `hasVariant` lists only available sizes and omits sold-out ones; that is
unresolved, so treat a `false` with more suspicion than a `true`.

### Resuming a run that stopped early

Every multi-page run writes `<out>.progress.json` after each page, and a run
that completes deletes it. `--resume` continues from it:

```bash
python3 playwright_scraper.py --url "$URL" --pages 20      # dies on page 17
python3 playwright_scraper.py --url "$URL" --pages 20 --resume
```

It is not behind a flag on the first run on purpose: nobody passes
`--checkpoint` on the run that is about to be killed, and by the time they
want it the pages are gone.

Two things it will not do. It refuses a checkpoint written for a **different**
URL, page count or category, naming the difference — resuming the wrong one
would merge two categories into one file, which looks like a successful scrape
of something that was never scraped. And it only skips pages when the
listing's pagination is **addressable** (`?page=N`): where the site chains
next-links, page 17 cannot be reached without fetching 16, so it says so and
re-fetches. Changing `--retries`, `--proxy` or `--concurrency` between the two
runs is fine — none of them changes what a page contains.

### Telling something else the run finished

`--webhook URL` POSTs the block above, plus `exit_code`, when the run ends.

It fires on **failure too**, which is the main use: a run that gathers nothing
deliberately writes no sidecar, so anything keyed on the sidecar is silent for
exactly the runs worth an alert. It never fails the run — an unreachable
endpoint is a warning and the exit code is untouched — and the URL is never
logged, because most webhook URLs carry their token in the path. Prefer
`FARFETCH_WEBHOOK` in `.env` over the flag: argv is readable by anything that
can run `ps`.

`status` is the field to branch on: `complete` (everything requested was
fetched, or the site's pagination ran out), `partial` (stopped early), `failed`
(nothing gathered). It describes the **run**, not the products, which is why it
is a sidecar rather than sixteen more identical columns on every row.

`pages_failed` names the pages that produced nothing, by number.
`pages_completed` alone was a sufficient description only while pages were
fetched strictly in order, where "3 of 10" could only mean 1-2-3 — a count
stops describing anything once a page can fail while later ones succeed.

A failed run writes **no** sidecar, deliberately: `save` leaves the previous
run's good output in place, and a `"status": "failed"` file sitting next to
perfectly good data would contradict it.

`diff_runs.py` reads it and refuses an assortment comparison unless both runs
are `complete` — see [Diffing two runs](#diffing-two-runs).

---

## Output

```json
{
  "source": "farfetch.com",
  "scraped_at": "2026-08-26T22:40:31.652535+00:00",
  "url": "https://www.farfetch.com/de/shopping/kids/polo-ralph-lauren-kids-t-shirt-mit-polo-bear-print-item-35132321.aspx",
  "sku": "35132321",
  "title": "T-Shirt mit Polo Bear-Print",
  "brand": "POLO RALPH LAUREN KIDS",
  "price": 59.0,
  "currency": "EUR",
  "original_price": null,
  "discount_pct": null,
  "rating": null,
  "review_count": null,
  "in_stock": true,
  "image_url": "https://cdn-images.farfetch-contents.com/35/13/23/21/35132321_69402936_480.jpg",
  "category": "girls-clothing-4",
  "price_source": "jsonld+dom"
}
```

Sixteen columns, in that order, in both formats. Real rows are in [`sample_output.json`](sample_output.json) and
[`sample_output.csv`](sample_output.csv) — three products cut from an actual
run, not hand-written, so the field names there are the field names you get.

**`price_source` says how much to trust `price`**, because the same column can
hold two figures with different confidence:

| Value | Meaning |
|---|---|
| `jsonld+dom` | The rendered tile was found and reconciled with the JSON-LD figure — either it corrected the price to what a customer pays, or a single-price tile confirmed there is no discount. Trustworthy. |
| `jsonld` | Structured data only: the tile was missing (this site paints a variable fraction of them) or disagreed. On a discounted item this may be the **pre-promo** price. |
| `dom` | The CSS/URL fallback path — read from the tile's own text, with no JSON-LD to cross-check. |

Without it, two runs that differed only in how much had rendered produced a
false "price changed" in [`diff_runs.py`](#diffing-two-runs), which now reports
that case separately instead.

Three things about that row, because each looks like a bug and is not:

- **`currency` is EUR and the title is German.** That run exited in Europe.
  A fresh visit is geo-redirected on exit IP — currency, language and the URL
  locale follow the address, not the URL you request — see [Geo-redirect](#site-specific-behaviour). The same
  category through a US address returns USD and English.
- **`original_price` and `discount_pct` are `null` here because that product
  was not discounted.** On a sale item all three price columns populate. Worth
  knowing how: Farfetch shows three prices per discounted tile — original 245 €,
  sale 135 €, final 108 € — and its JSON-LD publishes only the middle one. The
  parser reads the tile as well, so `price` is what a customer pays (108),
  `original_price` is the list price (245), and `discount_pct` is computed from
  those two rather than read from the "-45%" the page prints, which is only the
  first of two compounding discounts. Pass `tile_prices_overlay=False` to
  `parse_products()` for the raw JSON-LD figures instead.

  On a sale page this corrects nearly every row (95 of 96 on the run this was
  built against). A row is deliberately left alone when the JSON-LD price is not
  one of the numbers in its tile — the two views then disagree about which
  product it is, and overwriting a correct row is worse than leaving one
  uncorrected. It logs a warning naming the SKU when that happens.

- **`brand` casing is inconsistent** — 16 of 96 brands in that run were all-caps
  (`POLO RALPH LAUREN KIDS`), the rest mixed-case (`Bonpoint`). That is how the
  site stores them. No brand appears in two different casings, so grouping by
  `brand` is safe; normalising is left to you, since it would damage names like
  `DSQUARED2`.

`rating` and `review_count` are `null` on every row: the listing JSON-LD carries
no `aggregateRating` at all.

**A run that finds a sku already written by an earlier page of the same run
drops it**, rather than duplicating the row. Pagination advances by following
`NEXT_PAGE_SELECTOR` on the page just fetched, and a stale or repeating link
would otherwise re-parse a page you already have; this is automatic, on every
engine, not a flag.

---

## Diffing two runs

`diff_runs.py` compares two JSON outputs by `sku` — the tool the price- and
assortment-monitoring use cases above actually depend on:

```bash
python3 playwright_scraper.py --url "$URL" --out "girls_$(date +%F)"
python3 diff_runs.py --old girls_2026-08-31.json --new girls_2026-09-07.json --out diff.json
```

Four buckets, all keyed on `sku`: **added** (new since the last run),
**removed** (delisted, or just off this run's page/category), **changed**
(`price`, `original_price`, `discount_pct`, `currency` or `in_stock` differs,
reported as old value → new value), and **source_changed** — a price that
differs while [`price_source`](#output) also differs, meaning one run got the
DOM-corrected figure and the other the raw JSON-LD one. That says something
about our own two snapshots, not about the site, so it is reported separately
and `--fail-on-change` deliberately ignores it. A row with no `sku` — or a
second row sharing one already seen in the same file — can't be matched across
runs at all, so it's counted separately as
`unmatchable_old`/`unmatchable_new` rather than silently folded into "added"
or "removed".

**It refuses to run if either side was a partial run**, reading the
[`.meta.json` sidecar](#run-metadata) beside each file. A run cut short on page
3 of 10 never saw the products on pages 4–10, and diffing it against a full run
reports every one of them as `removed` — which reads as "delisted" when they
were simply never fetched. Re-run the short side, or pass `--force` to compare
anyway. Output written before run metadata existed (or by
`scraper_api_client.py`, which fetches one page and has no pagination to cut
short) has no sidecar and is compared without complaint.

`--fail-on-change` exits `1` when anything changed, for a cron job that should
only alert on a real diff:

```bash
0 * * * * cd /path/to/farfetch-scraper && \
  python3 playwright_scraper.py --url "$FARFETCH_URL" --out "run_$(date +\%F_\%H)" && \
  python3 diff_runs.py --old "$(ls -t run_*.json | sed -n 2p)" \
                        --new "run_$(date +%F_%H).json" \
                        --out diff.json --fail-on-change || \
  echo "products changed — see diff.json" # replace with a real notification
```

---

## Verification

No served run has been recorded since 2026-10-15; the checks below are what
was actually run.

| Date, commit | Check | Conditions | Result |
|---|---|---|---|
| 2026-12-11, `2f43d63` | Quick start command, `--pages 1`, girls-clothing category | Playwright, a Hetzner datacentre address, no proxy, no `.env` | Akamai `Access Denied`, HTTP 403, 335 bytes, exit 3, nothing written |
| 2026-12-11, `2f43d63` | Offline suite | `python3 smoke_test.py` | passed |
| 2026-12-07, `2f43d63` | [Canary](https://github.com/2scraper/farfetch-scraper/actions/workflows/canary.yml), both jobs | a GitHub runner, headless Chromium | free job: the expected datacentre refusal (green). Proxy job through `FARFETCH_PROXY` (a 2Captcha residential exit): `Access Denied`, HTTP 403, 335 bytes, exit 3 (red) |
| 2026-10-16 to 2026-12-07 | Canary | as above | every run failed; last green 2026-10-15. Causes of runs before 2026-12-07 were not re-examined here |
| 2026-09-07, v0.2.0 | One category page | local Chromium, a clean German residential connection, no proxy | 96 products |
| — | 2Captcha Scraping Browser API | — | not measured |

---

## Using 2Captcha

Four products, each optional and independently useful.

### 1. Captcha solving

[API docs](https://2captcha.com/api-docs) · `--twocaptcha-key` or
`TWOCAPTCHA_KEY`

Runs after **every** navigation, on any page — not scoped to one URL. Both
detectors always run: one over the static HTML, one in the live page over
`___grecaptcha_cfg`, and the results are reconciled.

Both API versions were exercised against a live reCAPTCHA on 2026-09-15 —
2Captcha's own demo page, sitekey read off it rather than pinned. `v2`
(`createTask`/`getTaskResult`) returned a 2,510-character token in 44s; `v1`
(`in.php`/`res.php`) returned a 2,574-character token in 6s. Both work; the
times are one sample each and solve time varies with queue depth, so read
them as "both paths are alive", not as a benchmark.

**Detected is not the same as blocking, and that distinction costs money.**
This site carries a reCAPTCHA in its sign-up modal that has nothing to do with
the catalogue, so a detection on a page whose products are already rendered is
guarding nothing you want. `--solve-captcha` decides what to do about it:

| Value | Behaviour |
|---|---|
| `when-blocked` *(default)* | Solve only when the catalogue is **not** already readable. Product links are counted on the spot — no waiting — so this costs nothing to check. |
| `always` | Solve whenever one is detected. Choose this if you would rather spend a solve than risk missing content that only appears afterwards. |

The check deliberately does **not** work by running the readiness wait first:
on a page the captcha genuinely gates, that would burn 20 seconds before
solving, and solving first is what makes the products appear.

**A challenge this run cannot solve never takes the run down.** No key, or a
solver error, is a warning — the products may well be readable anyway, and a
traceback in their place is strictly worse. If the challenge really was
blocking, the run reports that as [exit 3](#exit-codes) rather than as a
crash.

That reconciliation matters more than it sounds. Farfetch's own wrapper element
declares `data-version="v3"`, while the Google loader the page actually ships is
`api.js?render=explicit` with `size: "invisible"` — the v2-invisible signature.
The parameters are not interchangeable:

| Variant | 2Captcha task | Parameters |
|---|---|---|
| v3 | `RecaptchaV3TaskProxyless` | `minScore` (0.3/0.7/0.9 only) + optional `pageAction` |
| v2 invisible | `RecaptchaV2TaskProxyless` | `isInvisible: true` |
| v2 checkbox | `RecaptchaV2TaskProxyless` | — |

v3 parameters sent for a v2-invisible widget buy a token the site rejects, so the
loader wins over the site's own label.

### 2. Scraping Browser API

[Product](https://2captcha.com/scraper/browser-api/) · `--cdp-endpoint`

Managed Chrome reached over a CDP WebSocket, with proxies and fingerprints
included:

```
ws://{login}-zone-scraping_browser-country-{cc}-pid-{profileId}:{password}@cb.2captcha.com:9222
```

| Segment | Meaning |
|---|---|
| `zone-scraping_browser` | Product zone |
| `country-us` | Exit country for the session. A fresh visit's currency and language follow the exit IP, so this also decides those — as does a country-targeted `--proxy`. |
| `pid-p1` | Profile id: cookies and storage persist per profile |

**One live CDP connection per profile.** A second connection to the same `pid`
is rejected (`profile_locked`); use different pids for parallel sessions. Each
distinct pid creates a profile server-side and profiles are capped per account
(`ERROR_MAX_PROFILES`), so reuse them rather than minting one per run.

The browser can also solve challenges itself, before this project's own solver
gets a turn:

```python
cdp = context.new_cdp_session(page)
cdp.send("Captcha.setAutoSolve", {"autoSolve": True, "options": [{"type": "*"}]})
cdp.on("Captcha.detected",      lambda *_: ...)
cdp.on("Captcha.waitForSolve",  lambda *_: ...)
cdp.on("Captcha.solveFinished", lambda *_: ...)
cdp.on("Captcha.solveFailed",   lambda *_: ...)
```

Equivalents: `page.target.createCDPSession()` in pyppeteer,
`driver.execute_cdp_cmd(...)` in Selenium. All three engines enable it right
after connecting and fall back silently if the endpoint does not implement the
domain. Treat `solveFinished` as the success signal and keep the fallback path —
do not assume every detection completes.

Never set a user agent over `--cdp-endpoint`: it contradicts the fingerprint the
remote browser already presents, which is worse than not setting one.

### 3. Proxies

[Product](https://2captcha.com/proxy) · `--proxy` · `--proxy-file`

Residential, premium, datacenter, ISP, mobile and SOCKS5, with country/state/city
targeting and configurable IP lifetime. Also sold as **2prx.com** — the same
product, not a second service.

One exit for the whole run:

```bash
python3 playwright_scraper.py --url "$URL" \
  --proxy "http://ACCOUNT:PASSWORD@HOST:9999"
```

A pool to spread the run across, which is the reason to hold more than one:

```bash
cat > exits.txt <<'EOF'
# one proxy URL per line; blanks and # comments ignored
http://ACCOUNT:PASSWORD@HOST:9999
http://ACCOUNT:PASSWORD@HOST:10000
http://ACCOUNT:PASSWORD@HOST:10001
EOF

python3 playwright_scraper.py --url "$URL" --pages 20 \
  --proxy-file exits.txt --proxy-rotate per-page --proxy-shuffle
```

| Flag | Default | Description |
|---|---|---|
| `--proxy-file` | – | One proxy URL per line. Wins over `--proxy`, and says so rather than silently picking one. |
| `--proxy-rotate` | `per-run` | `per-run`: one exit for the whole run. `per-page`: a new exit for every page. |
| `--proxy-shuffle` | off | Shuffle the pool at startup, so two runs started at once don't both begin on the first line. |
| `--proxy-block-retries` | `2` | When a page comes back as a bot-challenge, retry it from this many **other** exits before giving up. |

**A rotation relaunches the browser, and that is deliberate rather than
incidental.** Swapping the proxy under a live session would be cheaper and
wrong: cookies a bot manager issued against one exit, replayed from another,
are a stronger signal than either address on its own. So each exit gets a
genuinely fresh browser — new cookie jar, new storage — which is what an
ordinary user on a different network looks like. `per-page` therefore costs a
browser start per page; `per-run` is the default because a session that
changes address mid-flight is more suspicious than one that does not.

**An unusable exit rotates instead of burning retries.** Chromium reports a
dead or misconfigured proxy as `ERR_PROXY_CONNECTION_FAILED` /
`ERR_TUNNEL_CONNECTION_FAILED`, distinct from a timeout — the first wants a
different exit, the second wants another try at the same one. Retrying a proxy
that will not answer just spends the budget.

Credentials go into Playwright's own `username`/`password` fields, never into
`server`: that string becomes a Chromium command-line switch, so a `user:pass`
left in it would land in the browser's argv for anything on the machine that
can run `ps`. Log lines mask credentials but keep host and port — which exit a
run used is the point of the log, and is not the secret.

Three caveats. Rotation is **Playwright-only** for now (`--proxy` still works
on every engine); Selenium's `--proxy-server` flag cannot carry credentials at
all (use Selenium-Wire or an extension); and both flags are ignored with
`--cdp-endpoint`, where the remote browser brings its own exit.

**Match the proxy's country to your fingerprint's.** A US fingerprint arriving on
a German IP is a contradiction that is cheap to detect.

#### Traffic savers: pre-check and media blocking

Both apply only to a browser this repo launches itself behind `--proxy` /
`--proxy-file`. Neither applies with `--cdp-endpoint` (the remote browser has
its own exit and is configured on its own side), or with no proxy at all,
where nothing is metered.

**Pre-check.** Before any browser starts, each of the three engines sends ONE
`HEAD https://www.farfetch.com/robots.txt` through the proxy it is about to
use: the first exit of the pool for Playwright, the `--proxy` value for
pyppeteer, and the bare `scheme://host:port` for Selenium. Selenium sends no
credentials because its browser cannot send them either (see above), so the
pre-check sees exactly what the browser will see.

- A gateway `407` (the credential was refused, or the traffic balance is
  exhausted) or `402` (traffic/balance exhausted) ends the run with **exit 5**.
  The message names `FARFETCH_PROXY` and never prints its value.
- No browser is started, and `<out>.latest_attempt.meta.json` records
  `status: failed`, `stop_reason: proxy_auth_failed`. The data files and
  `<out>.meta.json` from an earlier run are left as they were.
- Any other answer, a 403 from the site, a timeout or a DNS error is not a
  verdict on the proxy, and the run continues exactly as before. A `socks5://`
  proxy is not pre-checked.

**Media blocking.** Behind a local proxy, images, video/audio and web fonts
are not downloaded. No parser here reads them: `image_url` comes from the
markup and the JSON-LD, not from a loaded image. `--load-media` turns this
off.

| Engine | How | Limitation |
|---|---|---|
| Playwright | `context.route` aborts the `image`, `media` and `font` resource types | While a route is installed Playwright turns off its HTTP cache, so a run of many pages re-fetches the scripts and styles it would otherwise have cached |
| pyppeteer | CDP `Fetch.enable` pauses only `Image`/`Media`/`Font` requests, and fails each one | – |
| Selenium | CDP `Network.setBlockedURLs` by file extension (`*.jpg`, `*.webp`, `*.mp4`, `*.woff2`, …) | An image served from a URL without an extension still loads |

Debug screenshots (`*_debug.png`) taken while blocking is on show the page
without its images.

#### Traffic budget

Also only for a browser this repo launches behind `--proxy` / `--proxy-file`:
every byte that browser sends or receives through the proxy is counted, and
`--proxy-budget-mb` (default `10`; `0` = unlimited) caps a run. Once the
running total passes the budget:

- no further listing page, worker page or product page is opened, and the
  browser aborts any request it still tries;
- the products already read are kept, and the run ends with
  `stop_reason: proxy_budget_exceeded` — exit 6 with products, exit 5
  without. It never goes on silently, and a block or an empty page seen on
  the way does not change that code.

The sidecar records `proxy_bytes`, `proxy_budget_bytes` and
`proxy_budget_exceeded` (`null` / `null` / `false` when no local proxy was
used). A proxied run that writes no products records them in
`<out>.latest_attempt.meta.json` beside the untouched data. A proxied run
ends with one line such as `Proxy traffic: 3.2 MB of 10 MB budget`.

The count is an estimate of the tunnelled payload — request line, headers
and body sent, response headers and body as received — not the proxy's
invoice: TLS records, the `CONNECT` exchange, WebSocket frames and the
browser's own background requests are not visible to it, so the bill is a
few per cent higher. 1 MB = 1,000,000 bytes.

| Engine | Counted from |
|---|---|
| Playwright | `request.sizes()` of every finished or failed request |
| pyppeteer | CDP `Network.loadingFinished.encodedDataLength` of every `http(s)` response that came over the network, plus each request's line, headers and body (`Network.requestWillBeSent`) |
| Selenium | the same CDP events, read from Chrome's performance log |
| pre-check | the `HEAD` itself (request + response headers) |

Measured 2026-10-20 against a local stub page holding a png, a jpg, a woff2,
an mp4 and a script. Without blocking, every engine fetched all of them. With
blocking, Playwright and Selenium fetched only the page and the script, and
pyppeteer fetched the page, the script and `/favicon.ico`. A live
comparison against farfetch.com was not possible that day: from a
datacentre address, both the plain run and the run with blocking forced
(Playwright, no proxy, one listing page) got Akamai's 403 `Access Denied`
(exit 3), the same refusal described in the exit-code section.

### 4. Fingerprints

[Product](https://2captcha.com/buy-fingerprints) · `--fingerprint`

```bash
python3 playwright_scraper.py --url "$URL" \
  --fingerprint --fp-tags "Windows,Chrome,Desktop" --fp-country us
```

`fingerprint_client.py` fetches one and applies it to a local Playwright context:
user agent, screen, locale, `navigator.platform` / `hardwareConcurrency` /
`deviceMemory`, and WebGL vendor/renderer on **both** `WebGLRenderingContext` and
`WebGL2RenderingContext` — patching only one leaves a mismatch easier to spot than
the original values. Responses are cached on disk, keyed on the filter set,
because the endpoint is billed per successful response with a per-minute cap.

Local browsers only. With `--cdp-endpoint` it is ignored: the remote browser
brings its own, and stacking two creates a contradiction.

It is a JS-level patch. A fingerprinter that cross-checks a claimed GPU against
real rendering output still wins — this raises the floor, it is not a disguise.

---

## How the parser works

`product_parser.py` does all extraction; `output_writer.py` holds the row model
and the JSON/CSV writers. Two paths, in order:

**1. JSON-LD (primary).** Reads `<script type="application/ld+json">`, walks
`ItemList` / `itemListElement` and pulls each `Product`. Handles both flat
Products and `ListItem`-wrapped entries.

**2. CSS + URL pattern (fallback).** Only if the first path yields nothing.
Anchors on `href` matching `-item-<digits>.aspx` — chosen because a URL pattern
outlives CSS class churn — then reads title, brand and prices from around the
matched link.

Three details that are easy to get wrong on this site:

- **The product URL is in `offers.url`, not `node.url`.** No product carries
  `node.url`. Read the wrong field and every row points at the category page
  while title, brand and price all look correct — which is what makes it hard to
  notice.
- **There is no `sku` field.** The product id is in the URL, so both paths
  recover it from `-item-(\d+)\.aspx`.
- **Widen to the parent only when it holds exactly one item link.** More than one
  means the search escaped into a shared grid wrapper, where a product can
  inherit its neighbour's data.

Prices parse `$ € £ ¥`, prefixed dollars (`HK$`, `A$`, `NT$`, …) **and**
3-letter ISO codes (`AED 100`, `100 CHF`) in either position, in all three
grouping conventions: `1,234.56`, `1.234,56` and `1 234,56` — including the
no-break and narrow-no-break spaces a rendered page actually uses. When both a
dot and a comma appear, whichever comes last is the decimal point; when only
one does, three trailing digits means a thousands grouping (`$1,234` is 1234,
not 1.234 — none of the currencies here have a 3-digit subunit). Space
grouping requires full three-digit groups, so a size list beside a price
(`5 yrs, 6 yrs 200 €`) cannot merge into one number.

A **prefixed** dollar names its currency (`HK$` is HKD, not USD); a bare `$`
is a guess and reads as USD, which is what it means on the US site. The
JSON-LD path supplies the real currency whenever the site publishes one, and
the DOM overlay never overwrites it.

**One assumption worth knowing**, because it is the overlay's load-bearing
one: every price in a tile is taken to belong to the same discount chain, so
the lowest is what a customer pays. An installment price inside a tile would
break that. Checked against a live 106-tile capture — none carried one, and
the page's Klarna/`Raten` text sits in the footer, outside any tile — so it is
pinned as a known limitation in the test suite rather than guarded against
with locale-chasing word lists or a ratio threshold that would reject this
site's real 60%+ discounts.

Codes are matched against an allowlist of real ISO 4217 codes rather than a bare
`[A-Z]{3}`, so a size chart (`XXL 100`) doesn't become a phantom price. A written
code sets `currency` outright; a bare symbol can only ever be mapped to its most
likely code, which is why `$` alone yields `USD` and the DOM overlay never
overwrites a currency that JSON-LD stated explicitly.

---

## Site-specific behaviour

**Geo-redirect.** Farfetch redirects a fresh visit on **exit IP**, and the URL
you request has no say in it. Measured repeatedly: a European address gives
`/de/` URLs, `125 €` with the symbol after the number, and localised product
names; a US address gives `$125` and English.

That is a measurement of what a first, cookie-less visit does — **not the whole
mechanism.** Farfetch's own help pages describe a *shopping location* the
customer can set, with currency following the shipping destination, and that
choice is remembered per session. So the exit IP is what decides the **default**
for a scraper arriving with no state, which is exactly the case here (every
rotation starts a fresh browser — see [proxies](#3-proxies)); it is not a claim
that IP is the only input the site has. If you need a specific market
guaranteed rather than inferred, verify it in the output — `currency` on every
row, and the locale in the sidecar's `final_url` — instead of assuming the IP
settled it.

So pin the exit IP, whichever way you reach the site:

- **A proxy** — set the country (and state or city) in the proxy's own targeting,
  then pass it with `--proxy`. Works for any local browser, and for the remote one
  too if you override its proxy there.
  See [2captcha.com/proxy](https://2captcha.com/proxy).
- **The Scraping Browser URL** — the `country-` segment picks the exit country for
  that session, so `country-us` gives USD and English without touching anything
  else.

Both routes do the same job: they decide which country Farfetch thinks you are
in. Pick one per run rather than setting both to different countries.

**Use filtered category URLs, not the bare hub.** `/shopping/kids/items.aspx` has
one JSON-LD block of type `Organization` and **zero** products;
`/shopping/kids/girls-clothing-4/items.aspx` has all 96. A hub URL from a European
IP would have returned zero products with nothing obviously wrong.

**Bot management.** Category pages sit behind Akamai Bot Manager (`_abck`,
`bm_sz`). A real browser clears it silently — including an ordinary local
Chromium on a clean residential IP (2026-09-07). It did not clear for headless
Chromium on a datacentre address (2026-12-11) or behind the canary's residential
proxy (2026-11-05, 2026-12-07), and the refusal carries no challenge to solve.

**Pagination is not in the markup you would expect.** Measured 2026-09-07: the
page serves **no anchor** matching `a[data-testid='pagination-next']`,
`a[rel='next']` or `li.pagination-next a` — the visible pager is built
client-side without any of them. What it does serve is
`<link rel="next" href="...?page=2">` in `<head>`, a standards-based signal
that costs nothing to read and long outlives a build-generated attribute. So
that selector leads, and `product_parser.page_url()` reconstructs `?page=N`
behind it if even that disappears.

This mattered more than it sounds. Before the fallback existed, `--pages 3`
returned page 1 and exited **0** — a complete, successful-looking run holding a
third of the data. That is why the loop now stops on a page that contributes no
new `sku` (a property of the data) rather than on a missing link (a property of
a selector), and why the [canary](#run-metadata) requests three pages: with one
page, pagination is never exercised at all.

**How much of the page has rendered varies, and it affects the prices.** Two
measurements, both real: an early capture of a filtered category page had 96
products in the JSON-LD but only 18 product anchors in the DOM, while two
captures of a sale page had all of them — 108 anchors for 96 products, the extra
few being recommendation tiles.

This is why the JSON-LD path is primary: it carries every product regardless of
what has painted, and a DOM-only scraper would under-report on the first kind of
page. But the discount correction described in [Output](#output) reads the
rendered tiles, so on a page that has only partly painted, some rows keep the
JSON-LD price. If a sale page comes back with far fewer discounted rows than it
should, that is the reason — raise the wait or re-run, and use `--dump-html` to
see what the parser was actually given.

**The sign-up modal has its own captcha**, unrelated to Akamai — a Google
reCAPTCHA inside the modal. Nothing in this repo submits that form.

---

## Legal

MIT licensed — see [LICENSE](LICENSE).

Scrape responsibly: public catalogue data only, at a rate that does not degrade
the site. Read Farfetch's terms of service and the law in your jurisdiction
before running at volume. This project deliberately never submits the
registration form, and you should not either.

## Guides

- [How to run the 2scraper scrapers: setup, proxies, exit codes and access modes](https://2captcha.com/h/how-to-run-2scraper-open-source-scrapers) — installation, `.env`, `.meta.json` for the whole family.

## Related scrapers

Same CLI conventions, same output contract (one row per item, JSON or CSV, a `.meta.json` sidecar and shared exit codes):

- [Givenchy Beauty scraper](https://github.com/2scraper/givenchy-scraper) — Products, prices and shades across 11 storefront locales
- [Home Depot scraper](https://github.com/2scraper/homedepot-scraper) — Per-store prices, stock, brands, models and ratings…
- [Indiegogo scraper](https://github.com/2scraper/indiegogo-scraper) — Project listings, campaign pages and reward tiers
- [Kohl's scraper](https://github.com/2scraper/kohls-scraper) — Prices, price ranges, sale and clearance labels, ratings…
- [KOSÉ scraper](https://github.com/2scraper/kose-scraper) — Japanese beauty products from Maison KOSÉ…
- [LG scraper](https://github.com/2scraper/lg-scraper) — Every model in an lg.com category

All scrapers: [github.com/2scraper](https://github.com/2scraper) · Need another site? [Open a request](https://github.com/2scraper/.github/issues/new?title=%5BScraper%20request%5D%20)
