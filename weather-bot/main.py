"""
FastAPI server for Weather Consensus Bot
Provides endpoints for WOMPAP to consume weather data
"""

import os
import csv
import io
from pathlib import Path
from datetime import datetime, timedelta
from contextlib import asynccontextmanager
from dotenv import load_dotenv

# Load environment variables from .env file if it exists
env_path = Path(__file__).parent / ".env"
if env_path.exists():
    load_dotenv(env_path)

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import StreamingResponse, HTMLResponse
from pydantic import BaseModel
from fastapi.middleware.cors import CORSMiddleware

from database import init_db, get_latest_readings, get_consensus, store_reading, get_connection
from fetchers import get_fetcher
from scheduler import start_scheduler, fetch_all_sources, SOURCE_CONFIG


# Global scheduler reference
scheduler = None


# Pydantic models for API responses
class WeatherReading(BaseModel):
    source: str
    location: str
    temp_high: float | None
    temp_low: float | None
    timestamp: str


class ConsensusResponse(BaseModel):
    avg_high: float | None
    min_high: float | None
    max_high: float | None
    source_count: int
    sources: list[str]
    timestamp: str


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize on startup"""
    global scheduler
    
    # Ensure database exists
    init_db()
    
    # Start the scheduler
    scheduler = start_scheduler(interval_minutes=30)
    
    print("Weather Consensus Bot started with scheduler")
    yield
    
    # Shutdown
    if scheduler:
        scheduler.shutdown()
    print("Weather Consensus Bot stopped")


app = FastAPI(
    title="Weather Consensus Bot",
    description="Aggregates weather forecasts from multiple sources for EGLC",
    version="0.1.0",
    lifespan=lifespan
)

# CORS for WOMPAP running on localhost
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
async def root():
    """Health check endpoint"""
    return {
        "status": "running",
        "service": "Weather Consensus Bot",
        "version": "0.1.0",
        "timestamp": datetime.now().isoformat()
    }


@app.get("/ui", response_class=HTMLResponse)
async def dashboard():
    """Simple dashboard UI"""
    html = """
<!DOCTYPE html>
<html>
<head>
    <title>Weather Consensus</title>
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <style>
        * { box-sizing: border-box; margin: 0; padding: 0; }
        body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; background: #1a1a2e; color: #eee; min-height: 100vh; padding: 20px; }
        .container { max-width: 900px; margin: 0 auto; }
        h1 { text-align: center; margin-bottom: 30px; color: #4fc3f7; }
        .card { background: #16213e; border-radius: 12px; padding: 24px; margin-bottom: 20px; }
        .consensus { text-align: center; }
        .consensus h2 { color: #81c784; font-size: 48px; margin: 10px 0; }
        .consensus .range { color: #999; font-size: 14px; }
        .sources { display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 12px; }
        .source { background: #0f3460; padding: 16px; border-radius: 8px; text-align: center; }
        .source .name { font-size: 12px; color: #999; text-transform: uppercase; }
        .source .temp { font-size: 28px; font-weight: bold; color: #fff; }
        .source .temp.success { color: #4fc3f7; }
        .source .temp.error { color: #e57373; }
        .status { display: flex; justify-content: space-between; align-items: center; color: #999; font-size: 14px; }
        .btn { background: #4fc3f7; color: #1a1a2e; border: none; padding: 10px 20px; border-radius: 6px; cursor: pointer; font-weight: bold; }
        .btn:hover { background: #29b6f6; }
        @media (max-width: 600px) { .consensus h2 { font-size: 36px; } }
    </style>
</head>
<body>
    <div class="container">
        <h1>🌤️ Weather Consensus - EGLC</h1>
        
        <div class="card">
            <div class="status">
                <span id="last-update">Loading...</span>
                <button class="btn" onclick="refresh()">Refresh</button>
            </div>
        </div>
        
        <div class="card consensus">
            <div>Consensus High</div>
            <h2 id="avg-temp">--°C</h2>
            <div class="range" id="temp-range">-- to --°C</div>
        </div>
        
        <div class="card">
            <h3 style="margin-bottom: 16px; color: #999;">Sources</h3>
            <div class="sources" id="sources">
                <div class="source">Loading...</div>
            </div>
        </div>
    </div>
    
    <script>
        async function refresh() {
            try {
                const [consensus, readings] = await Promise.all([
                    fetch('/consensus').then(r => r.json()),
                    fetch('/readings').then(r => r.json())
                ]);
                
                document.getElementById('avg-temp').textContent = 
                    consensus.avg_high ? consensus.avg_high.toFixed(1) + '°C' : '--°C';
                document.getElementById('temp-range').textContent = 
                    (consensus.min_high && consensus.max_high) 
                        ? consensus.min_high.toFixed(1) + '°C to ' + consensus.max_high.toFixed(1) + '°C'
                        : '-- to --°C';
                document.getElementById('last-update').textContent = 
                    'Last update: ' + new Date(consensus.timestamp).toLocaleString();
                
                const sourcesDiv = document.getElementById('sources');
                sourcesDiv.innerHTML = readings.map(r => `
                    <div class="source">
                        <div class="name">${r.source}</div>
                        <div class="temp ${r.temp_high ? 'success' : 'error'}">${r.temp_high ? r.temp_high + '°C' : '✗'}</div>
                    </div>
                `).join('');
            } catch(e) {
                console.error(e);
            }
        }
        
        refresh();
        setInterval(refresh, 60000);
    </script>
</body>
</html>
    """
    return html


@app.get("/readings", response_model=list[WeatherReading])
async def get_readings():
    """Get latest reading from each source"""
    return get_latest_readings()


@app.get("/consensus", response_model=ConsensusResponse)
async def get_consensus_endpoint():
    """Get consensus (average) temperature from all sources"""
    return get_consensus()


@app.post("/fetch/{source}")
async def fetch_source(source: str):
    """Manually trigger a fetch from a specific source"""
    try:
        # Get API key from environment if needed
        api_key = os.getenv(f"{source.upper()}_API_KEY")
        
        fetcher = get_fetcher(source, api_key)
        result = fetcher.fetch()
        
        if result.get("temp_high") is None:
            raise HTTPException(status_code=500, detail="Failed to fetch temperature")
        
        # Store in database
        store_reading(
            source=fetcher.name,
            temp_high=result["temp_high"],
            temp_low=result.get("temp_low")
        )
        
        return {
            "source": fetcher.name,
            "temp_high": result["temp_high"],
            "temp_low": result.get("temp_low"),
            "status": "stored"
        }
    
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/fetch-all")
async def fetch_all_sources():
    """Fetch from all enabled sources"""
    results = []
    errors = []
    
    # List of sources to fetch (add API keys from env)
    sources = [
        ("openmeteo", None),  # No API key needed
        ("openweathermap", os.getenv("OPENWEATHERMAP_API_KEY")),
        ("weatherbit", os.getenv("WEATHERBIT_API_KEY")),
    ]
    
    for source_name, api_key in sources:
        try:
            fetcher = get_fetcher(source_name, api_key)
            result = fetcher.fetch()
            
            if result.get("temp_high") is not None:
                store_reading(
                    source=fetcher.name,
                    temp_high=result["temp_high"],
                    temp_low=result.get("temp_low")
                )
                results.append({
                    "source": source_name,
                    "temp_high": result["temp_high"],
                    "status": "success"
                })
            else:
                errors.append({"source": source_name, "error": "No data"})
                
        except Exception as e:
            errors.append({"source": source_name, "error": str(e)})
    
    return {
        "successful": results,
        "errors": errors,
        "timestamp": datetime.now().isoformat()
    }


@app.get("/history")
async def get_history(
    days: int = Query(7, ge=1, le=365, description="Number of days to look back"),
    source: str = Query(None, description="Filter by specific source")
):
    """Get historical weather readings"""
    conn = get_connection()
    cursor = conn.cursor()
    
    # Calculate date range
    start_date = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
    
    if source:
        cursor.execute("""
            SELECT source, location_code, temperature_high, temperature_low, timestamp
            FROM weather_readings
            WHERE timestamp >= ? AND source = ?
            ORDER BY timestamp DESC
        """, (start_date, source))
    else:
        cursor.execute("""
            SELECT source, location_code, temperature_high, temperature_low, timestamp
            FROM weather_readings
            WHERE timestamp >= ?
            ORDER BY timestamp DESC
        """, (start_date,))
    
    rows = cursor.fetchall()
    conn.close()
    
    readings = []
    for row in rows:
        readings.append({
            "source": row[0],
            "location": row[1],
            "temp_high": row[2],
            "temp_low": row[3],
            "timestamp": row[4]
        })
    
    return {
        "days": days,
        "source_filter": source,
        "count": len(readings),
        "readings": readings
    }


@app.get("/export/csv")
async def export_csv(
    days: int = Query(30, ge=1, le=365, description="Number of days to export")
):
    """Export historical data as CSV"""
    conn = get_connection()
    cursor = conn.cursor()
    
    start_date = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")
    
    cursor.execute("""
        SELECT source, location_code, temperature_high, temperature_low, timestamp
        FROM weather_readings
        WHERE timestamp >= ?
        ORDER BY timestamp DESC
    """, (start_date,))
    
    rows = cursor.fetchall()
    conn.close()
    
    # Create CSV
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["source", "location", "temp_high", "temp_low", "timestamp"])
    
    for row in rows:
        writer.writerow(row)
    
    output.seek(0)
    
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=weather_data_{days}days.csv"}
    )


@app.get("/sources")
async def get_sources():
    """Get list of available sources and their status"""
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT source, MAX(timestamp) as last_fetch, COUNT(*) as readings
        FROM weather_readings
        GROUP BY source
    """)
    
    sources = []
    for row in cursor.fetchall():
        sources.append({
            "source": row[0],
            "last_fetch": row[1],
            "readings_count": row[2]
        })
    
    conn.close()
    
    # Add configured but not yet fetched sources
    configured = set(SOURCE_CONFIG.keys())
    fetched = {s["source"] for s in sources}
    
    for src in configured - fetched:
        sources.append({
            "source": src,
            "last_fetch": None,
            "readings_count": 0
        })
    
    return {
        "total_configured": len(SOURCE_CONFIG),
        "total_fetched": len(fetched),
        "sources": sources
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
