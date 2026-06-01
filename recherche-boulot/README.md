# job-search-agent

Application locale Python pour automatiser une veille d'offres d'emploi senior en IA, defense, industrie critique et transformation.

## Fonctionnalites MVP

- collecte multi-sources via `lever`, `greenhouse`, `ashby`, `smartrecruiters`, `teamtailor`, `recruitee`, `generic_html`, `rss`, `thales_sitemap`, `mbda_careers` et parsing d'alertes email
- normalisation des offres dans un schema commun
- dedoublonnage par hash de contenu et URL canonique
- prefiltrage par signaux positifs et negatifs
- scoring via l'API OpenAI avec sortie JSON structuree
- fallback de scoring local gratuit si l'API n'est pas disponible ou en quota
- detection d'ATS probable via `discover-ats`
- ingestion manuelle d'URL individuelle via `ingest-url`
- stockage SQLite
- generation de rapports Markdown, CSV, HTML
- generation de checklists d'acces et d'expansion des sources

## Installation

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -e .[dev]
cp .env.example .env
```

Configurer ensuite `OPENAI_API_KEY`, `OPENAI_MODEL` si tu veux le scoring OpenAI, puis ajuster `config/sources.yml`.

## Commandes

```bash
jobagent init
jobagent fetch
jobagent score
jobagent score --mode local
jobagent report
jobagent run
jobagent reset
jobagent sources-check
jobagent source-expansion-checklist
jobagent discover-ats
jobagent ingest-url URL
```

## Flux de travail recommande

1. Completer `config/sources.yml` avec les slugs Lever/Greenhouse/Ashby et les URLs publiques autorisees.
2. Ajuster `config/profile.yml`.
3. Lancer `jobagent init`.
4. Lancer `jobagent fetch`.
5. Soit lancer `jobagent score --mode local` pour un scoring gratuit, soit configurer la cle OpenAI puis lancer `jobagent score`.
6. Generer les rapports avec `jobagent report`.

## Repartir de zero

```bash
jobagent reset
jobagent fetch
jobagent score --mode local
jobagent report
```

`jobagent reset` supprime la base SQLite locale et les rapports generes (`job_report.*`) sans toucher aux fichiers de configuration ni aux exemples versionnes.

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

`config/sources.yml` active par defaut `Mistral`, `Dataiku`, `Harmattan`, `Thales` et `MBDA`, et reference aussi des familles plus larges: job boards generalistes, startup/scale-up, banque/assurance, cloud/data, industrie critique et telecom.

## ATS discovery

`jobagent discover-ats` lit les `domains` et `career_urls` de `config/sources.yml`, detecte si la page semble utiliser `Lever`, `Greenhouse`, `Ashby`, `SmartRecruiters`, `Teamtailor`, `Recruitee`, `Workday` ou un HTML generique, puis ecrit une proposition dans `config/sources.generated.yml`.

## Tests

```bash
pytest
ruff check .
```

## Modes de scoring

- `jobagent score --mode auto` : essaie OpenAI, puis bascule automatiquement en local si la cle manque ou si le quota API est indisponible
- `jobagent score --mode local` : scoring heuristique gratuit, sans appel API
- `jobagent score --mode openai` : force le scoring OpenAI
- `jobagent score` : score par defaut toutes les offres non scorees
- `jobagent score --limit 20` : limite explicitement le nombre d'offres a traiter
