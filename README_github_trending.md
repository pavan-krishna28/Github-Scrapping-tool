# 📈 GitHub Trending Scraper

A Python CLI tool to scrape **GitHub Trending repositories** — with zero external dependencies beyond `requests` and `beautifulsoup4`. Filter by language, time range, and number of results. Auto-saves to CSV and JSON.

## Features

- 🔍 Scrape top trending repos from GitHub
- 🌐 Filter by any programming language (Python, JavaScript, Go, Rust, etc.)
- 📅 Choose time range — daily, weekly, or monthly
- 📊 Captures rank, author, repo name, description, language, total stars, forks, stars today, and contributors
- 💾 Auto-saves every run to `github_trending.csv` and `github_trending.json`
- 🎨 Colored terminal output with language highlights
- ✅ No API key required

## Requirements

```bash
pip install requests beautifulsoup4
```

## Usage

```bash
# All languages, daily trending (default)
python3 github_trending.py

# Filter by language
python3 github_trending.py --language python
python3 github_trending.py --language javascript

# Change time range
python3 github_trending.py --since weekly
python3 github_trending.py --since monthly

# Combine filters
python3 github_trending.py --language go --since weekly --top 10

# Don't save to files
python3 github_trending.py --no-save
```

## Example Output

```
  GitHub Trending Scraper
  Language : python
  Since    : weekly
  Top      : 5

  Fetching: https://github.com/trending/python?since=weekly

══════════════════════════════════════════════════════════════
  GitHub Trending — This Week [Python]  (5 repos)
══════════════════════════════════════════════════════════════

  #01  author/awesome-repo
      A really cool Python project everyone is talking about
      Python  ⭐ 22,199  🍴 3,628  +1184 ⭐ today
      Contributors: dev1, dev2, dev3
      https://github.com/author/awesome-repo
```

## Output Files

| File | Contents |
|------|----------|
| `github_trending.csv` | All scraped runs in spreadsheet format |
| `github_trending.json` | All scraped runs in JSON format |

Each run appends to the files — so you build a historical dataset over time.

## Arguments

| Argument | Short | Default | Description |
|----------|-------|---------|-------------|
| `--language` | `-l` | all | Programming language filter |
| `--since` | `-s` | daily | Time range: daily / weekly / monthly |
| `--top` | `-t` | 25 | Number of repos to show |
| `--no-save` | | false | Skip saving to files |

## License

MIT
