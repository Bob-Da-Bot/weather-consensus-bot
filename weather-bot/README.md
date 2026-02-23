# Weather Consensus Bot

Aggregates weather forecasts from multiple APIs to create a consensus temperature for a location. Built for Polymarket weather trading.

## Features

- **5 Weather APIs**: Open-Meteo, OpenWeatherMap, Weatherbit, Weatherstack, Met Office (UK)
- **Automatic Updates**: Fetches data every 30 minutes
- **REST API**: Endpoints for readings, consensus, and history
- **Dashboard**: Simple web UI at `/ui`
- **SQLite Database**: Stores historical data

## Quick Start

```bash
# Clone
git clone https://github.com/Bob-Da-Bot/weather-consensus-bot.git
cd weather-consensus-bot

# Create virtual environment
python3 -m venv .venv
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Copy and configure .env
cp .env.example .env
# Edit .env with your API keys

# Run
python main.py
```

## API Endpoints

| Endpoint | Description |
|----------|-------------|
| `GET /` | Health check |
| `GET /readings` | Latest from each source |
| `GET /consensus` | Averaged temperature |
| `GET /history?days=7` | Historical data |
| `GET /ui` | Web dashboard |

## Configuration

Edit `.env` with your API keys:

- **OpenWeatherMap**: https://openweathermap.org/api
- **Weatherbit**: https://www.weatherbit.io/api
- **Weatherstack**: https://weatherstack.com/product
- **Met Office (UK)**: https://datahub.metoffice.gov.uk/

Open-Meteo is free and requires no API key.

## Tech Stack

- Python 3
- FastAPI
- SQLite
- APScheduler
