# Test Coverage

## Table of Contents
- [pytest-cov Setup](#pytest-cov-setup)
- [Configuration](#configuration)
- [Running Coverage](#running-coverage)
- [Coverage Reports](#coverage-reports)
- [CI/CD Integration](#cicd-integration)
- [Excluding Code](#excluding-code)

## pytest-cov Setup

### Installation
```bash
pip install pytest-cov
```

### Basic Usage
```bash
# Run tests with coverage
pytest --cov=app tests/

# With terminal report
pytest --cov=app --cov-report=term tests/

# With HTML report
pytest --cov=app --cov-report=html tests/
```

## Configuration

### pyproject.toml
```toml
[tool.pytest.ini_options]
addopts = "--cov=app --cov-report=term-missing"
testpaths = ["tests"]

[tool.coverage.run]
source = ["app"]
branch = true
omit = [
    "app/__init__.py",
    "app/tests/*",
    "app/migrations/*",
    "app/config.py",
]
parallel = true

[tool.coverage.report]
fail_under = 80
show_missing = true
skip_covered = false
exclude_lines = [
    "pragma: no cover",
    "def __repr__",
    "raise AssertionError",
    "raise NotImplementedError",
    "if __name__ == .__main__.:",
    "if TYPE_CHECKING:",
    "if typing.TYPE_CHECKING:",
    "@abstractmethod",
]

[tool.coverage.html]
directory = "htmlcov"

[tool.coverage.xml]
output = "coverage.xml"
```

### .coveragerc (Alternative)
```ini
[run]
source = app
branch = True
omit =
    app/tests/*
    app/migrations/*

[report]
fail_under = 80
show_missing = True
exclude_lines =
    pragma: no cover
    def __repr__
    raise NotImplementedError
    if TYPE_CHECKING:

[html]
directory = htmlcov
```

## Running Coverage

### Command Line Options
```bash
# Basic coverage
pytest --cov=app

# Multiple source directories
pytest --cov=app --cov=lib

# Show missing lines
pytest --cov=app --cov-report=term-missing

# Generate HTML report
pytest --cov=app --cov-report=html

# Generate XML report (for CI)
pytest --cov=app --cov-report=xml

# Multiple report formats
pytest --cov=app --cov-report=term --cov-report=html --cov-report=xml

# Fail if coverage below threshold
pytest --cov=app --cov-fail-under=80

# Append to existing coverage data
pytest --cov=app --cov-append

# Coverage for specific test file
pytest tests/test_users.py --cov=app.api.users
```

## Coverage Reports

### Terminal Report
```bash
pytest --cov=app --cov-report=term-missing

# Output:
# Name                      Stmts   Miss  Cover   Missing
# -------------------------------------------------------
# app/__init__.py               2      0   100%
# app/api/deps.py              45      5    89%   23-27
# app/api/users.py             60     12    80%   45-50, 72-77
# app/core/security.py         30      0   100%
# -------------------------------------------------------
# TOTAL                       137     17    88%
```

### HTML Report
```bash
pytest --cov=app --cov-report=html

# Open htmlcov/index.html in browser
```

### XML Report (for CI)
```bash
pytest --cov=app --cov-report=xml

# Creates coverage.xml for tools like Codecov, SonarQube
```

### JSON Report
```bash
pytest --cov=app --cov-report=json

# Creates coverage.json
```

## CI/CD Integration

### GitHub Actions
```yaml
# .github/workflows/test.yml
name: Tests

on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: "3.11"

      - name: Install dependencies
        run: |
          pip install -e ".[dev]"

      - name: Run tests with coverage
        run: |
          pytest --cov=app --cov-report=xml --cov-fail-under=80

      - name: Upload coverage to Codecov
        uses: codecov/codecov-action@v3
        with:
          files: ./coverage.xml
          fail_ci_if_error: true
```

### GitLab CI
```yaml
# .gitlab-ci.yml
test:
  image: python:3.11
  script:
    - pip install -e ".[dev]"
    - pytest --cov=app --cov-report=xml --cov-report=term
  coverage: '/TOTAL.*\s+(\d+%)$/'
  artifacts:
    reports:
      coverage_report:
        coverage_format: cobertura
        path: coverage.xml
```

## Excluding Code

### Pragma Comments
```python
def debug_function():  # pragma: no cover
    """This function is excluded from coverage."""
    print("Debug info")

class TestOnlyClass:  # pragma: no cover
    """Entire class excluded."""
    pass

if DEBUG:  # pragma: no cover
    setup_debug_mode()
```

### Type Checking Blocks
```python
from typing import TYPE_CHECKING

if TYPE_CHECKING:  # Automatically excluded
    from app.models import User
```

### Configuration Exclusions
```toml
# pyproject.toml
[tool.coverage.report]
exclude_lines = [
    "pragma: no cover",
    "if TYPE_CHECKING:",
    "raise NotImplementedError",
    "@abstractmethod",
    "def __repr__",
]

exclude_also = [
    "def __str__",
    "class .*\\bProtocol\\):",
]
```

### Branch Coverage Exclusions
```python
# Exclude specific branches
def get_config():
    if os.getenv("ENV") == "production":  # pragma: no branch
        return ProductionConfig()
    return DevelopmentConfig()
```

### File-Level Exclusions
```toml
# pyproject.toml
[tool.coverage.run]
omit = [
    "app/migrations/*",
    "app/scripts/*",
    "app/__main__.py",
    "**/test_*.py",
]
```
