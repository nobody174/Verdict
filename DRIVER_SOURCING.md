<!--
Verdict
Author:  nobody174 (nobodylearn174@gmail.com)
Repo:    https://github.com/nobody174/Verdict
Patreon: https://www.patreon.com/c/Nobody174
License: All rights reserved © 2026 nobody174
"It's never too late to give up!"
-->

# Vendor-Native Driver Version Sourcing — Phase 2 Design

Owned by: Technical Lead / Architect, with Security review on anything
that becomes a live network fetch (per TEAM.md's Decision Rights —
Architecture proposes, Security signs off before Engineering builds a
live version).

Status: **Design only.** No live scraper ships in this pass — see
"Why no live scraper ships in this pass" below. The scaffold
(`verdict/drivers/vendor_sources.py`) exists so the rest of the driver
pipeline (Comparison Engine, Verdict Logic, UI) can be built and tested
against a real, swappable interface today.

---

## 1. Why vendor-native sourcing, not a driver-catalog aggregator

Prior research on this project (referenced in ARCHITECTURE.md 5)
concluded against using third-party driver-catalog aggregators (the
sites/services that scrape and re-host driver metadata from many
vendors). Reasons that still hold for Phase 2:

- **Provenance.** winget's software manifests are chosen specifically
  because they're hash-pinned and PR-reviewed (ARCHITECTURE.md 4).
  Third-party driver catalogs have no equivalent trust chain — anyone
  can list "latest version: X" with no verification, and historically
  this category of site has been a vector for bundled adware/malware
  in the driver-update-tool space specifically. Recommending a driver
  update sourced from an unverifiable claim would directly violate the
  Trust Model's "no silent confidence" rule the moment that claim turns
  out to be wrong.
- **Vendor pages are the actual source of truth.** NVIDIA, AMD, Intel,
  and ASUS publish their own current-driver-version pages/APIs. A
  vendor-native source is at worst "stale if the vendor hasn't updated
  their own page yet," never "wrong because a third party mis-scraped
  or mis-attributed a version."
- **Consistency with the software Version Source decision.** Phase 1
  chose winget over scraping arbitrary vendor download pages for
  *software* specifically to get a maintained, structured data source.
  Phase 2's "vendor-native over aggregator" choice is the same
  principle applied to drivers, where no equivalent single structured
  registry (like winget) exists across vendors — so each vendor is its
  own smaller integration, not one big aggregator integration.

## 2. Per-vendor page/API landscape (research summary, not yet implemented)

| Vendor | What's actually available | Structured API? | Notes |
|---|---|---|---|
| NVIDIA | NVIDIA App (successor to GeForce Experience) exposes driver metadata; nvidia.com/Download also has a driver-lookup page keyed by GPU model | Undocumented, changes without notice; NVIDIA App's local cache/API is the more stable-looking option but is not a published/versioned public API | Highest-value target — most common consumer dGPU vendor in this project's actual test data (this machine's RTX 3060) |
| AMD | AMD Software: Adrenalin Edition has similar local update-check behavior; amd.com/support has a driver-lookup page keyed by product | Undocumented | Second priority |
| Intel | Intel Driver & Support Assistant (DSA) performs local detection + lookup; intel.com/content has per-product download pages | Undocumented | Third priority — mostly integrated GPU/chipset/wifi on this kind of machine |
| ASUS | Per ARCHITECTURE.md 5, ASUS support pages (motherboard/laptop model driver listings) — no unified API, one page per product/model | None | Relevant for motherboard chipset/peripheral drivers bundled with ASUS hardware; lowest priority, most fragile (product-specific URL structure) |

None of these are stable, documented, versioned public APIs. Every one
of them is either an undocumented local-app protocol or an HTML page
meant for humans, not machines.

## 3. Why no live scraper ships in this pass

Three compounding reasons, together sufficient to defer rather than ship
something half-verified:

1. **Fragility risk is a trust risk here, specifically.** An HTML-scraping
   integration against an undocumented, unversioned vendor page breaks
   silently the moment the vendor redesigns their site — and per the
   Trust Model, a broken scraper that silently returns a stale or wrong
   version is strictly worse than an honest "no version source
   available." A `NoOpDriverVersionSource` that always says "unavailable"
   can never lie; a half-working scraper eventually will, and won't
   announce when.
2. **ToS/access-pattern risk needs Security review before it's built, not
   after.** TEAM.md's Decision Rights are explicit: Security reviews a
   write-path *or any new external-network-access design* at design
   time, before Engineering builds it. Repeatedly polling a vendor's
   consumer-facing web page from every Verdict install is a pattern that
   should be evaluated (rate limits, terms of service, whether NVIDIA
   App's local API is a more appropriate integration point than
   scraping nvidia.com) with the user acting as Security before code
   exists, not retrofitted onto a scraper that's already running.
3. **Nothing downstream needs it yet to be useful.** The driver
   Comparison Engine extension and UI (this roadmap's next two items)
   only need *a* `DriverVersionSource` that conforms to the protocol —
   they don't need it to be the live one. Building the swappable
   interface now and wiring `NoOpDriverVersionSource` in means the rest
   of the pipeline is real, tested, and honest today ("we don't have
   version data for your GPU yet" is a true statement a user can see),
   and a real per-vendor source becomes a drop-in replacement later
   without changing any other module.

## 4. What a real implementation would need (future work, not this pass)

For whichever vendor is prioritized first (NVIDIA, per section 2):

- A specific, named integration point — e.g. "read NVIDIA App's local
  driver-metadata cache file/API" vs. "fetch and parse
  nvidia.com/Download's lookup page for GPU model X" — decided and
  approved by Security before implementation starts, per TEAM.md.
- An explicit rate-limit/caching policy (e.g. check at most once per
  day per device, cached locally) so Verdict is a reasonable network
  citizen regardless of which integration point is chosen.
- A per-vendor adapter implementing `DriverVersionSource`
  (`verdict/drivers/vendor_sources.py`), following the same fail-closed
  contract `NoOpDriverVersionSource` already establishes: any parse
  failure, page-structure change, or network error resolves to
  `available=False`, never a guessed/stale value presented with
  confidence.
- Adversarial tests mirroring `tests/test_winget_source.py`'s style:
  fully mocked network calls, explicit coverage of "the vendor page
  structure changed and nothing matches anymore" failing closed rather
  than crashing or mis-parsing.

## 5. Interface (already scaffolded)

```python
class DriverVersionSource(Protocol):
    def latest_version_for(self, driver: InstalledDriver) -> DriverVersionLookup: ...
```

Mirrors `verdict/sources/version_source.py`'s `VersionSource` shape
intentionally, so the Comparison Engine's driver extension can be
written once against a uniform contract regardless of how many vendor
adapters eventually exist. See `verdict/drivers/vendor_sources.py` for
the protocol and the shipping `NoOpDriverVersionSource` implementation.

---

*Repo: [github.com/nobody174/Verdict](https://github.com/nobody174/Verdict) (private)*
*See also: [ARCHITECTURE.md](./ARCHITECTURE.md) section 5, [TEAM.md](./TEAM.md)*

---

*Built with assistance from __Claude Code__ by Anthropic.*
