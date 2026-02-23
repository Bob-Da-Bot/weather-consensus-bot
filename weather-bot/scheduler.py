"""
Scheduler for automatic weather fetching
Runs every 30 minutes to poll all weather sources
"""

import os
import logging
from datetime import datetime
from pathlib import Path
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger
from dotenv import load_dotenv

# Load environment variables from .env file if it exists
env_path = Path(__file__).parent / ".env"
if env_path.exists():
    load_dotenv(env_path)

from database import init_db, store_reading
from fetchers import get_fetcher

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


# Source configuration - maps source name to env var for API key
SOURCE_CONFIG = {
    "openmeteo": {"api_key": None},  # No API key needed
    "openweathermap": {"api_key": os.getenv("OPENWEATHERMAP_API_KEY")},
    "weatherbit": {"api_key": os.getenv("WEATHERBIT_API_KEY")},
    "accuweather": {"api_key": os.getenv("ACCUWEATHER_API_KEY")},
    "weatherstack": {"api_key": os.getenv("WEATHERSTACK_API_KEY")},
    "tomorrowio": {"api_key": os.getenv("TOMORROW_API_KEY")},
    "metoffice": {"api_key": os.getenv("METOFFICE_API_KEY")},
    "wunderground": {"api_key": None},  # Web scraper, no API key
}


def fetch_all_sources():
    """Fetch from all configured sources and store results"""
    logger.info("=" * 50)
    logger.info(f"Scheduled fetch started at {datetime.now()}")
    
    successful = []
    failed = []
    
    for source_name, config in SOURCE_CONFIG.items():
        try:
            logger.info(f"Fetching from {source_name}...")
            api_key = config.get("api_key")
            # Only pass api_key if it's truthy (not None and not empty string)
            if api_key:
                fetcher = get_fetcher(source_name, api_key)
            else:
                fetcher = get_fetcher(source_name)
            result = fetcher.fetch()
            
            if result and result.get("temp_high") is not None:
                store_reading(
                    source=fetcher.name,
                    temp_high=result["temp_high"],
                    temp_low=result.get("temp_low")
                )
                successful.append({
                    "source": source_name,
                    "temp_high": result["temp_high"]
                })
                logger.info(f"  ✓ {source_name}: {result['temp_high']}°C")
            else:
                failed.append({"source": source_name, "error": "No data returned"})
                logger.warning(f"  ✗ {source_name}: No data returned")
                
        except Exception as e:
            failed.append({"source": source_name, "error": str(e)})
            logger.error(f"  ✗ {source_name}: {str(e)}")
    
    logger.info(f"Fetch complete: {len(successful)} successful, {len(failed)} failed")
    logger.info("=" * 50)
    
    return {"successful": successful, "failed": failed}


def start_scheduler(interval_minutes: int = 30):
    """Start the background scheduler"""
    # Initialize database first
    init_db()
    
    scheduler = BackgroundScheduler()
    scheduler.add_job(
        fetch_all_sources,
        trigger=IntervalTrigger(minutes=interval_minutes),
        id="weather_fetch",
        name="Fetch all weather sources",
        replace_existing=True
    )
    
    scheduler.start()
    logger.info(f"Scheduler started - fetching every {interval_minutes} minutes")
    
    # Run once immediately on startup
    fetch_all_sources()
    
    return scheduler


def stop_scheduler(scheduler):
    """Stop the scheduler"""
    scheduler.shutdown()
    logger.info("Scheduler stopped")


if __name__ == "__main__":
    # Test scheduler
    start_scheduler(interval_minutes=30)
    
    # Keep running
    import time
    try:
        while True:
            time.sleep(60)
    except KeyboardInterrupt:
        pass
