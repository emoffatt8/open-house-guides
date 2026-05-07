# Open House Guides — Project Context

These are single-property, mobile-optimized walkthrough pages that ABODEslc agents hand out or text to buyers at open houses. One HTML file per listing.

**Team:** ABODEslc | **Phone:** (385) 355-1290 | **Website:** abodeslc.com | **Brand color:** `#32143f`

---

## Files

```
Open House Guides/
├── CLAUDE.md                                    ← this file
├── abodeslc-logo-white.png                      ← logo used in footer
├── Profile Pics/                                ← agent headshots (Alex.png, Brian.png, Linda.png, Liz.png, Mikenley.png)
└── YYYY-MM-DD/                                  ← folder per open house weekend
    └── {address}-{city}-YYYY-MM-DD.html
```

---

## How to Build a Walkthrough Guide

Ellen will provide a utahrealestate.com listing URL, the presenting agent(s), and open house date(s). Extract everything from the listing — do not ask for additional details. Omit any section for which no data is available.

### Step 1 — Gather listing data

Scrape or look up from the listing page:
- Full address, city, state, zip
- Neighborhood / subdivision name
- List price
- Beds, baths (e.g. `2.5`), sq ft, year built
- Primary listing photo URL — prefer `1024x768` from `assets.utahrealestate.com`
- MLS number
- Listing agent name and brokerage (for the MLS note at the bottom only)

### Step 2 — Extract all guide data from the listing

Scrape the listing page and use AI extraction to fill every section. Ellen may include extra agent-supplied details in her message — use those too. Do not ask follow-up questions. Generate one HTML file per agent-date pair provided.

### Step 3 — Build the HTML

Use the design system below. Reference `open-house-guide-2143714.html` (in `Open House Guides/2026-03-17/`) as the canonical template — copy its structure exactly. Do not invent new CSS classes or layout patterns.

### Step 4 — Deploy to GitHub

After all guide files are saved, run from the project root:
```
python3 update_manifest.py --push
```
This rebuilds `manifest.json`, generates any missing agent router pages, commits everything, and pushes to GitHub Pages. Guides are live at `abodeslc.github.io/open-house-guides/{agent}` within ~60 seconds.

---

## Design System

### Brand colors (CSS custom properties)

```css
--purple:     #32143f
--purple-mid: #9B6EC8
--purple-lt:  #E098FF
--gold:       #E8A820
--gold-dk:    #7a5200
--gold-lt:    #FFFBF0
--cream:      #F9F6FC
--green:      #2d6b2d
--green-lt:   #f0faf0
--green-bd:   #7bc47b
--amber:      #92400e
--amber-lt:   #fffbeb
--amber-bd:   #f59e0b
--text:       #1a1a1a
--muted:      #666
--border:     #e8e0f0
```

**Font stack:** `'Century Gothic', 'Trebuchet MS', Arial, Helvetica, sans-serif`

**Page background:** `#f0ecf5`

**Max width:** `480px`, centered — set `max-width: 480px; margin: 0 auto;` on `body`. Keeps the layout phone-sized on tablets and desktop.

### Page sections (in order)

1. **Sticky header** — "Open House Guide" (left) | "ABODEslc" (right), purple background
2. **Hero** — listing photo, address, city/MLS line, price in gold. **No neighborhood label** — it's redundant with the city line.
3. **Stats bar** — Beds / Baths / Sq Ft / Built (4-column grid, purple background)
4. **Agent byline** — gold background strip with the presenting agent's circular headshot (40px, gold border, `../Profile Pics/{FirstName}.png`) and "Presented by **[Agent Name]** with ABODEslc". No phone number in the byline.
5. **Home Systems** — one row per system. Age badge sits inline next to the system name (use `.system-name-row` flex wrapper). All age badges use the same neutral style (white background, light border, muted text) — no color coding by age. Use any of the age classes (`age-green`, `age-gold`, `age-amber`) — the CSS makes them all identical. Include **secondary water** as its own row when present (MLS field `Water: Culinary; Secondary`) — note that it's used for irrigation and is a cost saver.
6. **HOA** — monthly amount, amenity chips, rental/STR rules, contact. **Omit entirely if no HOA.**
   - HOA amenity chips must come from the MLS **HOA Amenities field only** — do not pull amenities from the listing remarks or lot facts. Community features mentioned in remarks (trails, parks, gardens) are not necessarily HOA-maintained and should not appear as chips; mention them in the gems section instead.
   - Always include both **rental cap** status and **short-term rental (Airbnb/VRBO)** status as `hoa-rule` lines, even if the answer is "no restriction" or "not permitted." Do not omit either.
7. **Included & Negotiable** — chips in three groups:
   - `chip-incl` (green, ✓) — stays with the home
   - `chip-neg` (amber, ~) — negotiable, ask the agent
   - `chip-excl` (red, ✕) — excluded, does not convey
8. **Renovations & Updates** — list updates with years, OR use the green "newer construction" notice block for new builds. **Omit the section entirely if no renovation data is available** — do not include a placeholder or "ask the agent" block.
9. **More Details** — section header is literally "More Details". Numbered gem items. No intro line. These are things a buyer would **miss on a quick walkthrough** — hidden infrastructure, financial details, included items that aren't obvious, specific measurements or specs that make a feature special. Do NOT include things that are plainly visible on a walkthrough (a garage, a deck, a fenced yard) or location/neighborhood amenities. Good gem sources: hidden infrastructure (central vacuum, wired ethernet/cable, rough-in plumbing), financial details (owned solar, home warranty, HOA amount), included items with detail (water softener, alarm system, smart thermostat compatibility), specific specs that add context (ADU sq ft, garage height, floor-by-floor breakdown), and anything from the listing remarks that explains *why* something matters. Aim for 8–12 items. Quote or paraphrase the listing remarks when they're vivid and accurate.
10. **Footer** (single, combined) — full-width purple block with a **3px gold top border**, containing:
    - ABODEslc logo: `<img src="../abodeslc-logo-white.png">` (relative to the date folder)
    - "Have questions?" heading + "The ABODEslc team can help you take the next step."
    - Gold call button (`tel:3853551290`) + outline website button (`abodeslc.com`)
    - MLS note in small faded text, two lines:
      ```
      MLS #{num} • Listed by {listing agent}, {brokerage}
      All information to be verified by buyer.
      ```
      No copyright or UtahRealEstate.com credit.

**There is only one purple section — the footer. Do not add a separate CTA block above it.**

### Never include

- **Schools** — omit always, regardless of whether the listing has school data
- **Location / nearby amenities** — omit unless Ellen explicitly asks for it
- **Neighborhood label** in the hero overlay

---

## File Naming

```
YYYY-MM-DD/{street-address}-{city}-{AgentFirstName}-YYYY-MM-DD.html
```

Examples:
- `2026-03-22/4072-S-300-E-9-Millcreek-Alex-2026-03-22.html`
- `2026-03-22/2457-E-3225-S-Millcreek-Linda-2026-03-22.html`

- Include the presenting agent's first name before the date — multiple agents may hold open houses at the same listing, each gets their own file
- Use the open house date for both the folder and the filename date
- If no open house date is known, use today's date
- Slugify the address: lowercase, spaces → hyphens, drop punctuation except hyphens
- The date folder is the open house weekend date. Create it if it doesn't exist.
- Never overwrite an existing file — if rebuilding, save with a timestamp suffix: `...-{HHMM}.html`

---

## Rules

- **Cover each feature at most twice — once summarized, once with detail.** A feature like a new roof belongs in Home Systems (summary row) and may appear again as a gem (detailed explanation of why it matters). It should not appear a third time elsewhere. Apply this across all sections: if something is already a chip in Inclusions, don't repeat it as a gem; if it's a reno line item, don't also make it a systems row.
- All information must come from the listing or the agent. Do not fill in guesses.
- Do not add qualifiers like "seller-noted update, buyer to verify", "buyer to verify condition", or any similar hedge language to system descriptions — omit entirely.
- The **byline** shows the ABODEslc presenting agent. The **listing agent** goes only in the MLS note.
- **Omit sections with no data** — don't replace them with placeholders or "ask the agent" blocks. This includes Home Systems — if no system info is available from the listing, skip the section entirely.
- Do not add sections not listed above without asking Ellen first.
- Do not modify any CSS patterns — the layout is intentional and mobile-tuned.
- **Profile pic images and the ABODEslc logo use relative paths** — the site is hosted on GitHub Pages so relative references resolve correctly. Use `../Profile Pics/{FirstName}.png` for headshots and `../abodeslc-logo-white.png` for the footer logo (both relative to the date folder). Do not base64-encode images.
