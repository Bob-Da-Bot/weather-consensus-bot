"""
Database models and schema for Weather Consensus Bot
Uses SQLite for simplicity and zero-configuration storage
"""

import sqlite3
from datetime import datetime
from pathlib import Path

DB_PATH = Path(__file__).parent / "weather_data.db"


def init_db():
    """Initialize the database with required tables"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Weather readings from each source
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS weather_readings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source TEXT NOT NULL,
            location_code TEXT NOT NULL DEFAULT 'EGLC',
            temperature_high REAL NOT NULL,
            temperature_low REAL,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
            fetched_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(source, location_code, timestamp)
        )
    """)
    
    # Index for efficient queries
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_readings_source_time 
        ON weather_readings(source, timestamp)
    """)
    
    # Daily consensus records (aggregated)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS daily_consensus (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            date DATE NOT NULL UNIQUE,
            avg_high REAL,
            min_high REAL,
            max_high REAL,
            source_count INTEGER,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    """)
    
    # API configuration storage
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS api_configs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source TEXT NOT NULL UNIQUE,
            api_key TEXT,
            enabled BOOLEAN DEFAULT 1,
            last_fetched DATETIME,
            last_status TEXT
        )
    """)
    
    conn.commit()
    conn.close()
    print(f"Database initialized at: {DB_PATH}")


def get_connection():
    """Get a database connection"""
    return sqlite3.connect(DB_PATH)


def store_reading(source: str, temp_high: float, temp_low: float = None, location: str = "EGLC"):
    """Store a weather reading from a source"""
    conn = get_connection()
    cursor = conn.cursor()
    
    try:
        cursor.execute("""
            INSERT INTO weather_readings (source, location_code, temperature_high, temperature_low)
            VALUES (?, ?, ?, ?)
        """, (source, location, temp_high, temp_low))
        conn.commit()
        return cursor.lastrowid
    except sqlite3.IntegrityError:
        # Already exists for this hour, update instead
        cursor.execute("""
            UPDATE weather_readings 
            SET temperature_high = ?, temperature_low = ?, fetched_at = CURRENT_TIMESTAMP
            WHERE source = ? AND location_code = ? 
            AND strftime('%Y-%m-%d %H', timestamp) = strftime('%Y-%m-%d %H', 'now')
        """, (temp_high, temp_low, source, location))
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()


def get_latest_readings() -> list[dict]:
    """Get the most recent reading from each source"""
    conn = get_connection()
    cursor = conn.cursor()
    
    cursor.execute("""
        SELECT source, location_code, temperature_high, temperature_low, timestamp
        FROM weather_readings r1
        WHERE timestamp = (
            SELECT MAX(timestamp) 
            FROM weather_readings r2 
            WHERE r2.source = r1.source
        )
        ORDER BY source
    """)
    
    results = []
    for row in cursor.fetchall():
        results.append({
            "source": row[0],
            "location": row[1],
            "temp_high": row[2],
            "temp_low": row[3],
            "timestamp": row[4]
        })
    
    conn.close()
    return results


def get_consensus() -> dict:
    """Calculate consensus (average) temperature from latest readings"""
    readings = get_latest_readings()
    
    if not readings:
        return {"error": "No readings available"}
    
    highs = [r["temp_high"] for r in readings if r["temp_high"]]
    
    return {
        "avg_high": round(sum(highs) / len(highs), 1) if highs else None,
        "min_high": min(highs) if highs else None,
        "max_high": max(highs) if highs else None,
        "source_count": len(highs),
        "sources": [r["source"] for r in readings if r["temp_high"]],
        "timestamp": datetime.now().isoformat()
    }


if __name__ == "__main__":
    init_db()
