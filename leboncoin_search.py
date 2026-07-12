#!/usr/bin/env python3
"""
Leboncoin GPU search tool - CLI version with Scrapfly support, email, and key pool failover.

Usage:
    python3 leboncoin_search.py "gtx 1070" "40-80"
    python3 leboncoin_search.py "rtx 2060" "70-150" -o ~/rapport.md --email --browser

Setup .env (comma-separated keys for failover):
    SCRAPFLY_API_KEY=key1,key2,key3
    EMAIL_USER=nikodindon@gmail.com
    EMAIL_PASS=your_gmail_app_password
    EMAIL_TO=nikodindon@gmail.com
"""

import re
import json
import os
import sys
import argparse
import smtplib
import webbrowser
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Optional, Tuple
from html import unescape

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass


# Parse API key pool from env
def get_api_keys() -> list:
    """Get API key pool from SCRAPFLY_API_KEY (comma-separated for failover)."""
    key_str = os.getenv("SCRAPFLY_API_KEY", "")
    if "," in key_str:
        return [k.strip() for k in key_str.split(",") if k.strip()]
    elif key_str:
        return [key_str]
    return []


def normalize_text(text: str) -> str:
    text = unescape(text)
    text = text.replace('\xa0', ' ')
    text = text.replace('&nbsp;', ' ')
    text = re.sub(r'<[^>]+>', ' ', text)
    text = re.sub(r'\s+', ' ', text)
    return text.strip()


def extract_listings(html: str, price_min: int, price_max: int) -> List[Dict]:
    """Parse Leboncoin content - handles both markdown and raw HTML."""
    listings = []
    seen = set()
    
    has_aria_labels = 'aria-label="' in html
    has_markdown = "**Sponsorisé**" in html
    
    if has_aria_labels:
        articles = re.findall(r'<article[^>]*aria-label="([^"]*)"[^>]*>(.*?)</article>', html, re.DOTALL)
        
        for title, article in articles:
            title = normalize_text(title)
            
            url = None
            um = re.search(r'href="(/ad/[^"]+)"', article)
            if um:
                url = f"https://www.leboncoin.fr{um.group(1)}"
            else:
                um = re.search(r'href="(https://www\.leboncoin\.fr/ad[^"]+)"', article)
                if um:
                    url = um.group(1)
            
            pm = re.search(r'(\d{1,4})(?:&nbsp;)?€', article)
            if not pm:
                continue
            
            price = int(pm.group(1))
            
            location = "Non précisée"
            locm = re.search(r'Située? à ([^<]+)', article)
            if locm:
                location = normalize_text(locm.group(1)).split('.')[0].strip()[:50]
            
            has_ship = "Livraison possible" in article
            is_broken = any(kw in normalize_text(article).lower() for kw in ["pour pièces", "cassé", "défectueux", "hs "])
            
            listings.append({"title": title, "price": price, "location": location, "has_shipping": has_ship, "is_broken": is_broken, "url": url})
    
    elif has_markdown:
        sections = re.split(r'\n\*\*Sponsorisé\*\*|\n\* ', html)
        
        for section in sections[1:]:
            if not section.strip():
                continue
            
            lines = section.strip().split('\n')
            title = normalize_text(lines[0])[:80]
            
            if not title or "Sponsorisé" in title or "Page " in title:
                continue
            
            url = None
            um = re.search(r'(https://www\.leboncoin\.fr/a[^\s"]+)', section)
            if um:
                url = um.group(1)
            
            pm = re.search(r'(\d{1,4})(?:&nbsp;)?€', section)
            if not pm:
                continue
            
            price = int(pm.group(1))
            
            location = "Non précisée"
            locm = re.search(r'Située? à ([^\n]+)', section)
            if locm:
                location = normalize_text(locm.group(1)).split('.')[0].strip()[:50]
            
            has_ship = "Livraison possible" in section
            is_broken = any(kw in normalize_text(section).lower() for kw in ["pour pièces", "cassé", "défectueux", "hs "])
            
            listings.append({"title": title, "price": price, "location": location, "has_shipping": has_ship, "is_broken": is_broken, "url": url})
    
    return listings


def filter_exact_model(listings: List[Dict], query: str) -> List[Dict]:
    """Filter to keep only listings matching the exact model."""
    query_lower = query.lower()
    model_nums = re.findall(r'(10[0-9]{2}|20[0-9]{2}|30[0-9]{2}|40[0-9]{2}|6[0-9]{3}|7[0-9]{3}|9[0-9]{3})', query_lower)
    prefix = ""
    if "gtx" in query_lower:
        prefix = "gtx "
    elif "rtx" in query_lower:
        prefix = "rtx "
    
    if not model_nums:
        return listings
    
    filtered = []
    for item in listings:
        title_lower = item["title"].lower()
        for model in model_nums:
            if model in title_lower:
                if prefix and prefix in title_lower:
                    filtered.append(item)
                    break
                elif not prefix:
                    filtered.append(item)
                    break
    
    return filtered


def fetch_scrapfly(url: str, api_key: str) -> Optional[str]:
    """Fetch URL via Scrapfly API. Returns None on rate limit or error."""
    import requests
    api_endpoint = "https://api.scrapfly.io/scrape"
    params = {"key": api_key, "url": url, "asp": "true", "render_js": "true", "country": "FR"}
    
    try:
        r = requests.get(api_endpoint, params=params, timeout=60)
        if r.status_code == 429:
            return None  # Rate limited
        r.raise_for_status()
        return r.json().get("result", {}).get("content", "")
    except Exception:
        return None


def search_leboncoin(query: str, price_range: str, pages: int = 3, api_key: str = None) -> List[Dict]:
    parts = price_range.split("-")
    p_min = int(parts[0])
    p_max = int(parts[1]) if len(parts) > 1 else 99999
    
    # Get key pool
    api_keys = get_api_keys()
    if api_key:
        api_keys = [api_key]
    
    if not api_keys:
        return []
    
    results = []
    key_idx = 0
    
    for page in range(1, pages + 1):
        url = f"https://www.leboncoin.fr/recherche?text={query.replace(' ', '+')}&price={price_range}&page={page}"
        
        html = None
        
        # Try each key in pool until one works
        while key_idx < len(api_keys):
            html = fetch_scrapfly(url, api_keys[key_idx])
            if html:
                break
            key_idx += 1
        
        if html is None:
            # Try hermes_tools as fallback
            try:
                from hermes_tools import web_extract
                r = web_extract(urls=[url])
                html = r['results'][0]['content']
            except ImportError:
                print("All API keys exhausted and hermes_tools unavailable", file=sys.stderr)
                return results
        
        listings = extract_listings(html, p_min, p_max)
        listings = filter_exact_model(listings, query)
        results.extend(listings)
    
    return results


def generate_report(query: str, price_range: str, listings: List[Dict]) -> str:
    now = datetime.now().strftime("%d/%m/%Y %H:%M")
    lines = ["# Rapport Leboncoin - Recherche GPU", "", f"**Produit:** {query}", f"**Prix:** {price_range}€", f"**Date:** {now}", ""]
    
    valid = [i for i in listings if i["has_shipping"] and not i["is_broken"]]
    
    if valid:
        sorted_items = sorted(valid, key=lambda x: x["price"])
        p_min = sorted_items[0]['price']
        p_max = sorted_items[-1]['price']
        p_avg = int(sum(i['price'] for i in sorted_items) / len(sorted_items))
        
        lines.append(f"**Résultats:** {len(sorted_items)} annonces disponibles en envoi")
        lines.append(f"**Prix:** {p_min}-{p_max}€ (moy: {p_avg}€)")
        lines.append("")
        lines.append("---")
        lines.append("")
        
        for item in sorted_items:
            lines.append(f"- **{item['title']}** — {item['price']} €")
            lines.append(f"  {item['location']}")
            if item.get('url'):
                lines.append(f"  {item['url']}")
            lines.append("")
    else:
        lines.append("Aucune annonce trouvée.")
    
    return "\n".join(lines)


def send_email(report: str, subject: str) -> bool:
    """Send report via Gmail SMTP."""
    user = os.getenv("EMAIL_USER")
    password = os.getenv("EMAIL_PASS")
    recipient = os.getenv("EMAIL_TO")
    
    if not all([user, password, recipient]):
        print("Missing EMAIL_USER, EMAIL_PASS, or EMAIL_TO in .env", file=sys.stderr)
        return False
    
    try:
        msg = MIMEMultipart()
        msg['From'] = user
        msg['To'] = recipient
        msg['Subject'] = subject
        msg.attach(MIMEText(report, 'plain', 'utf-8'))
        
        server = smtplib.SMTP('smtp.gmail.com', 587)
        server.starttls()
        server.login(user, password)
        server.send_message(msg)
        server.quit()
        
        print(f"Email sent to {recipient}", file=sys.stderr)
        return True
    except Exception as e:
        print(f"Email error: {e}", file=sys.stderr)
        return False


def open_browser(listings: List[Dict], delay: float = 3.0):
    """Open all listing URLs in browser with delay to avoid bot detection."""
    import time
    urls = [i['url'] for i in listings if i.get('url')]
    print(f"Opening {len(urls)} URLs in browser...", file=sys.stderr)
    for i, url in enumerate(urls[:10]):
        if i > 0:
            time.sleep(delay)  # Wait between openings
        webbrowser.open(url)


def main():
    parser = argparse.ArgumentParser(description="Recherche Leboncoin GPU")
    parser.add_argument("query", help="Produit (ex: 'gtx 1070')")
    parser.add_argument("price", help="Fourchette (ex: '40-80')")
    parser.add_argument("--pages", "-p", type=int, default=3, help="Pages à scanner")
    parser.add_argument("--output", "-o", help="Fichier de sortie (.md)")
    parser.add_argument("--api-key", help="Clé API Scrapfly")
    parser.add_argument("--email", action="store_true", help="Envoyer par email")
    parser.add_argument("--browser", action="store_true", help="Ouvrir les URLs dans le navigateur")
    parser.add_argument("--delay", type=float, default=3.0, help="Délai (sec) entre ouvertures navigateur")
    
    args = parser.parse_args()
    
    if "-" not in args.price:
        print("Erreur: format 'min-max'", file=sys.stderr)
        sys.exit(1)
    
    if args.api_key:
        api_keys = [args.api_key]
    else:
        api_keys = get_api_keys()
    
    if not api_keys:
        print("Erreur: SCRAPFLY_API_KEY manquant", file=sys.stderr)
        sys.exit(1)
    
    print(f"Recherche {args.query} ({args.price})...", file=sys.stderr)
    
    listings = search_leboncoin(args.query, args.price, pages=args.pages, api_key=args.api_key)
    report = generate_report(args.query, args.price, listings)
    
    if args.output:
        Path(args.output).expanduser().write_text(report)
        print(f"Sauvegardé: {args.output}", file=sys.stderr)
    
    if args.email:
        subject = f"Rapport Leboncoin - {args.query} ({args.price}€)"
        send_email(report, subject)
    
    if args.browser:
        open_browser(listings, delay=args.delay)
    
    if not args.output and not args.email and not args.browser:
        print(report)


if __name__ == "__main__":
    main()