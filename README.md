## Twitter (X) Scraper

## Overview

This project is a Python-based Twitter (X) scraper that collects recent tweets from public Twitter accounts without using the official Twitter API. Instead, it relies on Nitter, an alternative frontend for Twitter, and Selenium WebDriver for browser automation.

The scraper is designed to be:

- Cross-platform
- CLI-driven

It extracts only textual tweet content and saves the data in a structured CSV file.

## Setup Instructions

### 1. Create a virtual environment

From the project directory:
```bash
python3 -m venv venv
```

### 2. Activate the virtual environment
```bash
source venv/bin/activate
```

### 3. Install dependencies
```bash
pip install -r requirements.txt
```

## Running the Scraper

With the virtual environment active:
```bash
python3 nitter_scraper.py
```

## Deactivating the Virtual Environment

After the script finishes running, exit the virtual environment using:
```bash
deactivate
```