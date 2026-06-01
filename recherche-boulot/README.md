# job-search-agent

Application locale Python pour automatiser une veille d'offres d'emploi senior en IA, defense, industrie critique et transformation.

## Fonctionnalites MVP

- collecte multi-sources via `lever`, `greenhouse`, `ashby`, `generic_html`, `rss` et parsing d'alertes LinkedIn exportees
- normalisation des offres dans un schema commun
- dedoublonnage par hash de contenu et URL canonique
- prefiltrage par signaux positifs et negatifs
- scoring via l'API OpenAI avec sortie JSON structuree
- stockage SQLite
- generation de rapports Markdown, CSV, HTML
- generation d'une checklist d'acces aux sources

## Installation

```bash
python3.11 -m venv .venv
source .venv/bin/activate
pip install -e .[dev]
cp .env.example .env
```

Configurer ensuite `OPENAI_API_KEY`, `OPENAI_MODEL` et ajuster `config/sources.yml`.

## Commandes

```bash
jobagent init
jobagent fetch
jobagent score
jobagent report
jobagent run
jobagent sources-check
```

## Flux de travail recommande

1. Completer `config/sources.yml` avec les slugs Lever/Greenhouse/Ashby et les URLs publiques autorisees.
2. Ajuster `config/profile.yml`.
3. Lancer `jobagent init`.
4. Lancer `jobagent fetch`.
5. Configurer la cle OpenAI puis lancer `jobagent score`.
6. Generer les rapports avec `jobagent report`.

## Notes de conformite

- ne scrape pas LinkedIn directement
- ne contourne ni login, ni captcha, ni anti-bot
- utilise un `User-Agent` explicite et une frequence basse
- laisse les sources non automatisables dans une checklist manuelle

## Structure

```text
config/
jobagent/
tests/
reports/
```

## Exemple de configuration

`config/sources.yml` contient des exemples pour Mistral, Safran.AI et plusieurs entreprises cibles, avec placeholders pour les sites generiques.

## Tests

```bash
pytest
ruff check .
```
