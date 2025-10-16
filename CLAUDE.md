# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is a Python property inspection data processing project called "baldmermeid". The project processes property inspection reports in JSON format according to a defined schema for property inspection data from New Zealand building inspections.

## Architecture

The project follows this structure:
- `hello.py` - Simple entry point with a main function
- `schema.json` - JSON schema defining the structure for property inspection reports
- Property data files (e.g., `32_Forfar_Street-Clyde_Hill.json`, `54 Rhodes Terrace.json`) - Example inspection data following the schema
- `pyproject.toml` - Python project configuration using modern Python packaging standards

## Development Commands

### Installation
```bash
# Install with uv (recommended)
uv pip install -e .

# Or with pip
pip install -e .
```

### Running the Application
```bash
# Main backup command
magicplan-backup backup

# Test API connection
magicplan-backup test

# Check backup status
magicplan-backup status

# Get help
magicplan-backup --help
```

### Development Tools
```bash
# Type checking
mypy baldmermeid/

# Code formatting
black baldmermeid/

# Linting
ruff check baldmermeid/

# Run tests
pytest
```

### Environment Setup
Copy `.env.example` to `.env` and set your API credentials:
```bash
export MAGICPLAN_API_KEY=your_api_key_here
export MAGICPLAN_CUSTOMER_ID=your_customer_id_here
```

### Python Environment
- Requires Python >= 3.12
- Dependencies: httpx, pydantic, typer, rich
- Development tools: pytest, black, ruff, mypy
- Project uses modern Python packaging with pyproject.toml

## Development Tools and Best Practices

- Use `uv`, `ty`, `ruff`, `pytest`, `black` as tools
- Always provide type annotations for better code quality and maintainability

## Data Schema

The project processes property inspection data with the following main sections:
- Property details (address, area, construction info)
- Inspector information
- Inspection conditions
- Structural elements (foundations, roof, cladding)
- Systems and utilities (electrical, plumbing, gas)
- Insulation compliance
- Weathertightness and moisture assessment
- Safety and compliance checks
- Risk profiling according to NZS 4306
- Prosper ratings (percentile scoring system)
- Detailed room-by-room measurements and features

## Working with Data Files

Property inspection JSON files follow the schema defined in `schema.json`. Each file contains comprehensive inspection data including:
- Property metadata and inspector details
- Structural assessments and conditions
- Utility system evaluations
- Room-specific measurements and features
- Risk assessments and compliance ratings

When processing these files, ensure validation against the schema structure for data integrity.

## Data Management

- Save data into local directory as json files;

## API Integration

- The purpose of this project is to download **all** information from magicplan as local backups through the 3rd party API.
- magicplan's API: https://apidocs.magicplan.app

## Customer Identifiers

- Customer ID: 5ce89136b004a

## API Keys

- MagicPlan API Key: 96c30d1c4cfc76e163629b5f6b8fab21a464