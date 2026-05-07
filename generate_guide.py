#!/usr/bin/env python3
"""
ABODEslc Open House Guide Generator
Usage: python3 generate_guide.py
"""

import sys
import os
import re
import base64
import subprocess
from datetime import date, datetime
from pathlib import Path

# ─── PATHS ────────────────────────────────────────────────────────────────────

SCRIPT_DIR = Path(__file__).parent
PROFILE_PICS_DIR = SCRIPT_DIR / "Profile Pics"
LOGO_PATH = SCRIPT_DIR / "abodeslc-logo-white.png"
QR_DIR    = SCRIPT_DIR.parent / "One Sheets" / "QR codes"

# ─── AGENTS ───────────────────────────────────────────────────────────────────

AGENTS = {
    "alex":     {"name": "Alex",     "phone": "8018647737", "phone_fmt": "(801) 864-7737", "email": "alexmateus@kw.com"},
    "brian":    {"name": "Brian",    "phone": "6308159754", "phone_fmt": "(630) 815-9754", "email": "b-anderson@kw.com"},
    "linda":    {"name": "Linda",    "phone": None,         "phone_fmt": None,              "email": None},
    "liz":      {"name": "Liz",      "phone": "8018984963", "phone_fmt": "(801) 898-4963", "email": "lizlakecity@kw.com"},
    "mikenley": {"name": "Mikenley", "phone": "8016568208", "phone_fmt": "(801) 656-8208", "email": "mikenleymcq@kw.com"},
}

# ─── TERMINAL COLORS ──────────────────────────────────────────────────────────

BOLD   = "\033[1m"
DIM    = "\033[2m"
PURPLE = "\033[35m"
GOLD   = "\033[33m"
GREEN  = "\033[32m"
RED    = "\033[31m"
RESET  = "\033[0m"

def h(text):   print(f"\n{BOLD}{PURPLE}{text}{RESET}")
def sub(text): print(f"{DIM}{text}{RESET}")
def ok(text):  print(f"{GREEN}✓ {text}{RESET}")
def err(text): print(f"{RED}✗ {text}{RESET}")

class GoBack(Exception):
    pass

def ask(prompt, default=None):
    hint = f" [{default}]" if default else ""
    val = input(f"{GOLD}{prompt}{hint}:{RESET} ").strip()
    if val.lower() == "back":
        raise GoBack()
    return val if val else default

def ask_multi(prompt, hint="one per line, blank line to finish"):
    print(f"{GOLD}{prompt}{RESET} {DIM}({hint}){RESET}")
    lines = []
    while True:
        line = input("  > ").strip()
        if not line:
            break
        lines.append(line)
    return lines

def pick(prompt, options):
    """Numbered menu picker. Returns chosen string."""
    print(f"\n{GOLD}{prompt}{RESET}")
    for i, opt in enumerate(options, 1):
        print(f"  {i}. {opt}")
    while True:
        raw = input(f"{GOLD}Enter number:{RESET} ").strip()
        if raw.isdigit() and 1 <= int(raw) <= len(options):
            return options[int(raw) - 1]
        err("Pick a number from the list.")

# ─── CLIPBOARD + PARSER ───────────────────────────────────────────────────────

# ─── AI FILL ──────────────────────────────────────────────────────────────────

AI_PROMPT = """You are helping fill out an open house guide for a real estate listing.
From the listing text below, extract and return ONLY valid JSON with this exact structure:

{
  "systems": [
    {"name": "Roof", "desc": "material/type if mentioned", "age": "age badge e.g. 'Metal', 'Replaced 2022', 'Newer', '~15 years', or empty string"},
    {"name": "Heating", "desc": "type e.g. 'Forced Air / Gas'", "age": ""},
    {"name": "Cooling", "desc": "type or empty string", "age": ""},
    {"name": "Water Heater", "desc": "type or empty string", "age": "Newer if mentioned"}
  ],
  "hoa": null,
  "inclusions": {
    "stays": ["list items that stay with the home, e.g. Range, Refrigerator"],
    "negotiable": [],
    "excluded": []
  },
  "renovations": [
    {"year": "year or Recent or Upd.", "desc": "what was done"}
  ],
  "gems": [
    {"title": "Short title 2-5 words", "desc": "1-2 sentence detail a buyer would want to know"}
  ]
}

Rules:
- systems: always include all 4 even if info is missing (use empty strings)
- hoa: null if no HOA mentioned, otherwise fill the object with amount/amenities/rental_cap/str_allowed/contact
- inclusions: only list items explicitly mentioned in the listing
- renovations: only list updates explicitly mentioned
- gems: write 8-12 items covering the best features — location, updates, layout, outdoor space, transit, lifestyle, investment potential etc.
- Return ONLY the JSON object, no explanation

Listing text:
"""

def ai_fill_guide(listing_text):
    """Use Claude to extract guide sections from listing text. Returns dict or None."""
    prompt = AI_PROMPT + listing_text

    # Try anthropic SDK
    try:
        import anthropic
        client = anthropic.Anthropic()
        resp = client.messages.create(
            model="claude-haiku-4-5-20251001",
            max_tokens=2000,
            messages=[{"role": "user", "content": prompt}]
        )
        raw = resp.content[0].text.strip()
    except Exception:
        # Fall back to claude CLI
        try:
            result = subprocess.run(
                ["claude", "-p", prompt, "--output-format", "text"],
                capture_output=True, text=True, timeout=60
            )
            raw = result.stdout.strip() if result.returncode == 0 else None
        except Exception:
            raw = None

    if not raw:
        return None

    # Extract JSON from response
    try:
        m = re.search(r'\{.*\}', raw, re.DOTALL)
        if m:
            import json
            return json.loads(m.group(0))
    except Exception:
        pass
    return None


def show_ai_section(title, content_lines):
    """Print AI-suggested content and ask user to accept or skip."""
    h(f"━━ {title} (AI) ━━")
    for line in content_lines:
        print(f"  {line}")
    resp = input(f"\n{GOLD}Accept? (Enter=yes, n=edit manually):{RESET} ").strip().lower()
    return resp != "n"


def read_clipboard():
    result = subprocess.run(["pbpaste"], capture_output=True, text=True)
    return result.stdout.strip()

def parse_listing_text(text):
    """Parse copy-pasted UtahRealEstate.com listing text into a data dict."""
    data = {}
    lines = [l.strip() for l in text.splitlines()]

    # Address: first line that starts with a street number
    for i, line in enumerate(lines):
        if re.match(r'^\d+\s+\S', line) and not re.match(r'^\d+$', line) and len(line) > 5:
            data["address"] = line
            if i + 1 < len(lines):
                nxt = lines[i+1]
                m = re.match(r'^(.+),\s*([A-Z]{2})\s+(\d{5})', nxt)
                if m:
                    data["city"]  = m.group(1).strip()
                    data["state"] = m.group(2)
                    data["zip"]   = m.group(3)
            break

    m = re.search(r'\$([0-9,]+)', text)
    if m: data["price"] = f"${m.group(1)}"

    m = re.search(r'(\d+)\s*\n?\s*Beds?', text, re.IGNORECASE)
    if m: data["beds"] = m.group(1)

    m = re.search(r'([\d.]+)\s*\n?\s*Baths?', text, re.IGNORECASE)
    if m: data["baths"] = m.group(1)

    m = re.search(r'([0-9,]+)\s*\n?\s*Sq\.?\s*Ft\.?', text, re.IGNORECASE)
    if m: data["sqft"] = m.group(1)

    m = re.search(r'MLS#?\s*\n?\s*(\d+)', text, re.IGNORECASE)
    if m: data["mls"] = m.group(1)

    m = re.search(r'YEAR\s+BUILT\s*\n?\s*(\d{4})', text, re.IGNORECASE)
    if m: data["year_built"] = m.group(1)

    # Listing agent: line after "CONTACT AGENT"
    m = re.search(r'CONTACT AGENT\s*\n+\s*(.+)', text, re.IGNORECASE)
    if m: data["listing_agent"] = m.group(1).strip()

    # Brokerage: first non-empty line after "LISTING BROKER"
    m = re.search(r'LISTING BROKER\s*\n+\s*(.+)', text, re.IGNORECASE)
    if m: data["brokerage"] = m.group(1).strip()

    return data

# ─── IMAGE HELPERS ────────────────────────────────────────────────────────────

def encode_image(path):
    path = Path(path)
    if not path.exists():
        return None
    with open(path, "rb") as f:
        return base64.b64encode(f.read()).decode()

def fetch_and_encode_image(url):
    headers = {"User-Agent": "Mozilla/5.0", "Referer": "https://www.utahrealestate.com/"}
    req = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            data = r.read()
        # Reject placeholder (placeholder is ~65KB and returns a generic illustration)
        if len(data) < 80_000:
            return None
        return base64.b64encode(data).decode()
    except Exception:
        return None

# ─── SLUG / FILENAME ──────────────────────────────────────────────────────────

def slugify(s):
    s = s.lower().strip()
    s = re.sub(r'[^\w\s-]', '', s)
    s = re.sub(r'[\s_]+', '-', s)
    return s.strip('-')

def make_filename(address, city, agent_name, oh_date):
    return f"{slugify(address)}-{slugify(city)}-{agent_name}-{oh_date}.html"

# ─── FORMAT HELPERS ───────────────────────────────────────────────────────────

def fmt_price(raw):
    """Ensure price is formatted as $X,XXX,XXX"""
    raw = str(raw).replace('$', '').replace(',', '').strip()
    try:
        return f"${int(float(raw)):,}"
    except Exception:
        return raw

def fmt_phone(digits):
    d = re.sub(r'\D', '', digits)
    if len(d) == 10:
        return f"({d[:3]}) {d[3:6]}-{d[6:]}"
    return digits

# ─── HTML BUILDER ─────────────────────────────────────────────────────────────

def build_html(d):
    # Images
    logo_b64    = encode_image(LOGO_PATH) or ""
    agent_key   = d["agent_key"]
    pic_b64     = encode_image(PROFILE_PICS_DIR / f"{d['agent']['name']}.png") or ""
    hero_b64    = d.get("hero_b64") or ""

    hero_src = f"data:image/jpeg;base64,{hero_b64}" if hero_b64 else ""
    hero_img = f'<img src="{hero_src}" alt="{d["address"]}, {d["city"]}">' if hero_src else ""

    # HOA block
    hoa_html = ""
    if d.get("hoa"):
        hoa = d["hoa"]
        amount = hoa.get("amount", "")
        amenities_html = ""
        if hoa.get("amenities"):
            chips = "".join(f'<div class="hoa-chip">{a}</div>' for a in hoa["amenities"])
            amenities_html = f'<p class="incl-section-label">Covered amenities</p><div class="hoa-amenities">{chips}</div>'

        rental_cap   = hoa.get("rental_cap", "Unknown")
        str_allowed  = hoa.get("str_allowed", "Unknown")
        contact      = hoa.get("contact", "")
        contact_line = f" &bull; {contact}" if contact else ""

        hoa_html = f"""
<!-- ══ HOA ══ -->
<div class="section">
  <div class="section-hd"><span class="section-icon">🏘️</span><h2>HOA</h2></div>
  <div class="section-bd">
    <div class="hoa-cost-row">
      <div class="hoa-amount">{amount}</div>
      <div class="hoa-per">/ month</div>
    </div>
    {amenities_html}
    <p class="hoa-note">
      Rental cap: {rental_cap} &bull; Short-term rentals (Airbnb/VRBO): {str_allowed}{contact_line}
    </p>
  </div>
</div>"""

    # Inclusions block
    incl_html = ""
    if d.get("inclusions"):
        inc  = d["inclusions"]
        stays_chips = "".join(f'<div class="chip-incl">{i}</div>' for i in inc.get("stays", []))
        neg_chips   = "".join(f'<div class="chip-neg">{i}</div>'  for i in inc.get("negotiable", []))
        excl_chips  = "".join(f'<div class="chip-excl">{i}</div>' for i in inc.get("excluded", []))

        stays_section = f'<p class="incl-section-label">Stays with the home</p><div class="incl-list">{stays_chips}</div>' if stays_chips else ""
        neg_section   = f'<div class="divider"></div><p class="incl-section-label">Negotiable — ask the agent</p><div class="incl-list">{neg_chips}</div>' if neg_chips else ""
        excl_section  = f'<div class="divider"></div><p class="incl-section-label">Excluded — does not convey</p><div class="incl-list">{excl_chips}</div>' if excl_chips else ""

        if stays_chips or neg_chips or excl_chips:
            incl_html = f"""
<!-- ══ WHAT'S INCLUDED ══ -->
<div class="section">
  <div class="section-hd"><span class="section-icon">📦</span><h2>Included &amp; Negotiable</h2></div>
  <div class="section-bd">
    {stays_section}{neg_section}{excl_section}
  </div>
</div>"""

    # Systems block
    systems_html = ""
    reno_html    = ""
    if d.get("systems") or d.get("renovations"):
        sys_rows = ""
        if d.get("systems"):
            for sys in d["systems"]:
                badge = f'<span class="system-age">{sys["age"]}</span>' if sys.get("age") else ""
                desc  = f'<div class="system-desc">{sys["desc"]}</div>' if sys.get("desc") else ""
                sys_rows += f"""
      <div class="system-row">
        <div class="system-name-row"><span class="system-name">{sys["name"]}</span>{badge}</div>
        {desc}
      </div>"""
        reno_rows = ""
        if d.get("renovations"):
            for reno in d["renovations"]:
                reno_rows += f'<div class="reno-row"><span class="reno-year">{reno["year"]}</span><span class="reno-desc">{reno["desc"]}</span></div>\n'
        divider = '<div class="divider"></div>' if sys_rows and reno_rows else ""
        systems_html = f"""
<!-- ══ HOME SYSTEMS & UPDATES ══ -->
<div class="section">
  <div class="section-hd"><span class="section-icon">🔧</span><h2>Home Systems &amp; Updates</h2></div>
  <div class="section-bd">
    <div class="system-list">{sys_rows}
    </div>
    {divider}
    <div class="reno-list">{reno_rows}</div>
  </div>
</div>"""

    # Gems block
    gems_html = ""
    if d.get("gems"):
        items = ""
        for i, gem in enumerate(d["gems"], 1):
            title = gem.get("title", "")
            desc  = gem.get("desc", "")
            items += f"""
      <div class="gem-item">
        <div class="gem-num">{i}</div>
        <div><p class="gem-title">{title}</p><p class="gem-desc">{desc}</p></div>
      </div>"""
        gems_html = f"""
<!-- ══ MORE DETAILS ══ -->
<div class="section">
  <div class="section-hd"><span class="section-icon">👀</span><h2>More Details</h2></div>
  <div class="section-bd">
    <div class="gem-list">{items}
    </div>
  </div>
</div>"""

    agent      = d["agent"]
    agent_name = agent["name"]
    phone_raw  = agent["phone"] or ""
    phone_fmt  = agent["phone_fmt"] or fmt_phone(phone_raw)
    email      = agent["email"] or ""

    call_btn    = f'<a class="btn btn-gold" href="tel:{phone_raw}">Call {agent_name} &mdash; {phone_fmt}</a>' if phone_raw else ""
    email_btn   = f'<a class="btn btn-outline" href="mailto:{email}">Email {agent_name} &mdash; {email}</a>' if email else ""

    price_str  = fmt_price(d.get("price", ""))
    beds_str   = str(d.get("beds", ""))
    baths_str  = str(d.get("baths", ""))
    sqft_str   = str(d.get("sqft", ""))
    built_str  = str(d.get("year_built", ""))
    mls_str    = d.get("mls", "")
    address    = d.get("address", "")
    city       = d.get("city", "")
    state      = d.get("state", "UT")
    zip_code   = d.get("zip", "")
    listing_agent = d.get("listing_agent", "")
    brokerage     = d.get("brokerage", "")
    mls_agent_line = f"{listing_agent}, {brokerage}".strip(", ")

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0">
  <title>{address} — Open House | ABODEslc</title>
  <style>
    *, *::before, *::after {{ box-sizing: border-box; }}
    :root {{
      --purple:     #32143f;
      --purple-mid: #9B6EC8;
      --purple-lt:  #E098FF;
      --gold:       #E8A820;
      --gold-dk:    #7a5200;
      --gold-lt:    #FFFBF0;
      --cream:      #F9F6FC;
      --green:      #2d6b2d;
      --green-lt:   #f0faf0;
      --green-bd:   #7bc47b;
      --amber:      #92400e;
      --amber-lt:   #fffbeb;
      --amber-bd:   #f59e0b;
      --text:       #1a1a1a;
      --muted:      #666;
      --border:     #e8e0f0;
    }}
    html {{ scroll-behavior: smooth; }}
    body {{
      font-family: 'Century Gothic', 'Trebuchet MS', Arial, Helvetica, sans-serif;
      background: #f0ecf5;
      margin: 0 auto; padding: 0;
      max-width: 480px;
      color: var(--text);
      font-size: 15px;
      line-height: 1.5;
    }}
    .sticky-header {{
      position: sticky; top: 0; z-index: 100;
      background: var(--purple);
      padding: 11px 16px;
      display: flex; align-items: center; justify-content: space-between;
      box-shadow: 0 2px 14px rgba(0,0,0,0.35);
    }}
    .sticky-header .brand {{ font-size: 10px; font-weight: bold; letter-spacing: 2px; text-transform: uppercase; color: var(--purple-lt); margin: 0; opacity: 0.8; flex-shrink: 0; }}
    .sticky-header .guide-title {{ font-size: 20px; font-weight: bold; letter-spacing: 1px; text-transform: uppercase; color: #fff; margin: 0; line-height: 1; }}
    .hero {{ position: relative; width: 100%; height: 250px; overflow: hidden; background: #c4b5d8; }}
    .hero img {{ width: 100%; height: 100%; object-fit: cover; object-position: center top; display: block; }}
    .hero-overlay {{ position: absolute; bottom: 0; left: 0; right: 0; background: linear-gradient(to top, rgba(50,20,63,0.93) 0%, transparent 100%); padding: 32px 16px 14px; }}
    .hero-address {{ font-size: 22px; font-weight: bold; color: #fff; margin: 0 0 2px; line-height: 1.15; }}
    .hero-city {{ font-size: 13px; color: rgba(255,255,255,0.75); margin: 0 0 8px; }}
    .hero-price {{ font-size: 24px; font-weight: bold; color: var(--gold); margin: 0; line-height: 1; }}
    .stats-bar {{ background: var(--purple); display: grid; grid-template-columns: repeat(4, 1fr); border-top: 1px solid rgba(255,255,255,0.08); }}
    .stat {{ text-align: center; padding: 11px 4px; border-right: 1px solid rgba(255,255,255,0.1); }}
    .stat:last-child {{ border-right: none; }}
    .stat-val {{ display: block; font-size: 19px; font-weight: bold; color: #fff; line-height: 1; }}
    .stat-lbl {{ display: block; font-size: 9px; text-transform: uppercase; letter-spacing: 1px; color: var(--purple-lt); margin-top: 3px; }}
    .byline {{ background: var(--gold-lt); border-bottom: 2px solid var(--gold); padding: 12px 16px; display: flex; align-items: center; gap: 10px; }}
    .byline-photo {{ width: 40px; height: 40px; border-radius: 50%; object-fit: cover; flex-shrink: 0; border: 2px solid var(--gold); }}
    .byline-text {{ font-size: 13px; color: var(--gold-dk); line-height: 1.35; }}
    .byline-text strong {{ color: var(--purple); }}
    .section {{ margin: 10px 12px 0; background: #fff; border-radius: 12px; overflow: hidden; box-shadow: 0 1px 5px rgba(50,20,63,0.08); }}
    .section-hd {{ background: var(--cream); padding: 11px 16px; border-bottom: 1px solid var(--border); display: flex; align-items: center; gap: 8px; }}
    .section-hd h2 {{ margin: 0; font-size: 11px; font-weight: bold; text-transform: uppercase; letter-spacing: 1.5px; color: var(--purple); }}
    .section-icon {{ font-size: 15px; line-height: 1; }}
    .section-bd {{ padding: 14px 16px; }}
    .system-list {{ display: flex; flex-direction: column; gap: 0; }}
    .system-row {{ padding: 10px 0; border-bottom: 1px solid var(--border); font-size: 13px; }}
    .system-row:first-child {{ padding-top: 0; }}
    .system-row:last-child {{ border-bottom: none; padding-bottom: 0; }}
    .system-name-row {{ display: flex; align-items: center; gap: 8px; }}
    .system-name {{ font-weight: bold; color: var(--text); }}
    .system-desc {{ color: var(--muted); font-size: 12px; margin-top: 2px; }}
    .system-age {{ display: inline-block; font-size: 11px; font-weight: bold; padding: 2px 9px; border-radius: 20px; background: #fff; border: 1px solid #ddd; color: var(--muted); }}
    .hoa-cost-row {{ display: flex; align-items: baseline; gap: 8px; margin-bottom: 12px; }}
    .hoa-amount {{ font-size: 28px; font-weight: bold; color: var(--purple); line-height: 1; }}
    .hoa-per {{ font-size: 13px; color: var(--muted); }}
    .hoa-amenities {{ display: flex; flex-wrap: wrap; gap: 7px; }}
    .hoa-chip {{ background: var(--cream); border: 1px solid var(--border); color: var(--purple); font-size: 12px; font-weight: bold; padding: 5px 12px; border-radius: 20px; }}
    .hoa-note {{ margin: 12px 0 0; font-size: 12px; color: var(--muted); line-height: 1.5; }}
    .incl-section-label {{ font-size: 10px; font-weight: bold; text-transform: uppercase; letter-spacing: 1px; color: var(--muted); margin: 0 0 8px; }}
    .incl-list {{ display: flex; flex-wrap: wrap; gap: 7px; margin-bottom: 16px; }}
    .incl-list:last-child {{ margin-bottom: 0; }}
    .chip-incl {{ display: flex; align-items: center; gap: 5px; background: var(--green-lt); border: 1px solid var(--green-bd); color: var(--green); font-size: 12px; font-weight: bold; padding: 5px 11px; border-radius: 20px; }}
    .chip-incl::before {{ content: '✓'; }}
    .chip-neg {{ display: flex; align-items: center; gap: 5px; background: var(--amber-lt); border: 1px solid var(--amber-bd); color: var(--amber); font-size: 12px; font-weight: bold; padding: 5px 11px; border-radius: 20px; }}
    .chip-neg::before {{ content: '~'; font-weight: bold; }}
    .chip-excl {{ display: flex; align-items: center; gap: 5px; background: #fef2f2; border: 1px solid #fca5a5; color: #b91c1c; font-size: 12px; font-weight: bold; padding: 5px 11px; border-radius: 20px; }}
    .chip-excl::before {{ content: '✕'; }}
    .divider {{ height: 1px; background: var(--border); margin: 12px 0; }}
    .reno-list {{ display: flex; flex-direction: column; gap: 0; }}
    .reno-row {{ padding: 10px 0; border-bottom: 1px solid var(--border); font-size: 13px; }}
    .reno-row:first-child {{ padding-top: 0; }}
    .reno-row:last-child {{ border-bottom: none; padding-bottom: 0; }}
    .reno-year {{ font-size: 13px; font-weight: bold; color: var(--text); display: block; }}
    .reno-desc {{ color: var(--muted); font-size: 13px; margin-top: 2px; display: block; line-height: 1.4; }}
    .gem-list {{ display: flex; flex-direction: column; gap: 0; }}
    .gem-item {{ display: flex; gap: 12px; align-items: flex-start; padding: 12px 0; border-bottom: 1px solid var(--border); }}
    .gem-item:first-child {{ padding-top: 0; }}
    .gem-item:last-child {{ border-bottom: none; padding-bottom: 0; }}
    .gem-num {{ width: 24px; height: 24px; border-radius: 50%; background: var(--purple); color: #fff; font-size: 12px; font-weight: bold; display: flex; align-items: center; justify-content: center; flex-shrink: 0; margin-top: 1px; }}
    .gem-title {{ font-size: 13px; font-weight: bold; color: var(--purple); margin: 0 0 2px; }}
    .gem-desc {{ font-size: 13px; color: var(--text); margin: 0; line-height: 1.45; }}
    .footer {{ background: var(--purple); border-top: 3px solid var(--gold); padding: 28px 16px 48px; text-align: center; margin-top: 20px; }}
    .footer-logo {{ height: 36px; margin-bottom: 16px; }}
    .cta-buttons {{ display: flex; flex-direction: column; gap: 10px; margin-top: 16px; }}
    .btn {{ display: block; padding: 14px; border-radius: 8px; font-size: 15px; font-weight: bold; text-decoration: none; text-align: center; letter-spacing: 0.3px; }}
    .btn-gold {{ background: var(--gold); color: var(--purple); }}
    .btn-outline {{ background: transparent; border: 2px solid rgba(255,255,255,0.35); color: #fff; }}
  </style>
</head>
<body>

<!-- ══ STICKY HEADER ══ -->
<div class="sticky-header">
  <p class="guide-title">Open House Guide</p>
  <p class="brand">ABODEslc</p>
</div>

<!-- ══ HERO ══ -->
<div class="hero">
  {hero_img}
  <div class="hero-overlay">
    <p class="hero-address">{address}</p>
    <p class="hero-city">{city}, {state} {zip_code} &bull; MLS #{mls_str}</p>
    <p class="hero-price">{price_str}</p>
  </div>
</div>

<!-- ══ STATS BAR ══ -->
<div class="stats-bar">
  <div class="stat"><span class="stat-val">{beds_str}</span><span class="stat-lbl">Beds</span></div>
  <div class="stat"><span class="stat-val">{baths_str}</span><span class="stat-lbl">Baths</span></div>
  <div class="stat"><span class="stat-val">{sqft_str}</span><span class="stat-lbl">Sq Ft</span></div>
  <div class="stat"><span class="stat-val">{built_str}</span><span class="stat-lbl">Built</span></div>
</div>

<!-- ══ AGENT BYLINE ══ -->
<div class="byline">
  <img class="byline-photo" src="data:image/png;base64,{pic_b64}" alt="{agent_name}">
  <div class="byline-text">Presented by <strong>{agent_name}</strong> with ABODEslc</div>
</div>

{hoa_html}
{systems_html}
{incl_html}
{gems_html}

<!-- ══ FOOTER ══ -->
<div class="footer">
  <img class="footer-logo" src="data:image/png;base64,{logo_b64}" alt="ABODEslc">
  <h3 style="margin: 0 0 5px; font-size: 17px; color: #fff; font-weight: bold;">Have questions?</h3>
  <p style="margin: 0; font-size: 13px; color: var(--purple-lt);">The ABODEslc team can help you take the next step.</p>
  <div class="cta-buttons">
    {call_btn}
    {email_btn}
  </div>
  <p style="margin: 20px 0 0; font-size: 10px; color: rgba(255,255,255,0.35); line-height: 1.5;">
    MLS #{mls_str} &bull; Listed by {mls_agent_line}<br>
    All information to be verified by buyer.
  </p>
</div>

</body>
</html>"""

# ─── INTERACTIVE PROMPTS ──────────────────────────────────────────────────────

def prompt_all(data, ai_data=None):
    """Walk through all required fields interactively."""

    h("━━ LISTING BASICS ━━")
    sub("Fill in anything missing or hit Enter to keep the scraped value.\n")

    def clean(val):
        """Don't pre-fill with a URL or obviously bad scrape value."""
        if val and (str(val).startswith("http") or len(str(val)) > 80):
            return None
        return val

    basic_fields = [
        ("address",      "Street address",        None),
        ("city",         "City",                  None),
        ("state",        "State",                 "UT"),
        ("zip",          "Zip",                   None),
        ("price",        "List price",            None),
        ("beds",         "Beds",                  None),
        ("baths",        "Baths",                 None),
        ("sqft",         "Sq ft",                 None),
        ("year_built",   "Year built",            None),
        ("mls",          "MLS #",                 None),
        ("listing_agent","Listing agent name",    None),
        ("brokerage",    "Listing agent brokerage",None),
    ]

    i = 0
    while i < len(basic_fields):
        key, label, fallback = basic_fields[i]
        default = clean(data.get(key)) or fallback
        try:
            data[key] = ask(label, default)
            i += 1
        except GoBack:
            if i > 0:
                i -= 1
                sub(f"↩ Going back to: {basic_fields[i][1]}")
            else:
                sub("Already at the first field.")

    h("━━ OPEN HOUSE ━━")
    agent_choice = pick("Presenting agent", [a["name"] for a in AGENTS.values()])
    agent_key = agent_choice.lower()
    agent = dict(AGENTS[agent_key])

    if not agent["phone"]:
        raw = ask(f"  Phone for {agent['name']} (10 digits)")
        agent["phone"] = re.sub(r'\D', '', raw)
        agent["phone_fmt"] = fmt_phone(raw)
    if not agent["email"]:
        agent["email"] = ask(f"  Email for {agent['name']}")

    data["agent_key"] = agent_key
    data["agent"]     = agent

    default_date = date.today().strftime("%Y-%m-%d")
    oh_date = ask("Open house date (YYYY-MM-DD)", default_date)
    try:
        datetime.strptime(oh_date, "%Y-%m-%d")
    except ValueError:
        err("Date format invalid, using today.")
        oh_date = default_date
    data["oh_date"] = oh_date
    data["oh_time"] = ask("Open house time (e.g. 4:00–6:00 PM)", "10:00 AM–12:00 PM")

    h("━━ HERO PHOTO ━━")
    sub("Provide a local file path, or press Enter to skip.")
    photo_path = ask("Photo path")
    if photo_path:
        photo_path = photo_path.strip("'\"")
        b64 = encode_image(photo_path)
        if b64:
            ok("Photo loaded.")
            data["hero_b64"] = b64
        else:
            err(f"Could not load image at: {photo_path}")
    else:
        sub("No photo — hero will show the purple background.")

    # ── HOME SYSTEMS ──
    ai_sys = ai_data.get("systems") if ai_data else None
    if ai_sys:
        lines = [f"{s['name']}: {s['desc']} {('/ ' + s['age']) if s.get('age') else ''}".strip() for s in ai_sys]
        if show_ai_section("HOME SYSTEMS", lines):
            data["systems"] = ai_sys
        else:
            ai_sys = None
    if not ai_sys:
        h("━━ HOME SYSTEMS ━━")
        sub("Enter each system. Leave name blank to stop.\n")
        systems = []
        system_names = ["Roof", "Heating", "Cooling", "Water Heater"]
        print(f"{DIM}Common systems: {', '.join(system_names)} — or type your own{RESET}")
        for default_name in system_names:
            print(f"\n  System: {BOLD}{default_name}{RESET}")
            desc = ask(f"  Description (type/model)", "")
            age  = ask(f"  Age badge (e.g. 'Replaced 2023', 'Newer', '~15 years')", "")
            if desc or age:
                systems.append({"name": default_name, "desc": desc, "age": age})
        while True:
            extra_name = ask("\n  Add another system? (name, or Enter to skip)", "")
            if not extra_name:
                break
            desc = ask(f"  Description", "")
            age  = ask(f"  Age badge", "")
            systems.append({"name": extra_name, "desc": desc, "age": age})
        data["systems"] = systems if systems else None

    # ── HOA ──
    ai_hoa = ai_data.get("hoa") if ai_data else None
    if ai_hoa:
        lines = [f"Amount: {ai_hoa.get('amount','')}",
                 f"Amenities: {', '.join(ai_hoa.get('amenities', [])) or 'none listed'}",
                 f"Rental cap: {ai_hoa.get('rental_cap','')}",
                 f"STR: {ai_hoa.get('str_allowed','')}"]
        if show_ai_section("HOA", lines):
            data["hoa"] = ai_hoa
        else:
            ai_hoa = None
    if ai_hoa is None:
        h("━━ HOA ━━")
        has_hoa = ask("Is there an HOA? (y/n)", "n").lower().startswith("y")
        if has_hoa:
            hoa = {}
            hoa["amount"]      = ask("  Monthly amount (e.g. $150)")
            amenities_raw      = ask("  Amenities (comma-separated, from MLS HOA field only)", "")
            hoa["amenities"]   = [a.strip() for a in amenities_raw.split(",") if a.strip()]
            hoa["rental_cap"]  = ask("  Rental cap", "No restriction")
            hoa["str_allowed"] = ask("  Short-term rentals allowed?", "Not permitted")
            hoa["contact"]     = ask("  Contact email/phone", "")
            data["hoa"] = hoa
        else:
            data["hoa"] = None

    # ── INCLUSIONS ──
    ai_incl = ai_data.get("inclusions") if ai_data else None
    if ai_incl and any(ai_incl.values()):
        lines = ([f"Stays: {', '.join(ai_incl['stays'])}"     ] if ai_incl.get("stays")      else []) + \
                ([f"Negotiable: {', '.join(ai_incl['negotiable'])}"] if ai_incl.get("negotiable") else []) + \
                ([f"Excluded: {', '.join(ai_incl['excluded'])}"  ] if ai_incl.get("excluded")    else [])
        if show_ai_section("INCLUSIONS", lines):
            data["inclusions"] = ai_incl
        else:
            ai_incl = None
    if not ai_incl:
        h("━━ INCLUSIONS ━━")
        sub("Chips will be color-coded: green (stays), amber (negotiable), red (excluded).\n")
        stays      = ask_multi("Stays with the home")
        negotiable = ask_multi("Negotiable — ask the agent")
        excluded   = ask_multi("Excluded — does not convey")
        if stays or negotiable or excluded:
            data["inclusions"] = {"stays": stays, "negotiable": negotiable, "excluded": excluded}
        else:
            data["inclusions"] = None

    # ── RENOVATIONS ──
    ai_reno = ai_data.get("renovations") if ai_data else None
    if ai_reno:
        lines = [f"{r['year']}: {r['desc']}" for r in ai_reno]
        if show_ai_section("RENOVATIONS & UPDATES", lines):
            data["renovations"] = ai_reno
        else:
            ai_reno = None
    if not ai_reno:
        h("━━ RENOVATIONS & UPDATES ━━")
        sub("Format: year then description. Leave year blank to stop.\n")
        renovations = []
        while True:
            year = ask("  Label (year or room name, e.g. '2023', 'Kitchen', 'Recent' — blank to stop)", "")
            if not year:
                break
            desc = ask("  Description")
            if desc:
                renovations.append({"year": year, "desc": desc})
        data["renovations"] = renovations if renovations else None

    # ── GEMS ──
    ai_gems = ai_data.get("gems") if ai_data else None
    if ai_gems:
        lines = [f"{g['title']}: {g['desc']}" for g in ai_gems]
        if show_ai_section("MORE DETAILS (GEMS)", lines):
            data["gems"] = ai_gems
        else:
            ai_gems = None
    if not ai_gems:
        h("━━ MORE DETAILS (GEMS) ━━")
        sub("Title + description for each gem. Leave title blank to stop. Aim for 8–12 items.\n")
        gems = []
        i = 1
        while True:
            title = ask(f"  Gem {i} title (blank to stop)", "")
            if not title:
                break
            desc = ask(f"  Gem {i} description")
            gems.append({"title": title, "desc": desc})
            i += 1
        data["gems"] = gems if gems else None

    return data

# ─── SAVE ─────────────────────────────────────────────────────────────────────

def save_guide(html_content, data):
    oh_date    = data["oh_date"]
    address    = data.get("address", "listing")
    city       = data.get("city", "")
    agent_name = data["agent"]["name"]

    folder = SCRIPT_DIR / oh_date
    folder.mkdir(exist_ok=True)

    filename = make_filename(address, city, agent_name, oh_date)
    output_path = folder / filename

    # Never overwrite — add timestamp suffix
    if output_path.exists():
        ts = datetime.now().strftime("%H%M")
        output_path = folder / (output_path.stem + f"-{ts}.html")

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html_content)

    return output_path

# ─── TEASER FLYER ────────────────────────────────────────────────────────────

MONTH_NAMES = ["January","February","March","April","May","June","July","August","September","October","November","December"]
DAY_NAMES   = ["Monday","Tuesday","Wednesday","Thursday","Friday","Saturday","Sunday"]

def _ordinal(n):
    n = int(n)
    sfx = {1:"st",2:"nd",3:"rd"}.get(n%10 if n%100 not in (11,12,13) else 0,"th")
    return f"{n}{sfx}"

def _date_display(date_str):
    dt = datetime.strptime(date_str, "%Y-%m-%d")
    return f"{DAY_NAMES[dt.weekday()]}, {MONTH_NAMES[dt.month-1]} {_ordinal(dt.day)}"

def _esc(s):
    return str(s).replace("&","&amp;").replace("<","&lt;").replace(">","&gt;")

def build_teaser_html(data):
    agent_key  = data.get("agent_key", "alex")
    agent      = data.get("agent", AGENTS.get(agent_key, {}))
    address    = data.get("address", "")
    city       = data.get("city", "")
    state      = data.get("state", "UT")
    zip_code   = data.get("zip", "")
    mls_str    = data.get("mls", "")
    price_str  = fmt_price(data.get("price", ""))
    beds_str   = str(data.get("beds", ""))
    baths_str  = str(data.get("baths", ""))
    sqft_str   = str(data.get("sqft", ""))
    built_str  = str(data.get("year_built", ""))
    agent_name = agent.get("name", "")
    phone_raw  = agent.get("phone") or ""
    phone_fmt  = agent.get("phone_fmt") or fmt_phone(phone_raw)
    email      = agent.get("email") or ""
    oh_time    = data.get("oh_time", "")
    oh_date    = data.get("oh_date", "")

    # Images
    hero_b64  = data.get("hero_b64", "")
    hero_src  = f"data:image/jpeg;base64,{hero_b64}" if hero_b64 else ""
    hero_img  = f'<img src="{hero_src}" alt="{address}">' if hero_src else ""

    pic_b64   = encode_image(PROFILE_PICS_DIR / f"{agent_name}.png") or ""
    pic_src   = f"data:image/png;base64,{pic_b64}" if pic_b64 else ""
    pic_img   = f'<img class="byline-photo" src="{pic_src}" alt="{agent_name}">' if pic_src else ""

    logo_b64  = encode_image(LOGO_PATH) or ""
    logo_src  = f"data:image/png;base64,{logo_b64}" if logo_b64 else ""

    qr_path   = QR_DIR / f"sign-in-form-{agent_key}-QR-code.png"
    qr_b64    = encode_image(qr_path) or ""
    qr_src    = f"data:image/png;base64,{qr_b64}" if qr_b64 else ""

    # Build the sections that will be visible (same HTML as guide)
    systems_html = ""
    if data.get("systems") or data.get("renovations"):
        sys_rows = ""
        for s in (data.get("systems") or []):
            badge = f'<span class="system-age">{s["age"]}</span>' if s.get("age") else ""
            desc  = f'<div class="system-desc">{s["desc"]}</div>' if s.get("desc") else ""
            sys_rows += f'<div class="system-row"><div class="system-name-row"><span class="system-name">{s["name"]}</span>{badge}</div>{desc}</div>'
        reno_rows = "".join(f'<div class="reno-row"><span class="reno-year">{r["year"]}</span><span class="reno-desc">{r["desc"]}</span></div>' for r in (data.get("renovations") or []))
        divider = '<div class="divider"></div>' if sys_rows and reno_rows else ""
        systems_html = f'''<div class="section">
  <div class="section-hd"><span class="section-icon">🔧</span><h2>Home Systems &amp; Updates</h2></div>
  <div class="section-bd"><div class="system-list">{sys_rows}</div>{divider}<div class="reno-list">{reno_rows}</div></div>
</div>'''

    incl_html = ""
    if data.get("inclusions"):
        inc = data["inclusions"]
        stays_chips = "".join(f'<div class="chip-incl">{i}</div>' for i in inc.get("stays", []))
        neg_chips   = "".join(f'<div class="chip-neg">{i}</div>'  for i in inc.get("negotiable", []))
        excl_chips  = "".join(f'<div class="chip-excl">{i}</div>' for i in inc.get("excluded", []))
        stays_s = f'<p class="incl-section-label">Stays with the home</p><div class="incl-list">{stays_chips}</div>' if stays_chips else ""
        neg_s   = f'<div class="divider"></div><p class="incl-section-label">Negotiable</p><div class="incl-list">{neg_chips}</div>' if neg_chips else ""
        excl_s  = f'<div class="divider"></div><p class="incl-section-label">Excluded</p><div class="incl-list">{excl_chips}</div>' if excl_chips else ""
        if stays_chips or neg_chips or excl_chips:
            incl_html = f'''<div class="section">
  <div class="section-hd"><span class="section-icon">📦</span><h2>Included &amp; Negotiable</h2></div>
  <div class="section-bd">{stays_s}{neg_s}{excl_s}</div>
</div>'''

    gems_html = ""
    if data.get("gems"):
        items = "".join(
            f'<div class="gem-item"><div class="gem-num">{i}</div><div><p class="gem-title">{g["title"]}</p><p class="gem-desc">{g["desc"]}</p></div></div>'
            for i, g in enumerate(data["gems"], 1)
        )
        gems_html = f'''<div class="section">
  <div class="section-hd"><span class="section-icon">👀</span><h2>About This Home</h2></div>
  <div class="section-bd"><div class="gem-list">{items}</div></div>
</div>'''

    date_line = oh_date
    try:
        dt = datetime.strptime(oh_date, "%Y-%m-%d")
        months = ["January","February","March","April","May","June","July","August","September","October","November","December"]
        days   = ["Monday","Tuesday","Wednesday","Thursday","Friday","Saturday","Sunday"]
        n = dt.day
        sfx = {1:"st",2:"nd",3:"rd"}.get(n%10 if n%100 not in (11,12,13) else 0,"th")
        date_line = f"{days[dt.weekday()]}, {months[dt.month-1]} {n}{sfx}"
    except Exception:
        pass

    what_inside = []
    if data.get("systems"):    what_inside.append("Home systems & ages")
    if data.get("inclusions"): what_inside.append("What stays (& what doesn't)")
    if data.get("renovations"): what_inside.append("Renovations & updates")
    if data.get("gems"):       what_inside.append("Full property details")
    inside_html = "".join(f'<li>{w}</li>' for w in what_inside)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>Open House Guide — {address} | ABODEslc</title>
  <style>
    @page {{ size: 8.5in 11in; margin: 0.5in; }}
    *, *::before, *::after {{ box-sizing: border-box; }}
    :root {{
      --purple: #32143f; --purple-mid: #9B6EC8; --purple-lt: #E098FF;
      --gold: #E8A820; --gold-dk: #7a5200; --gold-lt: #FFFBF0;
      --cream: #F9F6FC; --green: #2d6b2d; --green-lt: #f0faf0; --green-bd: #7bc47b;
      --amber: #92400e; --amber-lt: #fffbeb; --amber-bd: #f59e0b;
      --text: #1a1a1a; --muted: #666; --border: #e8e0f0;
    }}
    body {{
      font-family: 'Century Gothic', 'Trebuchet MS', Arial, Helvetica, sans-serif;
      background: #fff; margin: 0; padding: 0;
      -webkit-print-color-adjust: exact; print-color-adjust: exact;
    }}
    @media screen {{
      html {{ background: #e0d8eb; }}
      body {{ max-width: 8.5in; margin: 0 auto; padding: 0.5in; box-shadow: 0 4px 30px rgba(0,0,0,0.18); }}
      .page {{ height: 10in; }}
    }}
    .page {{ display: flex; flex-direction: column; width: 100%; overflow: hidden; }}

    /* ── GUIDE PREVIEW (looks like the mobile site) ── */
    .guide-preview {{
      flex: 1; min-height: 0;
      position: relative;
      overflow: hidden;
      background: #f0ecf5;
      border-radius: 10px;
    }}
    .guide-content {{ /* scrollable inner content, we just let it overflow */ }}

    /* exact guide styles */
    .sticky-header {{
      background: var(--purple); padding: 11px 16px;
      display: flex; align-items: center; justify-content: space-between;
    }}
    .sticky-header .brand {{ font-size: 10px; font-weight: bold; letter-spacing: 2px; text-transform: uppercase; color: var(--purple-lt); margin: 0; opacity: 0.8; }}
    .sticky-header .guide-title {{ font-size: 20px; font-weight: bold; letter-spacing: 1px; text-transform: uppercase; color: #fff; margin: 0; line-height: 1; }}
    .hero {{ position: relative; width: 100%; height: 290px; overflow: hidden; background: #c4b5d8; }}
    .hero img {{ width: 100%; height: 100%; object-fit: cover; object-position: center center; display: block; }}
    .hero-overlay {{ position: absolute; bottom: 0; left: 0; right: 0; background: linear-gradient(to top, rgba(50,20,63,0.93) 0%, transparent 100%); padding: 28px 16px 12px; }}
    .hero-address {{ font-size: 20px; font-weight: bold; color: #fff; margin: 0 0 2px; line-height: 1.15; }}
    .hero-city {{ font-size: 12px; color: rgba(255,255,255,0.75); margin: 0 0 6px; }}
    .hero-price {{ font-size: 22px; font-weight: bold; color: var(--gold); margin: 0; }}
    .stats-bar {{ background: var(--purple); display: grid; grid-template-columns: repeat(4,1fr); border-top: 1px solid rgba(255,255,255,0.08); }}
    .stat {{ text-align: center; padding: 9px 4px; border-right: 1px solid rgba(255,255,255,0.1); }}
    .stat:last-child {{ border-right: none; }}
    .stat-val {{ display: block; font-size: 17px; font-weight: bold; color: #fff; line-height: 1; }}
    .stat-lbl {{ display: block; font-size: 8px; text-transform: uppercase; letter-spacing: 1px; color: var(--purple-lt); margin-top: 3px; }}
    .byline {{ background: var(--gold-lt); border-bottom: 2px solid var(--gold); padding: 10px 16px; display: flex; align-items: center; gap: 10px; }}
    .byline-photo {{ width: 36px; height: 36px; border-radius: 50%; object-fit: cover; flex-shrink: 0; border: 2px solid var(--gold); }}
    .byline-text {{ font-size: 12px; color: var(--gold-dk); line-height: 1.35; }}
    .byline-text strong {{ color: var(--purple); }}
    .section {{ margin: 8px 10px 0; background: #fff; border-radius: 10px; overflow: hidden; box-shadow: 0 1px 5px rgba(50,20,63,0.08); }}
    .two-col {{ display: grid; grid-template-columns: 1fr 1fr; gap: 0 10px; margin: 8px 10px 0; }}
    .two-col .section {{ margin: 0; }}
    .section-hd {{ background: var(--cream); padding: 9px 14px; border-bottom: 1px solid var(--border); display: flex; align-items: center; gap: 8px; }}
    .section-hd h2 {{ margin: 0; font-size: 10px; font-weight: bold; text-transform: uppercase; letter-spacing: 1.5px; color: var(--purple); }}
    .section-icon {{ font-size: 13px; line-height: 1; }}
    .section-bd {{ padding: 12px 14px; }}
    .system-list {{ display: flex; flex-direction: column; }}
    .system-row {{ padding: 8px 0; border-bottom: 1px solid var(--border); font-size: 12px; }}
    .system-row:first-child {{ padding-top: 0; }}
    .system-row:last-child {{ border-bottom: none; padding-bottom: 0; }}
    .system-name-row {{ display: flex; align-items: center; gap: 8px; }}
    .system-name {{ font-weight: bold; color: var(--text); }}
    .system-desc {{ color: var(--muted); font-size: 11px; margin-top: 2px; }}
    .system-age {{ font-size: 10px; font-weight: bold; padding: 2px 8px; border-radius: 20px; background: #fff; border: 1px solid #ddd; color: var(--muted); }}
    .incl-section-label {{ font-size: 9px; font-weight: bold; text-transform: uppercase; letter-spacing: 1px; color: var(--muted); margin: 0 0 6px; }}
    .incl-list {{ display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 12px; }}
    .two-col .section {{ min-height: 100%; }}
    .incl-list:last-child {{ margin-bottom: 0; }}
    .chip-incl {{ display: flex; align-items: center; gap: 4px; background: var(--green-lt); border: 1px solid var(--green-bd); color: var(--green); font-size: 11px; font-weight: bold; padding: 4px 10px; border-radius: 20px; }}
    .chip-incl::before {{ content: '✓'; }}
    .chip-neg {{ display: flex; align-items: center; gap: 4px; background: var(--amber-lt); border: 1px solid var(--amber-bd); color: var(--amber); font-size: 11px; font-weight: bold; padding: 4px 10px; border-radius: 20px; }}
    .chip-neg::before {{ content: '~'; font-weight: bold; }}
    .chip-excl {{ display: flex; align-items: center; gap: 4px; background: #fef2f2; border: 1px solid #fca5a5; color: #b91c1c; font-size: 11px; font-weight: bold; padding: 4px 10px; border-radius: 20px; }}
    .chip-excl::before {{ content: '✕'; }}
    .divider {{ height: 1px; background: var(--border); margin: 10px 0; }}
    .reno-list {{ display: flex; flex-direction: column; }}
    .reno-row {{ display: flex; align-items: baseline; gap: 10px; padding: 7px 0; border-bottom: 1px solid var(--border); font-size: 12px; }}
    .reno-row:first-child {{ padding-top: 0; }}
    .reno-row:last-child {{ border-bottom: none; padding-bottom: 0; }}
    .reno-year {{ font-size: 11px; font-weight: bold; color: var(--purple); flex-shrink: 0; width: 38px; }}
    .reno-desc {{ color: var(--text); line-height: 1.4; }}
    .gem-list {{ display: flex; flex-direction: column; }}
    .gem-item {{ display: flex; gap: 10px; align-items: flex-start; padding: 10px 0; border-bottom: 1px solid var(--border); }}
    .gem-item:first-child {{ padding-top: 0; }}
    .gem-item:last-child {{ border-bottom: none; padding-bottom: 0; }}
    .gem-num {{ width: 22px; height: 22px; border-radius: 50%; background: var(--purple); color: #fff; font-size: 11px; font-weight: bold; display: flex; align-items: center; justify-content: center; flex-shrink: 0; margin-top: 1px; }}
    .gem-title {{ font-size: 12px; font-weight: bold; color: var(--purple); margin: 0 0 2px; }}
    .gem-desc {{ font-size: 12px; color: var(--text); margin: 0; line-height: 1.4; }}

    /* ── FADE + GATE OVERLAY ── */
    .fade-mask {{
      position: absolute; bottom: 0; left: 0; right: 0; height: 3.2in;
      background: linear-gradient(to top,
        rgba(50,20,63,1) 0%,
        rgba(50,20,63,0.96) 25%,
        rgba(50,20,63,0.7) 50%,
        rgba(50,20,63,0.25) 72%,
        rgba(50,20,63,0.05) 88%,
        transparent 100%);
      pointer-events: none;
    }}
    .gate {{
      position: absolute; bottom: 0.22in; left: 50%; transform: translateX(-50%);
      width: 90%; text-align: center;
      display: flex; flex-direction: column; align-items: center; gap: 8px;
    }}
    .gate-label {{
      font-size: 11px; font-weight: bold; text-transform: uppercase;
      letter-spacing: 1.5px; color: var(--gold); margin: 0;
    }}
    .gate-qr {{ width: 100px; height: 100px; display: block; }}
    .gate-cta {{
      font-size: 14px; font-weight: bold; color: #fff; margin: 0; line-height: 1.4;
    }}
    .gate-sub {{
      font-size: 10px; color: rgba(255,255,255,0.65); margin: 0; line-height: 1.5;
    }}
    .gate-inside {{
      list-style: none; margin: 0; padding: 0;
      display: flex; flex-direction: column; align-items: center; gap: 4px;
    }}
    .gate-inside li {{
      font-size: 10px; color: rgba(255,255,255,0.85);
    }}
    .gate-inside li::before {{ content: "✓  "; color: var(--gold); font-weight: bold; }}

    /* ── PRINT FOOTER ── */
    .print-footer {{
      flex-shrink: 0;
      background: var(--purple); margin-top: 8px;
      padding: 9px 0.3in 12px;
      display: flex; align-items: center; justify-content: center; gap: 14px;
      border-radius: 8px;
    }}
    .footer-logo {{ height: 38px; width: auto; display: block; }}
    .footer-divider {{ width: 1px; height: 20px; background: rgba(255,255,255,0.2); }}
    .footer-text {{ font-size: 8px; color: rgba(255,255,255,0.5); line-height: 1.6; }}

    @media print {{
      body {{ background: #fff; padding: 0; }}
      .page {{ position: fixed; inset: 0; }}
    }}
  </style>
</head>
<body>
<div class="page">

  <div class="guide-preview">
    <div class="guide-content">

      <div class="sticky-header">
        <p class="guide-title">Open House Guide</p>
        <p class="brand">ABODEslc</p>
      </div>

      <div class="hero">
        {hero_img}
        <div class="hero-overlay">
          <p class="hero-address">{address}</p>
          <p class="hero-city">{city}, {state} {zip_code} &bull; MLS #{mls_str}</p>
          <p class="hero-price">{price_str}</p>
        </div>
      </div>

      <div class="stats-bar">
        <div class="stat"><span class="stat-val">{beds_str}</span><span class="stat-lbl">Beds</span></div>
        <div class="stat"><span class="stat-val">{baths_str}</span><span class="stat-lbl">Baths</span></div>
        <div class="stat"><span class="stat-val">{sqft_str}</span><span class="stat-lbl">Sq Ft</span></div>
        <div class="stat"><span class="stat-val">{built_str}</span><span class="stat-lbl">Built</span></div>
      </div>

      <div class="byline">
        {pic_img}
        <div class="byline-text">Presented by <strong>{agent_name}</strong> with ABODEslc &bull; {date_line} {oh_time}</div>
      </div>

      <div class="two-col">{systems_html}{incl_html}</div>
      {gems_html}

    </div><!-- end .guide-content -->

    <div class="fade-mask"></div>

    <div class="gate">
      {'<img class="gate-qr" src="' + qr_src + '" alt="QR Code">' if qr_src else ''}
      <p class="gate-label">Get the full open house guide</p>
      <p class="gate-cta">Scan &amp; enter your name + number</p>
      <ul class="gate-inside">{inside_html}</ul>
      <p class="gate-sub">Instant access &bull; No app required</p>
    </div>

  </div><!-- end .guide-preview -->

  <div class="print-footer">
    {'<img class="footer-logo" src="' + logo_src + '" alt="ABODEslc">' if logo_src else ''}
    <div class="footer-divider"></div>
    <p class="footer-text">
      ABODEslc &bull; Keller Williams Salt Lake City &bull; 435 E 900 S, Salt Lake City, UT 84111<br>
      Information deemed reliable but not guaranteed. Subject to errors, omissions, and prior sale.
    </p>
  </div>

</div>
</body>
</html>"""

def build_teaser_halfsheet_html(data):
    """Two-up half-sheet: two 8.5×5.5 panels stacked on one 8.5×11 page (hamburger style)."""
    agent_key  = data.get("agent_key", "alex")
    agent      = data.get("agent", AGENTS.get(agent_key, {}))
    address    = data.get("address", "")
    city       = data.get("city", "")
    state      = data.get("state", "UT")
    zip_code   = data.get("zip", "")
    mls_str    = data.get("mls", "")
    price_str  = fmt_price(data.get("price", ""))
    beds_str   = str(data.get("beds", ""))
    baths_str  = str(data.get("baths", ""))
    sqft_str   = str(data.get("sqft", ""))
    built_str  = str(data.get("year_built", ""))
    agent_name = agent.get("name", "")
    phone_raw  = agent.get("phone") or ""
    phone_fmt  = agent.get("phone_fmt") or fmt_phone(phone_raw)
    email      = agent.get("email") or ""
    oh_time    = data.get("oh_time", "")
    oh_date    = data.get("oh_date", "")

    hero_b64  = data.get("hero_b64", "")
    hero_src  = f"data:image/jpeg;base64,{hero_b64}" if hero_b64 else ""
    hero_img  = f'<img src="{hero_src}" alt="{address}">' if hero_src else ""

    pic_b64   = encode_image(PROFILE_PICS_DIR / f"{agent_name}.png") or ""
    pic_src   = f"data:image/png;base64,{pic_b64}" if pic_b64 else ""
    pic_img   = f'<img class="byline-photo" src="{pic_src}" alt="{agent_name}">' if pic_src else ""

    logo_b64  = encode_image(LOGO_PATH) or ""
    logo_src  = f"data:image/png;base64,{logo_b64}" if logo_b64 else ""

    qr_path   = QR_DIR / f"sign-in-form-{agent_key}-QR-code.png"
    qr_b64    = encode_image(qr_path) or ""
    qr_src    = f"data:image/png;base64,{qr_b64}" if qr_b64 else ""

    # Sections HTML — systems + renovations combined, then inclusions
    systems_html = ""
    if data.get("systems") or data.get("renovations"):
        sys_rows = ""
        for s in (data.get("systems") or []):
            badge = f'<span class="system-age">{s["age"]}</span>' if s.get("age") else ""
            desc  = f'<div class="system-desc">{s["desc"]}</div>' if s.get("desc") else ""
            sys_rows += f'<div class="system-row"><div class="system-name-row"><span class="system-name">{s["name"]}</span>{badge}</div>{desc}</div>'
        reno_rows = "".join(f'<div class="reno-row"><span class="reno-year">{r["year"]}</span><span class="reno-desc">{r["desc"]}</span></div>' for r in (data.get("renovations") or []))
        divider = '<div class="divider"></div>' if sys_rows and reno_rows else ""
        systems_html = f'''<div class="section">
  <div class="section-hd"><span class="section-icon">🔧</span><h2>Home Systems &amp; Updates</h2></div>
  <div class="section-bd"><div class="system-list">{sys_rows}</div>{divider}<div class="reno-list">{reno_rows}</div></div>
</div>'''

    incl_html = ""
    if data.get("inclusions"):
        inc = data["inclusions"]
        stays_chips = "".join(f'<div class="chip-incl">{i}</div>' for i in inc.get("stays", []))
        neg_chips   = "".join(f'<div class="chip-neg">{i}</div>'  for i in inc.get("negotiable", []))
        excl_chips  = "".join(f'<div class="chip-excl">{i}</div>' for i in inc.get("excluded", []))
        stays_s = f'<p class="incl-section-label">Stays with the home</p><div class="incl-list">{stays_chips}</div>' if stays_chips else ""
        neg_s   = f'<div class="divider"></div><p class="incl-section-label">Negotiable</p><div class="incl-list">{neg_chips}</div>' if neg_chips else ""
        excl_s  = f'<div class="divider"></div><p class="incl-section-label">Excluded</p><div class="incl-list">{excl_chips}</div>' if excl_chips else ""
        if stays_chips or neg_chips or excl_chips:
            incl_html = f'''<div class="section">
  <div class="section-hd"><span class="section-icon">📦</span><h2>Included &amp; Negotiable</h2></div>
  <div class="section-bd">{stays_s}{neg_s}{excl_s}</div>
</div>'''

    gems_html = ""
    if data.get("gems"):
        items = "".join(
            f'<div class="gem-item"><div class="gem-num">{i}</div><div><p class="gem-title">{g["title"]}</p><p class="gem-desc">{g["desc"]}</p></div></div>'
            for i, g in enumerate(data["gems"], 1)
        )
        gems_html = f'''<div class="section">
  <div class="section-hd"><span class="section-icon">👀</span><h2>About This Home</h2></div>
  <div class="section-bd"><div class="gem-list">{items}</div></div>
</div>'''

    date_line = oh_date
    try:
        dt = datetime.strptime(oh_date, "%Y-%m-%d")
        months = ["January","February","March","April","May","June","July","August","September","October","November","December"]
        days   = ["Monday","Tuesday","Wednesday","Thursday","Friday","Saturday","Sunday"]
        n = dt.day
        sfx = {1:"st",2:"nd",3:"rd"}.get(n%10 if n%100 not in (11,12,13) else 0,"th")
        date_line = f"{days[dt.weekday()]}, {months[dt.month-1]} {n}{sfx}"
    except Exception:
        pass

    what_inside = []
    if data.get("systems"):     what_inside.append("Home systems &amp; ages")
    if data.get("inclusions"):  what_inside.append("What stays (&#38; what doesn&#39;t)")
    if data.get("renovations"): what_inside.append("Renovations &amp; updates")
    if data.get("gems"):        what_inside.append("Full property details")
    inside_html = "".join(f'<li>{w}</li>' for w in what_inside)

    panel = f"""
      <div class="sticky-header">
        <p class="guide-title">Open House Guide</p>
        <p class="brand">ABODEslc</p>
      </div>
      <div class="hero">
        {hero_img}
        <div class="hero-overlay">
          <p class="hero-address">{address}</p>
          <p class="hero-city">{city}, {state} {zip_code} &bull; MLS #{mls_str}</p>
          <p class="hero-price">{price_str}</p>
        </div>
      </div>
      <div class="stats-bar">
        <div class="stat"><span class="stat-val">{beds_str}</span><span class="stat-lbl">Beds</span></div>
        <div class="stat"><span class="stat-val">{baths_str}</span><span class="stat-lbl">Baths</span></div>
        <div class="stat"><span class="stat-val">{sqft_str}</span><span class="stat-lbl">Sq Ft</span></div>
        <div class="stat"><span class="stat-val">{built_str}</span><span class="stat-lbl">Built</span></div>
      </div>
      <div class="byline">
        {pic_img}
        <div class="byline-text">Presented by <strong>{agent_name}</strong> with ABODEslc &bull; {date_line} {oh_time}</div>
      </div>
      {systems_html}
      {incl_html}
      {gems_html}
      <div class="fade-mask"></div>
      <div class="gate">
        {'<img class="gate-qr" src="' + qr_src + '" alt="QR Code">' if qr_src else ''}
        <p class="gate-label">Get the full open house guide</p>
        <p class="gate-cta">Scan &amp; enter your name + number</p>
        <ul class="gate-inside">{inside_html}</ul>
        <p class="gate-sub">Instant access &bull; No app required</p>
      </div>"""

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>Open House Guide — {address} | ABODEslc (Half-Sheet)</title>
  <style>
    @page {{ size: 11in 8.5in landscape; margin: 0; }}
    *, *::before, *::after {{ box-sizing: border-box; }}
    :root {{
      --purple: #32143f; --purple-mid: #9B6EC8; --purple-lt: #E098FF;
      --gold: #E8A820; --gold-dk: #7a5200; --gold-lt: #FFFBF0;
      --cream: #F9F6FC; --green: #2d6b2d; --green-lt: #f0faf0; --green-bd: #7bc47b;
      --amber: #92400e; --amber-lt: #fffbeb; --amber-bd: #f59e0b;
      --text: #1a1a1a; --muted: #666; --border: #e8e0f0;
    }}
    html, body {{
      margin: 0; padding: 0; width: 11in; height: 8.5in;
      font-family: 'Century Gothic', 'Trebuchet MS', Arial, Helvetica, sans-serif;
      background: #fff;
      -webkit-print-color-adjust: exact; print-color-adjust: exact;
    }}
    /* ── LANDSCAPE TWO-UP LAYOUT ── */
    .sheet {{
      display: flex; flex-direction: row;
      width: 11in; height: 8.5in;
    }}
    .panel {{
      width: 5.5in; height: 8.5in;
      overflow: hidden;
      position: relative;
      background: #f0ecf5;
      flex-shrink: 0;
    }}
    .cut-line {{
      width: 0; height: 8.5in; flex-shrink: 0;
      border-left: 1.5px dashed #bbb;
    }}
    @media screen {{
      html {{ background: #ddd; }}
      body {{ margin: 0 auto; box-shadow: 0 4px 30px rgba(0,0,0,0.2); }}
    }}

    /* ── GUIDE CONTENT ── */
    .sticky-header {{
      background: var(--purple); padding: 9px 16px;
      display: flex; align-items: center; justify-content: space-between;
    }}
    .sticky-header .brand {{ font-size: 9px; font-weight: bold; letter-spacing: 2px; text-transform: uppercase; color: var(--purple-lt); margin: 0; opacity: 0.8; }}
    .sticky-header .guide-title {{ font-size: 20px; font-weight: bold; letter-spacing: 1px; text-transform: uppercase; color: #fff; margin: 0; line-height: 1; }}
    .hero {{ position: relative; width: 100%; height: 210px; overflow: hidden; background: #c4b5d8; }}
    .hero img {{ width: 100%; height: 100%; object-fit: cover; object-position: center center; display: block; }}
    .hero-overlay {{ position: absolute; bottom: 0; left: 0; right: 0; background: linear-gradient(to top, rgba(50,20,63,0.93) 0%, transparent 100%); padding: 24px 16px 10px; }}
    .hero-address {{ font-size: 18px; font-weight: bold; color: #fff; margin: 0 0 2px; line-height: 1.15; }}
    .hero-city {{ font-size: 11px; color: rgba(255,255,255,0.75); margin: 0 0 4px; }}
    .hero-price {{ font-size: 21px; font-weight: bold; color: var(--gold); margin: 0; }}
    .stats-bar {{ background: var(--purple); display: grid; grid-template-columns: repeat(4,1fr); border-top: 1px solid rgba(255,255,255,0.08); }}
    .stat {{ text-align: center; padding: 8px 4px; border-right: 1px solid rgba(255,255,255,0.1); }}
    .stat:last-child {{ border-right: none; }}
    .stat-val {{ display: block; font-size: 16px; font-weight: bold; color: #fff; line-height: 1; }}
    .stat-lbl {{ display: block; font-size: 8px; text-transform: uppercase; letter-spacing: 1px; color: var(--purple-lt); margin-top: 3px; }}
    .byline {{ background: var(--gold-lt); border-bottom: 2px solid var(--gold); padding: 8px 16px; display: flex; align-items: center; gap: 10px; }}
    .byline-photo {{ width: 32px; height: 32px; border-radius: 50%; object-fit: cover; flex-shrink: 0; border: 2px solid var(--gold); }}
    .byline-text {{ font-size: 11px; color: var(--gold-dk); line-height: 1.35; }}
    .byline-text strong {{ color: var(--purple); }}
    .section {{ margin: 7px 10px 0; background: #fff; border-radius: 8px; overflow: hidden; box-shadow: 0 1px 4px rgba(50,20,63,0.08); }}
    .section-hd {{ background: var(--cream); padding: 8px 12px; border-bottom: 1px solid var(--border); display: flex; align-items: center; gap: 7px; }}
    .section-hd h2 {{ margin: 0; font-size: 9px; font-weight: bold; text-transform: uppercase; letter-spacing: 1.5px; color: var(--purple); }}
    .section-icon {{ font-size: 12px; line-height: 1; }}
    .section-bd {{ padding: 10px 12px; }}
    .system-list {{ display: flex; flex-direction: column; }}
    .system-row {{ padding: 6px 0; border-bottom: 1px solid var(--border); font-size: 11px; }}
    .system-row:first-child {{ padding-top: 0; }}
    .system-row:last-child {{ border-bottom: none; padding-bottom: 0; }}
    .system-name-row {{ display: flex; align-items: center; gap: 7px; }}
    .system-name {{ font-weight: bold; color: var(--text); }}
    .system-desc {{ color: var(--muted); font-size: 10px; margin-top: 2px; }}
    .system-age {{ font-size: 9px; font-weight: bold; padding: 2px 7px; border-radius: 20px; background: #fff; border: 1px solid #ddd; color: var(--muted); }}
    .incl-section-label {{ font-size: 9px; font-weight: bold; text-transform: uppercase; letter-spacing: 1px; color: var(--muted); margin: 0 0 5px; }}
    .incl-list {{ display: flex; flex-wrap: wrap; gap: 5px; margin-bottom: 10px; }}
    .incl-list:last-child {{ margin-bottom: 0; }}
    .chip-incl {{ display: flex; align-items: center; gap: 4px; background: var(--green-lt); border: 1px solid var(--green-bd); color: var(--green); font-size: 10px; font-weight: bold; padding: 3px 8px; border-radius: 20px; }}
    .chip-incl::before {{ content: '✓'; }}
    .chip-neg {{ display: flex; align-items: center; gap: 4px; background: var(--amber-lt); border: 1px solid var(--amber-bd); color: var(--amber); font-size: 10px; font-weight: bold; padding: 3px 8px; border-radius: 20px; }}
    .chip-neg::before {{ content: '~'; font-weight: bold; }}
    .chip-excl {{ display: flex; align-items: center; gap: 4px; background: #fef2f2; border: 1px solid #fca5a5; color: #b91c1c; font-size: 10px; font-weight: bold; padding: 3px 8px; border-radius: 20px; }}
    .chip-excl::before {{ content: '✕'; }}
    .divider {{ height: 1px; background: var(--border); margin: 8px 0; }}
    .reno-list {{ display: flex; flex-direction: column; }}
    .reno-row {{ display: flex; align-items: baseline; gap: 10px; padding: 6px 0; border-bottom: 1px solid var(--border); font-size: 11px; }}
    .reno-row:first-child {{ padding-top: 0; }}
    .reno-row:last-child {{ border-bottom: none; padding-bottom: 0; }}
    .reno-year {{ font-size: 10px; font-weight: bold; color: var(--purple); flex-shrink: 0; width: 36px; }}
    .reno-desc {{ color: var(--text); line-height: 1.4; }}
    .gem-list {{ display: flex; flex-direction: column; }}
    .gem-item {{ display: flex; gap: 10px; align-items: flex-start; padding: 9px 0; border-bottom: 1px solid var(--border); }}
    .gem-item:first-child {{ padding-top: 0; }}
    .gem-item:last-child {{ border-bottom: none; padding-bottom: 0; }}
    .gem-num {{ width: 20px; height: 20px; border-radius: 50%; background: var(--purple); color: #fff; font-size: 10px; font-weight: bold; display: flex; align-items: center; justify-content: center; flex-shrink: 0; margin-top: 1px; }}
    .gem-title {{ font-size: 11px; font-weight: bold; color: var(--purple); margin: 0 0 2px; }}
    .gem-desc {{ font-size: 11px; color: var(--text); margin: 0; line-height: 1.4; }}

    /* ── FADE + GATE ── */
    .fade-mask {{
      position: absolute; bottom: 0; left: 0; right: 0; height: 3.2in;
      background: linear-gradient(to top,
        rgba(50,20,63,1) 0%,
        rgba(50,20,63,0.96) 25%,
        rgba(50,20,63,0.7) 50%,
        rgba(50,20,63,0.25) 72%,
        rgba(50,20,63,0.05) 88%,
        transparent 100%);
      pointer-events: none;
    }}
    .gate {{
      position: absolute; bottom: 0.22in; left: 50%; transform: translateX(-50%);
      width: 70%; text-align: center;
      display: flex; flex-direction: column; align-items: center; gap: 6px;
    }}
    .gate-qr {{ width: 88px; height: 88px; display: block; }}
    .gate-label {{
      font-size: 10px; font-weight: bold; text-transform: uppercase;
      letter-spacing: 1.5px; color: var(--gold); margin: 0;
    }}
    .gate-cta {{
      font-size: 13px; font-weight: bold; color: #fff; margin: 0; line-height: 1.4;
    }}
    .gate-inside {{
      list-style: none; margin: 0; padding: 0;
      display: flex; flex-direction: column; align-items: center; gap: 3px;
    }}
    .gate-inside li {{ font-size: 9px; color: rgba(255,255,255,0.85); }}
    .gate-inside li::before {{ content: "✓  "; color: var(--gold); font-weight: bold; }}
    .gate-sub {{ font-size: 9px; color: rgba(255,255,255,0.5); margin: 0; }}

    @media print {{
      .sheet {{ position: fixed; inset: 0; }}
    }}
  </style>
</head>
<body>
<div class="sheet">
  <div class="panel">
    {panel}
  </div>
  <div class="cut-line"></div>
  <div class="panel">
    {panel}
  </div>
</div>
</body>
</html>"""


def save_teaser(html_content, data):
    oh_date    = data["oh_date"]
    address    = data.get("address", "listing")
    city       = data.get("city", "")
    agent_name = data["agent"]["name"]

    folder = SCRIPT_DIR / oh_date
    folder.mkdir(exist_ok=True)

    filename = make_filename(address, city, agent_name, oh_date).replace(".html", "-teaser.html")
    output_path = folder / filename

    if output_path.exists():
        ts = datetime.now().strftime("%H%M")
        output_path = folder / (output_path.stem + f"-{ts}.html")

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html_content)

    return output_path


def save_teaser_halfsheet(html_content, data):
    oh_date    = data["oh_date"]
    address    = data.get("address", "listing")
    city       = data.get("city", "")
    agent_name = data["agent"]["name"]

    folder = SCRIPT_DIR / oh_date
    folder.mkdir(exist_ok=True)

    filename = make_filename(address, city, agent_name, oh_date).replace(".html", "-teaser-halfsheet.html")
    output_path = folder / filename

    if output_path.exists():
        ts = datetime.now().strftime("%H%M")
        output_path = folder / (output_path.stem + f"-{ts}.html")

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html_content)

    return output_path


# ─── MAIN ─────────────────────────────────────────────────────────────────────

def main():
    print(f"\n{BOLD}{PURPLE}ABODEslc Open House Guide Generator{RESET}")
    print(f"{DIM}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━{RESET}\n")

    # Read listing from clipboard
    print(f"{DIM}Go to the listing on UtahRealEstate.com, press Cmd+A then Cmd+C,")
    print(f"then come back here and press Enter.{RESET}\n")
    input(f"{GOLD}Press Enter when listing text is copied:{RESET} ")
    listing_text = read_clipboard()
    if listing_text:
        preview = listing_text[:80].replace("\n", " ")
        ok(f"Got {len(listing_text)} characters — {preview}...")
        data = parse_listing_text(listing_text)
        print(f"\n{DIM}Asking AI to fill guide sections...{RESET}")
        ai_data = ai_fill_guide(listing_text)
        if ai_data:
            ok("AI filled systems, inclusions, renovations, and gems — review each below.")
        else:
            sub("AI fill unavailable — you'll enter sections manually.")
    else:
        err("Clipboard was empty.")
        data = {}
        ai_data = None

    # Interactive fill-in
    data = prompt_all(data, ai_data=ai_data)

    # Build HTML
    h("━━ GENERATING ━━")
    html = build_html(data)

    # Save guide
    output_path = save_guide(html, data)
    ok(f"Guide saved: {output_path}")

    # Build + save half-sheet two-up teaser
    halfsheet_html = build_teaser_halfsheet_html(data)
    halfsheet_path = save_teaser_halfsheet(halfsheet_html, data)
    ok(f"Half-sheet saved: {halfsheet_path}")

    # Open both in default browser
    subprocess.run(["open", str(output_path)])
    subprocess.run(["open", str(halfsheet_path)])
    print(f"\n{DIM}Print teaser: Cmd+P → Margins: None, Scale: 100%, Background graphics: On{RESET}\n")

    # Update manifest and push to GitHub
    ok("Updating manifest and pushing to GitHub...")
    subprocess.run(
        [sys.executable, str(SCRIPT_DIR / "update_manifest.py"), "--push"],
        cwd=str(SCRIPT_DIR),
    )

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print(f"\n\n{DIM}Cancelled.{RESET}\n")
        sys.exit(0)
