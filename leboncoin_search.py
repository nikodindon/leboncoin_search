#!/usr/bin/env python3
"""
Leboncoin Search Tool - CLI for finding used products on Leboncoin.fr.

Usage:
    python3 leboncoin_search.py "gtx 1070" "40-80"
    python3 leboncoin_search.py "iphone 13" "200-400" --strict -o ~/rapport.md --email

Setup .env:
    SCRAPFLY_API_KEY=key1,key2,key3  (comma-separated for failover)
    EMAIL_USER=nikodindon@gmail.com
    EMAIL_PASS=your_gmail_app_password
    EMAIL_TO=nikodindon@gmail.com
"""

import re
import os
import sys
import argparse
import smtplib
import webbrowser
import time
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime
from pathlib import Path
from html import unescape

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass


def normalize_text(text: str) -> str:
    text = unescape(text)
    text = text.replace('\xa0', ' ')
    text = text.replace('&nbsp;', ' ')
    text = re.sub(r'<[^>]+>', ' ', text)
    text = re.sub(r'\s+', ' ', text)
    return text.strip()


def extract_listings(html: str, price_min: int, price_max: int) -> list:
    listings = []
    seen = set()
    
    has_aria_labels = 'aria-label="' in html
    has_markdown = "**Sponsorisé**" in html
    
    if has_aria_labels:
        articles = re.findall(r'<article[^>]*aria-label="([^"]*)"[^>]*>(.*?)</article>', html, re.DOTALL)
        for title, article in articles:
            title = normalize_text(title)
            if not title or "Sponsorisé" in title or "Page " in title:
                continue
            
            url = None
            um = re.search(r'href="(/ad/[^"]+)"', article)
            if um:
                url = f"https://www.leboncoin.fr{um.group(1)}"
            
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
            
            key = re.sub(r'[^a-z0-9]', '', title.lower())[:60]
            if key in seen:
                continue
            seen.add(key)
            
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
            
            key = re.sub(r'[^a-z0-9]', '', title.lower())[:60]
            if key in seen:
                continue
            seen.add(key)
            
            listings.append({"title": title, "price": price, "location": location, "has_shipping": has_ship, "is_broken": is_broken, "url": url})
    
    return listings


def filter_exact_model(listings: list, query: str, strict: bool = True) -> list:
    if not strict:
        return listings
    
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


def get_api_keys() -> list:
    key_str = os.getenv("SCRAPFLY_API_KEY", "")
    if "," in key_str:
        return [k.strip() for k in key_str.split(",") if k.strip()]
    elif key_str:
        return [key_str]
    return []


def fetch_scrapfly(url: str, api_key: str) -> str:
    import requests
    api_endpoint = "https://api.scrapfly.io/scrape"
    params = {"key": api_key, "url": url, "asp": "true", "render_js": "true", "country": "FR"}
    r = requests.get(api_endpoint, params=params, timeout=60)
    if r.status_code == 429:
        return None
    r.raise_for_status()
    return r.json().get("result", {}).get("content", "")


def search_leboncoin(query: str, price_range: str, pages: int = 3, api_key: str = None, strict: bool = True) -> list:
    parts = price_range.split("-")
    p_min = int(parts[0])
    p_max = int(parts[1]) if len(parts) > 1 else 99999
    
    api_keys = [api_key] if api_key else get_api_keys()
    if not api_keys:
        return []
    
    results = []
    key_idx = 0
    
    for page in range(1, pages + 1):
        url = f"https://www.leboncoin.fr/recherche?text={query.replace(' ', '+')}&price={price_range}&page={page}"
        
        html = None
        while key_idx < len(api_keys):
            html = fetch_scrapfly(url, api_keys[key_idx])
            if html:
                break
            key_idx += 1
        
        if html is None:
            try:
                from hermes_tools import web_extract
                r = web_extract(urls=[url])
                html = r['results'][0]['content']
            except ImportError:
                print("All API keys exhausted and hermes_tools unavailable", file=sys.stderr)
                return results
        
        listings = extract_listings(html, p_min, p_max)
        listings = filter_exact_model(listings, query, strict=strict)
        results.extend(listings)
    
    return results


def generate_report(query: str, price_range: str, listings: list) -> str:
    now = datetime.now().strftime("%d/%m/%Y %H:%M")
    lines = ["# Rapport Leboncoin - Recherche Produit", "", f"**Produit:** {query}", f"**Prix:** {price_range}€", f"**Date:** {now}", ""]
    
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
    user = os.getenv("EMAIL_USER")
    password = os.getenv("EMAIL_PASS")
    recipient = os.getenv("EMAIL_TO")
    
    if not all([user, password, recipient]):
        print("Missing EMAIL_* variables in .env", file=sys.stderr)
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


def open_browser(listings: list, delay: float = 3.0):
    urls = [i['url'] for i in listings if i.get('url')]
    print(f"Opening {len(urls)} URLs in browser...", file=sys.stderr)
    for i, url in enumerate(urls[:10]):
        if i > 0:
            time.sleep(delay)
        webbrowser.open(url)


def main():
    parser = argparse.ArgumentParser(description="Recherche Leboncoin - produit occasion")
    parser.add_argument("query", help="Produit (ex: 'gtx 1070', 'iphone', 'samsung s21')")
    parser.add_argument("price", help="Fourchette (ex: '40-80')")
    parser.add_argument("--pages", "-p", type=int, default=3, help="Pages à scanner")
    parser.add_argument("--output", "-o", help="Fichier de sortie (.md)")
    parser.add_argument("--strict", action="store_true", help="Filtrage strict (GPU uniquement)")
    parser.add_argument("--api-key", help="Clé API Scrapfly")
    parser.add_argument("--email", action="store_true", help="Envoyer par email")
    parser.add_argument("--browser", action="store_true", help="Ouvrir les URLs dans le navigateur")
    parser.add_argument("--delay", type=float, default=3.0, help="Délai entre ouvertures (sec)")
    
    args = parser.parse_args()
    
    if "-" not in args.price:
        print("Erreur: format 'min-max'", file=sys.stderr)
        sys.exit(1)
    
    api_keys = [args.api_key] if args.api_key else get_api_keys()
    if not api_keys:
        print("Erreur: SCRAPFLY_API_KEY manquant", file=sys.stderr)
        sys.exit(1)
    
    print(f"Recherche {args.query} ({args.price})...", file=sys.stderr)
    
    listings = search_leboncoin(args.query, args.price, pages=args.pages, api_key=args.api_key, strict=args.strict)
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