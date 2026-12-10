# Monitoring met grafieken en CI/CD

- `agent/` - agent die metingen naar de server stuurt
- `server/` - Flask-website met database, tabellen en grafieken (matplotlib)
- `tests/` - pytest-tests
- `.github/workflows/ci.yml` - CI: flake8, pytest, Bandit en pip-audit
