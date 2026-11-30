"""
output_writer.py
-----------------
Shared product model + JSON/CSV writers used by all three scrapers.
"""

import contextlib
import csv
import json
import os
import re
import tempfile
import uuid

import notify
import proxy_meter
from dataclasses import dataclass, asdict, field
from datetime import datetime, timezone
from typing import Optional, List, Set


@dataclass
class Product:
    source: str = "farfetch.com"
    scraped_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    url: str = ""
    sku: Optional[str] = None
    title: Optional[str] = None
    brand: Optional[str] = None
    price: Optional[float] = None
    # No guessed default: a caller that doesn't know the currency should say
    # so (None) rather than silently claiming USD.
    currency: Optional[str] = None
    original_price: Optional[float] = None
    discount_pct: Optional[float] = None
    rating: Optional[float] = None
    review_count: Optional[int] = None
    in_stock: Optional[bool] = None
    image_url: Optional[str] = None
    category: Optional[str] = None
    # Where `price` came from, because the same column can hold two figures
    # with different confidence and nothing used to say which:
    #   "jsonld+dom" — the rendered tile was found and reconciled with the
    #                  JSON-LD figure: either it corrected the price to the
    #                  one a customer pays, or the tile showed a single price
    #                  confirming there is no discount. Trustworthy.
    #   "jsonld"     — structured data only; the tile was missing (this site
    #                  renders a variable fraction of them) or disagreed, so
    #                  on a discounted item this may be the PRE-PROMO price.
    #   "dom"        — the CSS/URL fallback path: read from the tile's own
    #                  text, with no JSON-LD to cross-check.
    # Without this, two runs that differed only in how much had rendered
    # produced a false "price changed" in diff_runs.py.
    price_source: Optional[str] = None


@dataclass
class ProductVariant:
    """One SIZE of one product, from a detail page.

    A second row type rather than more columns on Product, because it is a
    different KIND of thing: a listing row is a product, this is a product in
    one size, and the two have different unique keys. The family rule for
    that case is followed here — the shared prefix keeps Product's field
    names and order, site-specific fields go at the end, `sku` still means
    "the id", and the run's `mode` goes in the sidecar because the repo no
    longer implies which kind of row a file holds.

    `sku` is the VARIANT sku ("36899289-19"), which is what is actually
    unique; `product_id` ("36899289") is what groups a product's sizes.
    Deduping on product_id would throw away every size but one.

    Two of Product's columns are deliberately absent, and the reason is a
    measurement rather than a preference: across seven captured detail pages
    there is no `aggregateRating` and no `ratingValue` anywhere in the
    markup — 0 occurrences — so `rating` and `review_count` would be null on
    every row of every run.

    See product_detail_parser.py for what else was looked for and not found
    (merchant, shipping), and for the one field that is present but
    identical on all 38 variants seen (the return policy), which makes it a
    line in the README rather than a column.
    """
    source: str = "farfetch.com"
    scraped_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    url: str = ""
    sku: Optional[str] = None
    title: Optional[str] = None
    brand: Optional[str] = None
    price: Optional[float] = None
    currency: Optional[str] = None
    original_price: Optional[float] = None
    discount_pct: Optional[float] = None
    in_stock: Optional[bool] = None
    image_url: Optional[str] = None
    category: Optional[str] = None
    price_source: Optional[str] = None
    # --- detail-page specific, from here down ---
    product_id: Optional[str] = None
    size: Optional[str] = None
    color: Optional[str] = None
    composition: Optional[str] = None
    # All distinct photos of the product, "|"-joined so the column stays flat
    # in CSV. Measured: JSON-LD carries the complete set (2-4 per product);
    # the extra image URLs in the page are the same shots at a smaller width.
    image_urls: Optional[str] = None


def dedupe_by_sku(products: List[Product], seen: Set[str]) -> List[Product]:
    """Drop products whose sku already appeared earlier in this same run.

    `seen` is mutated in place, so callers thread the same set across pages —
    a stale or repeating NEXT_PAGE_SELECTOR link then re-parses a page without
    duplicating its rows into the final output. A product with no sku (the
    fallback parser failing to recover one) is always kept: there is nothing
    to key a duplicate check on, and dropping it would be a silent data loss
    rather than a duplicate removal.
    """
    fresh = []
    for p in products:
        if p.sku is None or p.sku not in seen:
            if p.sku is not None:
                seen.add(p.sku)
            fresh.append(p)
    return fresh


@contextlib.contextmanager
def _atomic(path: str, newline: Optional[str] = None):
    """Write to a temporary file beside `path`, then rename over it.

    `open(path, "w")` truncates before a single byte is written, so a crash,
    a kill, a full disk or a Ctrl-C halfway through `json.dump` leaves a
    SHORTER file where a complete one was. That breaks the promise `save()`
    keeps by refusing to overwrite good output with an empty result: the
    previous good run would be destroyed by the ATTEMPT to replace it rather
    than by its outcome. Reproduced here before the fix: a 433-byte good
    `out.json` came back as 12 bytes of invalid JSON when `json.dump` failed
    part-way through.

    The sidecar matters most: `<out>.meta.json` is the file a consumer
    branches on, so a truncated one beside good rows reads as a broken run
    over data that is fine.

    * the temp file goes in the target's OWN directory, because `os.replace`
      is atomic only within one filesystem;
    * `fsync` before the rename makes the bytes durable, not merely visible;
    * `newline` is passed through because the csv module needs `newline=""`
      and that has to survive the move into the temp file.
    """
    directory = os.path.dirname(os.path.abspath(path)) or "."
    handle = tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", newline=newline, dir=directory,
        prefix=os.path.basename(path) + ".", suffix=".tmp", delete=False)
    try:
        with handle:
            yield handle
            handle.flush()
            os.fsync(handle.fileno())
        # `NamedTemporaryFile` creates at 0600 and `os.replace` keeps that
        # mode, so without this every output would be owner-readable only —
        # a regression from `open(path, "w")`, which honours the umask. An
        # existing target keeps its OWN mode (someone may have tightened it
        # on purpose); a new one gets exactly what `open()` would have given
        # it. Never a flat 0o644: that narrows 0664 under umask 002.
        try:
            mode = os.stat(path).st_mode & 0o777
        except OSError:
            umask = os.umask(0)
            os.umask(umask)
            mode = 0o666 & ~umask
        os.chmod(handle.name, mode)
        os.replace(handle.name, path)
    except BaseException:
        # Including KeyboardInterrupt: an interrupted run must not leave
        # `out.json.ab12cd.tmp` behind beside the good file.
        try:
            os.unlink(handle.name)
        except OSError:
            pass
        raise


# A spreadsheet treats a cell beginning with one of these as a FORMULA rather
# than as text, and every string in these rows was written by whoever listed
# the product — a title, a brand, a colour. The tab and the two newlines are
# here because some readers strip a leading one and execute what follows.
CSV_FORMULA_LEADS = ("=", "+", "-", "@", "\t", "\r", "\n")

# Excel, Google Sheets and LibreOffice read a leading apostrophe as "the rest
# of this cell is text" and do not display it. A consumer parsing the file
# with the `csv` module DOES see it, which is why the count goes into the
# sidecar as `csv_cells_escaped` rather than staying silent.
CSV_FORMULA_ESCAPE = "'"


def _csv_escape(v):
    """Neutralise a formula-shaped cell. Returns (value, was_escaped).

    Only STRINGS are touched: escaping a number would turn `-5` into text and
    break every sum over the column. CSV only — the JSON output keeps the
    site's bytes exactly as served.
    """
    if isinstance(v, str) and v.startswith(CSV_FORMULA_LEADS):
        return CSV_FORMULA_ESCAPE + v, True
    return v, False


def _csv_value(v):
    # Every column in both row classes is already flat (image_urls is
    # "|"-joined by the parser), but a list reaching the writer is joined
    # here, BEFORE the formula escape — a joined cell is text too and can
    # start with a formula character while the list itself is not a string.
    if isinstance(v, (list, tuple)):
        return "|".join(str(x) for x in v)
    if isinstance(v, dict):
        return json.dumps(v, ensure_ascii=False)
    return v


def write_json(products: List[Product], path: str) -> None:
    with _atomic(path) as f:
        json.dump([asdict(p) for p in products], f, ensure_ascii=False, indent=2)


def write_csv(products: List[Product], path: str,
              row_type=None) -> int:
    """Write the CSV and return how many cells were formula-escaped."""
    # An empty result still gets the header row. A zero-byte file makes a
    # consumer fail on read (no columns to parse) instead of reading a valid
    # table with zero rows — and "an empty result is still a well-formed
    # result" is the same principle as `save` refusing to overwrite good data.
    #
    # `row_type` says WHICH header, and only matters when there are no rows to
    # take it from. With a second row kind in the repo, defaulting to Product
    # would give an empty detail run a listing header — a file whose columns
    # describe something it does not contain.
    if not products:
        with _atomic(path, newline="") as f:
            csv.DictWriter(f, fieldnames=list(
                asdict((row_type or Product)()).keys())).writeheader()
        return 0
    fieldnames = list(asdict(products[0]).keys())
    escaped = 0
    with _atomic(path, newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for p in products:
            row = {}
            for k, v in asdict(p).items():
                value, was_escaped = _csv_escape(_csv_value(v))
                row[k] = value
                escaped += was_escaped
            writer.writerow(row)
    return escaped


# Exit code used when a run completes but produced nothing. Distinct from 1
# (crash) so a caller can tell "ran, found nothing" from "blew up".
EXIT_NO_PRODUCTS = 4

# Exit code for a run blocked by a bot-check/challenge page before parsing
# even started — distinct from EXIT_NO_PRODUCTS so a caller can tell "the
# category is genuinely empty" from "something stood between us and the
# content". See product_parser.detect_bot_challenge.
EXIT_BLOCKED = 3

# Exit code for a run that gathered SOME products and then stopped early —
# a page-load timeout, or a challenge, on page 3 of 10. The output file is
# still written (throwing away three good pages would be worse), but it is
# not a complete picture of the category, and a consumer that cannot tell
# the difference will read the pages that were never fetched as products
# that disappeared from the catalogue. See write_run_meta.
EXIT_PARTIAL = 6

# Exit code for a run that never GOT the page: a navigation timeout, a dead
# or unauthenticated proxy, a DNS failure, or an edge answering 4xx/5xx with
# something that is not the listing.
#
# This is the gap the 2026-09-11 audit found, and it is the same bug class as
# the one above it: every one of those used to return EXIT_NO_PRODUCTS, so a
# dead proxy, a network flap and a genuinely empty category were one value to
# an automated caller. Those want three different responses — retry the same
# exit, change exit, accept the answer — and the caller had no way to choose.
#
# 5 rather than a new number: the family exit-code contract already reserves
# it for "the transport failed" (scraper_api_client has used it for a Scraper
# API error since it was written), and the browser engines simply had no way
# to say the same thing. Widening it from "remote API error" to "the fetch
# failed" keeps ONE meaning per code across the family — see CHANGELOG.
#
# Deliberately NOT applied when products were gathered: a timeout on page 7
# of 10 is a PARTIAL run (exit 6, output written), which is already right.
# This only decides what a run holding nothing reports.
EXIT_FETCH_FAILED = 5

# Exit code for Selenium's driver-startup watchdog: chromedriver could not be
# BUILT within the timeout, so no page was ever requested. 124 because that is
# what `timeout(1)` uses and what a harness already understands.
#
# Named here rather than spelled 124 inside selenium_scraper because it is
# part of the documented contract: the canary's exit-code table explained it
# as "the page never became ready", which is the wrong cause entirely, and a
# magic number in one engine is how a table comes to describe something else.
# Unreachable from the other engines, which have no separate driver to start.
EXIT_DRIVER_TIMEOUT = 124


# Stop reasons that mean the run never obtained the page, as opposed to
# obtaining it and finding nothing on it. Kept as data next to the exit code
# they map to, so an engine cannot invent a reason that silently falls
# through to "no products" — the failure this list exists to prevent.
# NOTE: this no longer decides the exit code -- see the `not complete`
# branch in _finish_code. It remains the documented vocabulary of
# transport reasons, and the suite asserts it shares no member with
# COMPLETE_STOP_REASONS, which is exactly what keeps the rule that
# replaced it honest: a reason cannot be both "we finished" and "we
# never got there".
FETCH_FAILURE_STOP_REASONS = ("page_load_timeout", "proxy_unusable",
                              "http_error", "proxy_auth_failed",
                              "browser_closed")

# What each engine raises once the browser behind it is gone, measured
# 2026-11-27 by killing a local Chromium under each driver. Over CDP,
# Playwright still reported page.is_closed() False and browser.is_connected()
# True afterwards, so the exception is the only reliable sign. A page that is
# merely navigating raises something else ("page is navigating", "Execution
# context was destroyed") and stays a quiet retry.
_BROWSER_GONE_TYPES = ("TargetClosedError", "InvalidSessionIdException",
                       "BrowserClosed")
_BROWSER_GONE_RE = re.compile(
    r"Target page, context or browser has been closed"        # Playwright
    r"|Session closed\. Most likely the page has been closed"  # pyppeteer
    r"|Protocol error [\w.]+: Target closed"                   # pyppeteer, call in flight
    r"|invalid session id")                                    # Selenium


class BrowserClosed(RuntimeError):
    """The browser went away mid-run, told by something other than the
    exception text (pyppeteer: its CDP connection dropped)."""


def browser_gone(exc: BaseException) -> bool:
    """True when `exc` means the browser itself is gone, not a busy page.

    A closed browser is a transport failure (`stop_reason: browser_closed`):
    the page in hand is recorded as failed, and the products of the pages
    before it are kept (exit 6) — or, with none yet, the run is exit 5.
    Before this, the driver's exception escaped the page loop as a crash
    (exit 1) and threw those products away.
    """
    return (type(exc).__name__ in _BROWSER_GONE_TYPES
            or bool(_BROWSER_GONE_RE.search(str(exc))))


def stop_reason_for(*, load_failed: bool, blocked_by: Optional[str],
                    http_status: Optional[int] = None,
                    proxy_failure: Optional[str] = None,
                    parse_drift: bool = False,
                    browser_closed: bool = False) -> str:
    """The one place that names why a page did not yield content.

    Shared by the engines for the same reason finish_run() is: three copies
    of this triage drift, and the drift is silent — one engine reporting a
    dead proxy as a timeout while its twin calls it a block, on the same
    page. Keyword-only so adding a signal later cannot silently re-bind an
    existing caller's positional argument.

    Ordered by how much each signal PROVES, not by how cheap it is to test:
    naming the vendor that refused us is a stronger
    statement than "the status was 403", which is stronger than "it timed
    out", so the specific reason wins over the general one.
    """
    if blocked_by:
        return f"blocked_{blocked_by}"
    if proxy_failure:
        return "proxy_unusable"
    if http_status is not None and http_status >= 400:
        return "http_error"
    if browser_closed:
        # The browser went away under the page: not a slow site, and no
        # retry against it can help.
        return "browser_closed"
    if load_failed:
        return "page_load_timeout"
    if parse_drift:
        # Last, because everything above says the page never arrived while
        # this one says it arrived and we failed to read it. It is not a
        # complete run, so with nothing gathered the exit code is
        # EXIT_FETCH_FAILED (5) — no content was obtained — and with earlier
        # pages gathered it is EXIT_PARTIAL (6). Never EXIT_NO_PRODUCTS: the
        # page linked to products, so "the catalogue is empty" is false. The
        # sidecar and the log name it as OUR bug rather than the network's,
        # which is what a reader needs in order to look in the right place.
        return "parse_drift"
    return "completed"


def write_run_meta(out_prefix: str, meta: dict) -> str:
    """Write a run-metadata sidecar next to the output, return its path.

    Deliberately a separate `<out>.meta.json` rather than columns on every
    product row: this describes the RUN, not the product, and repeating it
    across 96 identical rows would both bloat the output and change the
    schema every consumer of this project already parses.

    diff_runs.py reads it to refuse an assortment comparison between runs
    that are not both complete — the failure mode it exists to prevent is a
    partial run's un-fetched pages being reported as delisted products.
    """
    path = f"{out_prefix}.meta.json"
    with _atomic(path) as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    print(f"[+] Wrote run metadata -> {path} (status={meta.get('status')})")
    return path


# Beside `<out>.meta.json`, never instead of it: that file describes the data
# beside it and is written only with that data. This one records an attempt
# that ended before any data could be written.
ATTEMPT_META_SUFFIX = ".latest_attempt.meta.json"


def write_failed_attempt(out_prefix: str, *, stop_reason: str,
                         start_url: Optional[str], pages_requested: int,
                         transport_error: str, mode: str = "listing") -> str:
    """Record a run that ended before `finish_run` could run at all.

    Used when the proxy gateway refused the pre-check, so no browser was
    started. Writes ONLY `<out>.latest_attempt.meta.json`: the data files and
    `<out>.meta.json` from an earlier good run stay exactly as they were, so
    the two never contradict each other.
    """
    meta = run_meta(status="failed", stop_reason=stop_reason,
                    pages_requested=pages_requested, pages_completed=0,
                    start_url=start_url or "", final_url=start_url or "",
                    products=0, mode=mode)
    meta.update(blocked=False, transport_error=transport_error,
                data_updated=False)
    # proxy_bytes / proxy_budget_bytes / proxy_budget_exceeded
    meta.update(proxy_meter.sidecar())
    path = f"{out_prefix}{ATTEMPT_META_SUFFIX}"
    with _atomic(path) as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    print(f"[+] Wrote attempt metadata -> {path} (status=failed, "
          f"stop_reason={stop_reason}); the data and {out_prefix}.meta.json "
          f"were left as they were.")
    proxy_meter.report()
    return path


def run_meta(status: str, stop_reason: str, pages_requested: int,
             pages_completed: int, start_url: str, final_url: str,
             products: int, pages_failed: Optional[List[int]] = None,
             *, run_id: Optional[str] = None,
             started_at: Optional[float] = None,
             rows: Optional[List[Product]] = None,
             mode: str = "listing") -> dict:
    """Build the metadata dict for a finished run.

    `status` is the field a consumer branches on:
      complete — every requested page was fetched, or the site's own
                 pagination genuinely ran out (nothing more existed to get)
      partial  — products were gathered, then the run stopped early
      failed   — nothing was gathered at all

    `pages_failed` lists the pages that did not yield data, by number.
    `pages_completed` alone was enough only while pages were fetched strictly
    in order, where "3 of 10 completed" could only mean 1-2-3: a count is not
    a description once pages can be fetched independently and page 3 can fail
    while 4 and 5 succeed. Recording the numbers keeps the sidecar honest
    about WHICH part of the catalogue is missing, not just how much.
    """
    finished = datetime.now(timezone.utc)
    meta = {
        "source": "farfetch.com",
        "run_id": run_id or new_run_id(),
        # WHICH KIND of row this file holds. The repo used to have one, so the
        # repo implied it; with detail rows it no longer does, and a consumer
        # that reads a variant file as a listing file gets several rows per
        # product and calls it a catalogue that grew.
        "mode": mode,
        "status": status,
        "stop_reason": stop_reason,
        "pages_requested": pages_requested,
        "pages_completed": pages_completed,
        "pages_failed": pages_failed or [],
        "products": products,
        "start_url": start_url,
        "final_url": final_url,
        "finished_at": finished.isoformat(),
    }
    if started_at is not None:
        meta["started_at"] = datetime.fromtimestamp(
            started_at, timezone.utc).isoformat()
        meta["duration_s"] = round(finished.timestamp() - started_at, 1)
    if rows is not None:
        meta["quality"] = quality_metrics(rows)
    return meta


def new_run_id() -> str:
    """A short id for one run.

    Exists so a log line, a sidecar and a support request can be tied
    together — "the run that failed" is not identifying when a scraper is on
    a schedule. Short and random rather than a hash of the arguments: two
    runs of the same command ARE different runs, and that is the thing being
    identified.
    """
    return uuid.uuid4().hex[:12]


def quality_metrics(products: List[Product]) -> dict:
    """Coverage of the columns that are allowed to be null, as fractions.

    In the sidecar rather than only in the canary, because a consumer needs
    it for the same reason the canary does: a run can return the right NUMBER
    of rows with a column silently empty, and "96 products" says nothing
    about whether their prices rendered. Previously this was computed only
    inside .github/canary_check.py, so every other consumer had to recompute
    it — or, in practice, not notice.

    Fractions, not counts: a count has to be read against the row total to
    mean anything, and a fraction is what a threshold compares against.
    Rounded to three places so a sidecar diff does not churn on noise.
    """
    total = len(products)
    if not total:
        return {"rows": 0}

    def share(pred) -> float:
        return round(sum(1 for p in products if pred(p)) / total, 3)

    return {
        "rows": total,
        "priced": share(lambda p: p.price is not None),
        "with_currency": share(lambda p: p.currency is not None),
        "with_title": share(lambda p: bool(p.title)),
        "with_brand": share(lambda p: bool(p.brand)),
        "with_image": share(lambda p: bool(p.image_url)),
        "with_sku": share(lambda p: p.sku is not None),
        "discounted": share(lambda p: p.discount_pct is not None),
        # The one that is provenance rather than coverage: how much of the
        # price data was confirmed against a rendered tile instead of taken
        # from JSON-LD alone. A drop here is how a snapshot-taken-too-early
        # run announces itself.
        "dom_confirmed_price": share(
            lambda p: p.price_source == "jsonld+dom"),
    }


def save(products: List[Product], out_prefix: str, fmt: str,
         allow_empty: bool = False, row_type=None,
         stats: Optional[dict] = None) -> int:
    """Write JSON/CSV and return a process exit code.

    Returns 0 when products were written, EXIT_NO_PRODUCTS when there were
    none. Callers are expected to exit with it.

    On zero products, nothing is written at all unless `allow_empty`. Two
    reasons, and a live run demonstrated both. A page-load timeout produced
    `Saved 0 products -> out.json` and exit 0: a two-byte `[]` that a
    consuming pipeline reads as a successful run with no stock. Worse, if the
    file already held a good result from an earlier run, that result is now
    gone — the failure destroyed the last known good data. So an empty result
    leaves the previous file intact and says why.

    `allow_empty=True` is for the legitimate case: a filter that genuinely
    matches nothing, where an empty file is the answer.
    """
    if not products and not allow_empty:
        print(f"[!] 0 products — refusing to write {out_prefix}.json/.csv, so an "
              f"earlier good result isn't overwritten with an empty one. "
              f"Pass --allow-empty if an empty result is the expected answer.")
        return EXIT_NO_PRODUCTS

    if fmt in ("json", "both"):
        write_json(products, f"{out_prefix}.json")
        print(f"[+] Saved {len(products)} products -> {out_prefix}.json")
    if fmt in ("csv", "both"):
        escaped = write_csv(products, f"{out_prefix}.csv", row_type=row_type)
        print(f"[+] Saved {len(products)} products -> {out_prefix}.csv")
        # Through `stats`, not the return value, because the return value is
        # an EXIT CODE. finish_run threads it into the sidecar.
        if stats is not None:
            stats["csv_cells_escaped"] = escaped
        if escaped:
            print(f"[!] {escaped} CSV cell(s) began with a formula character "
                  f"and were prefixed with {CSV_FORMULA_ESCAPE!r} so a "
                  f"spreadsheet reads them as text. The JSON output is "
                  f"unchanged — see csv_cells_escaped in the sidecar.")
    return 0 if products else EXIT_NO_PRODUCTS


# Stop reasons that mean the run saw everything there was to see. Anything
# else ended the page loop early, so the result is only a partial view.
#
# "no_new_products" belongs here and "pagination_exhausted" is kept for the
# engines that still stop on a missing next-link: the first is a property of
# the DATA (a page contributed nothing not already seen, so the listing is
# over), while the second is a property of a CSS SELECTOR and is therefore
# the weaker signal — a renamed attribute looks identical to a short
# catalogue. See playwright_scraper.py, which now falls back to the ?page=
# convention rather than trusting the selector to decide.
COMPLETE_STOP_REASONS = ("completed", "pagination_exhausted", "no_new_products")


def finish_run(products: List[Product], out_prefix: str, fmt: str,
               allow_empty: bool, *, blocked: bool, stop_reason: str,
               pages_requested: int, pages_completed: int,
               start_url: str, final_url: str,
               pages_failed: Optional[List[int]] = None,
               run_id: Optional[str] = None,
               started_at: Optional[float] = None,
               webhook: Optional[str] = None,
               mode: str = "listing", row_type=None) -> int:
    """Write output + the run-metadata sidecar; return the exit code.

    Shared by all three browser engines so the status/exit-code mapping
    cannot drift between them.

    The metadata sidecar is written ONLY when the product file was written.
    Otherwise a failed run would leave a "status": "failed" sidecar next to
    the previous run's still-intact good output (which `save` deliberately
    does not overwrite) — the two files would contradict each other, and
    diff_runs.py would refuse to compare data that is in fact fine.
    """
    # Completeness is decided by the reason AND by the evidence. A named
    # list of stop reasons cannot cover a failure recorded somewhere else,
    # and `pages_failed` is somewhere else: a run whose loop ended for a
    # COMPLETE reason while individual pages failed reported exit 0 and
    # `status: complete` with a non-empty `pages_failed` in the same
    # sidecar — a file that contradicts itself, and a pipeline branching
    # on `status` reading a short run as a whole one.
    #
    # Found by a third-party audit of a sibling repo and measured across
    # the family by CALLING each `finish_run` rather than grepping for the
    # fix: 28 of 32 repos behaved this way. Same shape as the exit-code
    # unification this file already carries — a rule keyed on a list of
    # names has a hole for every name nobody added to it.
    meter = proxy_meter.current()
    if meter.exceeded:
        # The run stopped itself at --proxy-budget-mb. That outranks whatever
        # the pages it did fetch said: rows kept -> 6, none -> 5 (never 3/4).
        stop_reason, blocked = proxy_meter.STOP_REASON, False
    complete = stop_reason in COMPLETE_STOP_REASONS and not pages_failed
    write_stats: dict = {}
    rc = save(products, out_prefix, fmt, allow_empty=allow_empty,
              row_type=row_type, stats=write_stats)
    wrote_output = bool(products) or allow_empty

    status = "complete" if (products and complete) else (
        "partial" if products else "failed")
    # Built ALWAYS, written only beside a file that exists. The sidecar rule
    # is unchanged — a "failed" sidecar next to the previous run's still-intact
    # good output would contradict it — but the webhook needs the same summary
    # for exactly the runs that write nothing, which are the ones somebody
    # wants to be told about.
    meta = run_meta(
        status=status, stop_reason=stop_reason,
        pages_requested=pages_requested, pages_completed=pages_completed,
        pages_failed=pages_failed,
        start_url=start_url, final_url=final_url, products=len(products),
        run_id=run_id, started_at=started_at, rows=products,
        mode=mode)
    # UNDER what the run already recorded, never over it: housekeeping must
    # not overwrite a key the run itself set.
    for k, v in write_stats.items():
        meta.setdefault(k, v)
    for k, v in proxy_meter.sidecar().items():
        meta.setdefault(k, v)
    if wrote_output:
        write_run_meta(out_prefix, meta)
    elif meter.active:
        # Nothing written, but what the proxy carried is still recorded
        # beside the untouched data: <out>.latest_attempt.meta.json.
        attempt = dict(meta, data_updated=False)
        with _atomic(f"{out_prefix}{ATTEMPT_META_SUFFIX}") as f:
            json.dump(attempt, f, ensure_ascii=False, indent=2)
    proxy_meter.report()

    rc = _finish_code(products, rc, blocked, stop_reason, complete,
                      out_prefix, pages_completed, pages_requested)
    if webhook:
        notify.send(webhook, meta, rc)
    return rc


def _finish_code(products, rc, blocked, stop_reason, complete,
                 out_prefix, pages_completed, pages_requested) -> int:
    """The exit code alone, so finish_run can notify after deciding it."""
    if not products:
        # Nothing gathered at all, and the three reasons are not the same
        # answer. Ordered by how much each proves: a named vendor outranks a
        # transport failure, which outranks "we got the page and it was
        # empty" — the only one of the three that is really EXIT_NO_PRODUCTS.
        if blocked:
            return EXIT_BLOCKED
        # Keyed on `not complete` rather than on FETCH_FAILURE_STOP_REASONS,
        # which this repo introduced and which turned out to be the weaker
        # half of its own fix: a list cannot cover a reason nobody has added
        # to it yet, so a new stop_reason falls silently through to "the
        # category is empty" — the defect this branch exists to prevent.
        # Seven sibling repos had independently keyed on `not complete`, and
        # the family unified on their rule with this repo's exit code.
        if not complete:
            print(f"[!] The pages were never fetched ({stop_reason}) — this "
                  f"is exit {EXIT_FETCH_FAILED}, NOT an empty category "
                  f"(exit {EXIT_NO_PRODUCTS}). Nothing can be concluded about "
                  f"the catalogue from this run.")
            return EXIT_FETCH_FAILED
        return rc
    if not complete:
        print(f"[!] Partial run: stopped after {pages_completed} of "
              f"{pages_requested} page(s) ({stop_reason}). The output holds "
              f"what was gathered, but it is NOT a complete view of the "
              f"category — see {out_prefix}.meta.json.")
        return EXIT_PARTIAL
    return rc
