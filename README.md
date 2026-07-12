# Leboncoin Search Tool

[![Python](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/)
[![License](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

Outil de recherche automatisée pour produits d'occasion sur Leboncoin.fr. Filtre les annonces disponibles en envoi, exclut les pièces défectueuses, et génère des rapports markdown ou envoie par email.

## ✨ Fonctionnalités

- 🔍 **Recherche multi-pages** : Scanne automatiquement les pages de résultats
- 🎯 **Filtrage strict GPU** : `--strict` pour ne garder que les modèles exacts (gtx 1070, rtx 3060, etc.)
- 🚚 **Livraison uniquement** : Filtre les annonces "remise en main propre"
- 💰 **Prix ciblé** : Recherche dans une fourchette de prix définie
- 📧 **Alertes email** : Envoie les résultats via Gmail SMTP
- 🌐 **Anti-bot** : Support de Scrapfly API avec pool de clés et failover
- 🕒 **Cron intégrée** : Compatible avec crontab ou Hermes Agent
- 🌍 **Produit universel** : Cherche n'importe quel produit (GPU, téléphone, etc.)

## 📦 Installation

```bash
git clone https://github.com/nikodindon/leboncoin_search.git
cd leboncoin_search
pip3 install -r requirements.txt
```

## ⚙️ Configuration

### 1. Clé API Scrapfly (obligatoire)

Le site Leboncoin utilise DataDome CAPTCHA. Scrapfly contourne ce système.

1. Créez un compte gratuit sur [Scrapfly.io](https://scrapfly.io)
2. Obtenez votre clé API (500 crédits gratuits)
3. Copiez `.env.example` vers `.env` :

```bash
cp .env.example .env
nano .env
```

### 2. Configuration `.env`

```env
# Clés API Scrapfly (séparées par des virgules pour le failover)
SCRAPFLY_API_KEY=scp-live-votre_cle1,scp-live-votre_cle2

# Configuration email (optionnel)
EMAIL_USER=nikodindon@gmail.com
EMAIL_PASS=votre_app_password_gmail
EMAIL_TO=nikodindon@gmail.com
```

#### Gmail App Password

Pour l'envoi email :
1. Activez l'authentification à 2 facteurs sur votre compte Google
2. Rendez-vous sur [Mes mots de passe d'application](https://myaccount.google.com/apppasswords)
3. Générez un mot de passe pour "Mail"

## 🚀 Utilisation

### Recherche simple

```bash
python3 leboncoin_search.py "gtx 1070" "40-80"
```

### GPU avec filtrage strict

```bash
python3 leboncoin_search.py "rtx 2060" "70-150" --strict
```

### Téléphone/Other products

```bash
python3 leboncoin_search.py "iphone 13" "200-400" -o rapport.md
```

### Options disponibles

| Argument | Description | Défaut |
|----------|-------------|--------|
| `query` | Produit recherché | - |
| `price` | Fourchette prix min-max | - |
| `-o, --output` | Fichier sortie (.md) | stdout |
| `--strict` | Filtrage GPU strict | False |
| `--pages, -p` | Pages à scanner | 3 |
| `--email` | Envoyer par email | - |
| `--browser` | Ouvrir URLs navigateur | - |
| `--delay` | Délai entre ouvertures | 3s |
| `--api-key` | Clé API Scrapfly | .env |

### Exemples

```bash
# GPU simple
python3 leboncoin_search.py "gtx 1070" "40-80" -o ~/rapport.md

# Plusieurs pages avec email
python3 leboncoin_search.py "rtx 3070" "150-250" -p 5 --email

# Ouvrir résultats dans Firefox
python3 leboncoin_search.py "gtx 1070" "40-80" --browser --delay 5

# Téléphone avec tout
python3 leboncoin_search.py "iphone 13" "200-400" -o ~/rapport.md --email --browser
```

## 📊 Format du rapport

```markdown
# Rapport Leboncoin - Recherche Produit

**Produit:** rtx 2060
**Prix:** 70-150€
**Date:** 12/07/2026 16:50

**Résultats:** 45 annonces disponibles en envoi
**Prix:** 90-150€ (moy: 120€)

---

- **NVIDIA RTX 2060** — 90 €
  Paris 75013
  https://www.leboncoin.fr/ad/...

- **MSI RTX 2060 Gaming** — 120 €
  Lyon 69000
  https://www.leboncoin.fr/ad/...
```

## 🕒 Automatisation

### Cron quotidien

```bash
crontab -e

# Exécuter à 9h et 18h
0 9,18 * * * cd /home/niko/leboncoin && python3 leboncoin_search.py "gtx 1070" "40-80" -o ~/rapport.md --email >> /var/log/leboncoin.log 2>&1
```

### Pool de clés API

En cas de rate limit, le script bascule automatiquement sur la clé suivante :

```env
SCRAPFLY_API_KEY=key1,key2,key3,key4
```

## 🛡️ Anti-bot

- `asp=true` : Contour le CAPTCHA DataDome
- Pool de clés : Basculement automatique en cas de rate limit 429
- Délai navigateur : Évite la détection par ouverture massive

## 📝 Licence

MIT License - Utilisez librement !