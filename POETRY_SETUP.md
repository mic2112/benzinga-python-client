# Poetry Setup Guide

This project uses [Poetry](https://python-poetry.org/) for dependency management.

## Installation

### Install Poetry

If you don't have Poetry installed, install it using:

```bash
curl -sSL https://install.python-poetry.org | python3 -
```

Or on macOS with Homebrew:
```bash
brew install poetry
```

### Install Dependencies

```bash
# Install all dependencies (including dev dependencies)
poetry install

# Install only production dependencies
poetry install --no-dev
```

## Usage

### Activate Virtual Environment

Poetry automatically creates and manages a virtual environment:

```bash
# Activate the virtual environment
poetry shell

# Or run commands within the virtual environment
poetry run python tests/test_imports.py
```

### Running Tests

```bash
# Run all tests
poetry run python -m pytest tests/

# Run specific test file
poetry run python tests/test_article_extractor.py

# Run with coverage
poetry run pytest tests/ --cov=benzinga --cov-report=html
```

### Adding Dependencies

```bash
# Add a production dependency
poetry add package-name

# Add a development dependency
poetry add --group dev package-name
```

### Building the Package

```bash
# Build the package
poetry build

# This creates dist/benzinga-*.whl and dist/benzinga-*.tar.gz
```

### Publishing

```bash
# Publish to PyPI (requires authentication)
poetry publish
```

## Migration from setup.py

The project now uses Poetry, but `setup.py` is kept for backward compatibility. 
For new installations, use Poetry as shown above.

## Environment Variables

For tests that require API keys, create a `.env` file in the project root:

```
BENZINGA_API_KEY=your_api_key_here
```

The `.env` file is already in `.gitignore` and will not be committed.

