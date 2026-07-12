# Leboncoin GPU Search

[![Python](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/)
[![License](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

Outil de recherche automatisée pour cartes graphiques d'occasion sur Leboncoin.fr. Filtre les annonces disponibles en envoi, exclut les pièces défectueuses, et génère des rapports markdown ou envoie par email.

## ✨ Fonctionnalités

- 🔍 **Recherche multi-pages** : Scanne automatiquement les pages de résultats
- 🎯 **Filtrage intelligent** : Ne garde que les GPU correspondant à votre recherche exacte
- 🚚 **Livraison uniquement** : Filtre les annonces "remise en main propre"
- 💰 **Prix ciblé** : Recherche dans une fourchette de prix définie
- 📧 **Alertes email** : Envoie les résultats via Gmail SMTP
- 🌐 **Anti-bot** : Support de Scrapfly API avec pool de clés et failover
- 🕒 **Cron intégrée** : Compatible avec crontab ou Hermes Agent

## 📦 Installation

```bash
# Cloner le repository
git clone https://github.com/votre-compte/leboncoin-gpu-search.git
cd leboncoin-gpu-search

# Installer les dépendances
pip3 install -r requirements.txt
pip3 install -r requirements.txt --break-system-packages  # Sur Ubuntu/Debian récent
```

### Fichier `requirements.txt`

```txt
requests>=2.28.0
python-dotenv>=1.0.0
```

## ⚙️ Configuration

### 1. Clé API Scrapfly (obligatoire pour usage autonome)

Le site Leboncoin utilise DataDome CAPTCHA. Scrapfly contourne ce système.

1. Créez un compte gratuit sur [scrapfly.io](https://scrapfly.io)
2. Obtenez votre clé API (500 crédits gratuits)
3. Copiez `.env.example` vers `.env` :

```bash
cp .env.example .env
nano .env
```

### 2. Configuration `.env`

```env
# Clés API Scrapfly (séparées par des virgules pour le failover)
SCRAPFLY_API_KEY=scp-live-votre_cle1,scp-live-votre_cle2,scp-live-votre_cle3

# Configuration email (optionnel pour les alertes)
EMAIL_USER=nikodindon@gmail.com
EMAIL_PASS=votre_app_password_gmail
EMAIL_TO=nikodindon@gmail.com
```

#### Gmail App Password

Pour l'envoi email, utilisez un **App Password** et non votre mot de passe Gmail :
1. Activez l'authentification à 2 facteurs sur votre compte Google
2. Rendez-vous sur [Mes mots de passe d'application](https://myaccount.google.com/apppasswords)
3. Générez un mot de passe pour "Mail"

## 🚀 Utilisation

### Recherche basique

```bash
python3 leboncoin_search.py "gtx 1070" "40-80"
```

### Options disponibles

| Argument | Description | Exemple |
|----------|-------------|---------|
| `query` | Produit recherché | `"rtx 3070"` |
| `price` | Fourchette de prix | `"150-250"` |
| `-o, --output` | Fichier de sortie (.md) | `-o ~/rapport.md` |
| `--email` | Envoyer par email | `--email` |
| `--browser` | Ouvrir URLs dans Firefox | `--browser` |
| `--delay` | Délai entre ouvertures (sec) | `--delay 5` |
| `-p, --pages` | Nombre de pages à scanner | `-p 5` |
| `--api-key` | Clé API (prioritaire) | `--api-key scp-xxx` |

### Exemples concrets

```bash
# Recherche RTX 3060, 3 pages, sauvegarde
python3 leboncoin_search.py "rtx 3060" "80-150" -p 3 -o ~/rapport_3060.md

# GTX 1070 avec envoi email
python3 leboncoin_search.py "gtx 1070" "40-80" --email

# RTX 3070, ouverture navigateur avec 5s de délai
python3 leboncoin_search.py "rtx 3070" "150-250" --browser --delay 5

# Utiliser une clé spécifique
python3 leboncoin_search.py "rx 6700" "100-200" --api-key scp-live-autre_cle -o ~/rapport.md
```

## 📊 Format du rapport

Le rapport markdown généré :

```markdown
# Rapport Leboncoin - Recherche GPU

**Produit:** rtx 3070
**Prix:** 150-250€
**Date:** 12/07/2026 16:50

**Résultats:** 45 annonces disponibles en envoi
**Prix:** 150-250€ (moy: 180€)

---

- **NVIDIA RTX 3070 Founders Edition** — 150 €
  Paris 75013
  https://www.leboncoin.fr/ad/...

- **MSI RTX 3070 Gaming X** — 180 €
  Lyon 69000
  https://www.leboncoin.fr/ad/...
```

## 🕒 Automatisation avec Cron

### Méthode 1 : Crontab classique

```bash
# Éditer le crontab
crontab -e

# Ajouter pour exécuter à 9h et 18h
0 9,18 * * * cd /home/niko/leboncoin && /usr/bin/python3 leboncoin_search.py "gtx 1070" "40-80" -o ~/rapport.md --email >> /var/log/leboncoin.log 2>&1
```

### Méthode 2 : Hermes Agent (recommandé)

Hermes Agent peut exécuter ce script en tant que cron job avec accès aux outils intégrés :

```python
# Dans Hermes, créer une cron
cronjob(
    action='create',
    prompt="Use web_extract to fetch Leboncoin search for gtx 1070 40-80€, generate markdown report, save to ~/rapport.md",
    schedule="0 9,18 * * *"
)
```

## 🏗️ Architecture

```
leboncoin-gpu-search/
├── leboncoin_search.py    # Script principal CLI
├── .env.example           # Exemple de configuration
├── .env                   # Configuration utilisateur (non versionné)
├── README.md              # Cette documentation
└── requirements.txt       # Dépendances Python
```

## 🔧 Comment ça marche

1. **Construction de l'URL** : `https://www.leboncoin.fr/recherche?text={query}&price={range}&page={n}`
2. **Scraping** : Via Scrapfly API (`asp=true` pour contourner DataDome)
3. **Parsing HTML** : Extraction des balises `<article aria-label="...">` et des prix
4. **Filtrage** : 
   - Modèle exact (gtx/rtx/rx + numéro)
   - Livraison disponible uniquement
   - Pas "pour pièces" ou "cassé"
5. **Rapport** : Tri par prix, format markdown

## 🛡️ Anti-bot

Le site Leboncoin a un système de protection DataDome très agressif. Le script :

- Utilise Scrapfly avec `asp=true` (anti-bot)
- Supporte un pool de clés API avec basculement automatique en cas de rate limit (429)
- Ajoute des délais entre les ouvertures de pages (`--delay`)

## 🐛 Dépannage

### Rate limit Scrapfly (429)

Le script bascule automatiquement sur la clé suivante. Ajoutez plusieurs clés dans `.env` :
```env
SCRAPFLY_API_KEY=key1,key2,key3
```

### Email non envoyé

Vérifiez que :
1. `EMAIL_USER`, `EMAIL_PASS`, `EMAIL_TO` sont définis dans `.env`
2. L'App Password Gmail est correct
3. Le 2FA est activé sur le compte Google

### Aucun résultat trouvé

- Vérifiez la fourchette de prix (ex: `40-80` pas `40-80€`)
- Essayez d'autres modèles: `"rtx 3070"`, `"rx 6700 xt"`

## 📝 Licence

MIT License - Utilisez librement, contribution bienvenue !