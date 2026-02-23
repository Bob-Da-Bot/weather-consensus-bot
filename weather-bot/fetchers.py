"""
Weather API Fetchers
Each fetcher returns temperature data for EGLC (London City Airport)
"""

import os
from abc import ABC, abstractmethod
from typing import Optional
import requests


class WeatherFetcher(ABC):
    """Base class for weather API fetchers"""
    
    name: str  # Class attribute - override in subclass
    
    def __init__(self, api_key: Optional[str] = None):
        self._api_key = api_key
    
    @property
    def api_key(self) -> str:
        """API key for the weather service"""
        return self._api_key or ""
    
    @abstractmethod
    def fetch(self) -> dict:
        """Fetch current weather data, return temp_high, temp_low"""
        pass


class OpenMeteoFetcher(WeatherFetcher):
    """Open-Meteo API - Free, no API key required"""
    name = "openmeteo"
    
    def __init__(self):
        super().__init__(None)
    
    def fetch(self) -> dict:
        """Fetch from Open-Meteo for EGLC coordinates"""
        # London City Airport coordinates
        url = "https://api.open-meteo.com/v1/forecast"
        params = {
            "latitude": 51.505,
            "longitude": 0.055,
            "daily": "temperature_2m_max,temperature_2m_min",
            "timezone": "Europe/London",
            "forecast_days": 1
        }
        
        response = requests.get(url, params=params, timeout=10)
        response.raise_for_status()
        data = response.json()
        
        daily = data.get("daily", {})
        return {
            "temp_high": daily.get("temperature_2m_max", [None])[0],
            "temp_low": daily.get("temperature_2m_min", [None])[0]
        }


class OpenWeatherMapFetcher(WeatherFetcher):
    """OpenWeatherMap API"""
    name = "openweathermap"
    
    def __init__(self, api_key: str = None):
        super().__init__(api_key)
    
    def fetch(self) -> dict:
        """Fetch from OpenWeatherMap for EGLC"""
        url = "https://api.openweathermap.org/data/2.5/forecast"
        params = {
            "lat": 51.505,
            "lon": 0.055,
            "appid": self.api_key,
            "units": "metric"
        }
        
        response = requests.get(url, params=params, timeout=10)
        response.raise_for_status()
        data = response.json()
        
        # Get today's max/min from forecast list
        temps = [item["main"] for item in data.get("list", [])]
        highs = [t["temp_max"] for t in temps]
        lows = [t["temp_min"] for t in temps]
        
        return {
            "temp_high": max(highs) if highs else None,
            "temp_low": min(lows) if lows else None
        }


class WeatherBitFetcher(WeatherFetcher):
    """Weatherbit.io API"""
    name = "weatherbit"
    
    def __init__(self, api_key: str = None):
        super().__init__(api_key)
    
    def fetch(self) -> dict:
        """Fetch from Weatherbit for EGLC"""
        url = "https://api.weatherbit.io/v2.0/forecast/daily"
        params = {
            "lat": 51.505,
            "lon": 0.055,
            "key": self.api_key,
            "days": 1
        }
        
        response = requests.get(url, params=params, timeout=10)
        response.raise_for_status()
        data = response.json()
        
        today = data.get("data", [{}])[0] if data.get("data") else {}
        return {
            "temp_high": today.get("max_temp"),
            "temp_low": today.get("min_temp")
        }


class AccuweatherFetcher(WeatherFetcher):
    """AccuWeather API"""
    name = "accuweather"
    
    def __init__(self, api_key: str = None):
        super().__init__(api_key)
        self.base_url = "http://dataservice.accuweather.com"
    
    def fetch(self) -> dict:
        """Fetch from AccuWeather for EGLC"""
        # First get location key for EGLC
        location_url = f"{self.base_url}/locations/v1/cities/search"
        params = {
            "apikey": self.api_key,
            "q": "London City Airport",
            "details": "false"
        }
        
        loc_response = requests.get(location_url, params=params, timeout=10)
        loc_response.raise_for_status()
        locations = loc_response.json()
        
        if not locations:
            return {"temp_high": None, "temp_low": None}
        
        location_key = locations[0].get("Key")
        
        # Get 1-day forecast
        forecast_url = f"{self.base_url}/forecasts/v1/daily/1day/{location_key}"
        params = {"apikey": self.api_key}
        
        response = requests.get(forecast_url, params=params, timeout=10)
        response.raise_for_status()
        data = response.json()
        
        daily = data.get("DailyForecasts", [{}])[0] if data.get("DailyForecasts") else {}
        temp = daily.get("Temperature", {})
        
        return {
            "temp_high": temp.get("Maximum", {}).get("Value"),
            "temp_low": temp.get("Minimum", {}).get("Value")
        }


class WeatherstackFetcher(WeatherFetcher):
    """Weatherstack API"""
    name = "weatherstack"
    
    def __init__(self, api_key: str = None):
        super().__init__(api_key)
    
    def fetch(self) -> dict:
        """Fetch from Weatherstack for London"""
        url = "http://api.weatherstack.com/current"
        params = {
            "access_key": self.api_key,
            "query": "London City Airport",
            "forecast_days": 1
        }
        
        response = requests.get(url, params=params, timeout=10)
        response.raise_for_status()
        data = response.json()
        
        current = data.get("current", {})
        
        # Weatherstack doesn't give daily high in free tier easily
        # Use current as proxy or return None
        return {
            "temp_high": current.get("temperature"),  # Approximation
            "temp_low": None
        }


class TomorrowIoFetcher(WeatherFetcher):
    """Tomorrow.io API"""
    name = "tomorrowio"
    
    def __init__(self, api_key: str = None):
        super().__init__(api_key)
    
    def fetch(self) -> dict:
        """Fetch from Tomorrow.io for EGLC"""
        url = "https://api.tomorrow.io/v4/weather/forecast"
        params = {
            "location": "51.505,0.055",
            "apikey": self.api_key,
            "units": "metric"
        }
        
        headers = {"accept": "application/json"}
        
        response = requests.get(url, params=params, headers=headers, timeout=10)
        response.raise_for_status()
        data = response.json()
        
        daily = data.get("daily", [])
        if daily:
            today = daily[0]
            return {
                "temp_high": today.get("temperatureMax"),
                "temp_low": today.get("temperatureMin")
            }
        
        return {"temp_high": None, "temp_low": None}


class MetOfficeFetcher(WeatherFetcher):
    """UK Met Office API (DataHub)"""
    name = "metoffice"
    
    def __init__(self, api_key: str = None):
        super().__init__(api_key)
    
    def fetch(self) -> dict:
        """Fetch from Met Office DataHub for EGLC (London City Airport)"""
        # Met Office DataHub API
        # Based on official sample: https://github.com/MetOffice/weather_datahub_utilities
        base_url = "https://data.hub.api.metoffice.gov.uk/sitespecific/v0/point/"
        
        headers = {
            "apikey": self.api_key,
            "accept": "application/json"
        }
        
        params = {
            "latitude": "51.505",
            "longitude": "-0.055",
            "excludeParameterMetadata": "FALSE",
            "includeLocationName": "TRUE"
        }
        
        try:
            # Request daily forecast
            url = base_url + "daily"
            response = requests.get(url, headers=headers, params=params, timeout=15)
            
            if response.status_code != 200:
                print(f"MetOffice API error: {response.status_code} - {response.text[:200]}")
                return {"temp_high": None, "temp_low": None}
            
            data = response.json()
            
            # Parse the response
            # Daily forecast structure - nested in features
            if "features" in data:
                props = data["features"][0].get("properties", {})
                series = props.get("timeSeries", [])
                
                if series and len(series) > 0:
                    # Find today's entry or first entry with dayMaxScreenTemperature
                    from datetime import datetime, timezone
                    today_str = datetime.now(timezone.utc).strftime('%Y-%m-%d')
                    
                    # First try exact match for today
                    today_entry = None
                    for entry in series:
                        if entry.get('time', '').startswith(today_str):
                            today_entry = entry
                            break
                    
                    # If no exact match, use first entry with day high temp
                    if not today_entry:
                        for entry in series:
                            if entry.get("dayMaxScreenTemperature"):
                                today_entry = entry
                                break
                    
                    if today_entry:
                        return {
                            "temp_high": today_entry.get("dayMaxScreenTemperature"),
                            "temp_low": today_entry.get("nightMinScreenTemperature")
                        }
            
            print(f"MetOffice: Unexpected response structure: {list(data.keys())}")
            return {"temp_high": None, "temp_low": None}
            
        except Exception as e:
            print(f"MetOffice fetch error: {e}")
            return {"temp_high": None, "temp_low": None}
            # API unavailable or error - return None
            return {"temp_high": None, "temp_low": None}


class WeatherUndergroundScraper(WeatherFetcher):
    """WeatherUnderGround Web Scraper - No API available"""
    name = "wunderground"
    
    def __init__(self, api_key: str = None):
        super().__init__(api_key)
        # No API key needed for scraping
    
    def fetch(self) -> dict:
        """Scrape from WeatherUnderGround for EGLC"""
        url = "https://www.wunderground.com/history/daily/gb/london/EGLC"
        
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        }
        
        response = requests.get(url, headers=headers, timeout=15)
        response.raise_for_status()
        
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(response.text, "html.parser")
        
        # Find temperature data - WUnderGround structure varies
        # Look for high temperature element
        temp_elements = soup.select(".high .wu-value") or soup.select("[data-testid='high-temp']")
        
        if temp_elements:
            try:
                high = float(temp_elements[0].text.strip())
                return {"temp_high": high, "temp_low": None}
            except (ValueError, IndexError):
                pass
        
        # Fallback: try to find any temperature mention
        return {"temp_high": None, "temp_low": None}


# Registry of available fetchers
FETCHERS = {
    "openmeteo": OpenMeteoFetcher,
    "openweathermap": OpenWeatherMapFetcher,
    "weatherbit": WeatherBitFetcher,
    "accuweather": AccuweatherFetcher,
    "weatherstack": WeatherstackFetcher,
    "tomorrowio": TomorrowIoFetcher,
    "metoffice": MetOfficeFetcher,
    "wunderground": WeatherUndergroundScraper,
}


def get_fetcher(source: str, api_key: str = None) -> WeatherFetcher:
    """Factory function to get a fetcher by name"""
    fetcher_class = FETCHERS.get(source.lower())
    if not fetcher_class:
        raise ValueError(f"Unknown source: {source}")
    # Only pass api_key if it's not None
    if api_key is not None:
        return fetcher_class(api_key)
    return fetcher_class()


if __name__ == "__main__":
    # Test Open-Meteo (no API key needed)
    fetcher = OpenMeteoFetcher()
    result = fetcher.fetch()
    print(f"Open-Meteo test: {result}")
