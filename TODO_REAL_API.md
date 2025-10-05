# Real API Integration Guide

This document provides instructions for replacing mock data with real NASA TEMPO and AirNow APIs.

---

## Part 1: NASA TEMPO / Earthdata

### Get Credentials
1. Register at https://urs.earthdata.nasa.gov/
2. Save username and password

### Configure Authentication
Add to `.env`:
```bash
NASA_EARTHDATA_USER=your_username
NASA_EARTHDATA_PASS=your_password
DEMO_MODE=0
```

### Implement Real API
**File**: `backend/pipeline/ingest_tempo.py`

The `fetch_tempo_real()` function needs implementation:

1. **Find TEMPO granules** via CMR API:
   - Endpoint: `https://cmr.earthdata.nasa.gov/search/granules.json`
   - Collection: `TEMPO_NO2_L2` (verify current name)
   - Filter by time and bounding box

2. **Download NetCDF files** using OPeNDAP or HTTPS
   - Install: `pip install xarray netCDF4 pydap`
   - Open with: `xr.open_dataset(url)`

3. **Extract variables**:
   - `latitude`, `longitude` (2D arrays)
   - `no2_column_density` (or similar)
   - `time`, quality flags

4. **Convert to internal format** (see mock_tempo_data structure)

**Resources**:
- TEMPO Data Access: https://tempo.si.edu/data.html
- Earthdata Search: https://search.earthdata.nasa.gov/
- CMR API Docs: https://cmr.earthdata.nasa.gov/search/site/docs/search/api.html

---

## Part 2: AirNow API

### Get API Key
1. Request at https://docs.airnowapi.org/account/request/
2. Receive key via email (~1 hour)

### Configure
Add to `.env`:
```bash
AIRNOW_KEY=your_api_key_here
```

### Implement Real API
**File**: `backend/pipeline/ingest_ground.py`

The `fetch_airnow_real()` function needs:

1. **Query current observations**:
   ```
   GET https://www.airnowapi.org/aq/observation/latLong/current/
   Params: latitude, longitude, distance=25, API_KEY
   ```

2. **Grid search strategy**: Query multiple lat/lon points to cover bounding box

3. **Parse response**:
   ```json
   {
     "ParameterName": "PM2.5",
     "Value": 18.5,
     "AQI": 66,
     "Latitude": 37.7749,
     "Longitude": -122.4194
   }
   ```

4. **Handle rate limits**: 500 requests/hour

**Resources**:
- AirNow API Docs: https://docs.airnowapi.org/

---

## Testing Real APIs

```bash
# Test TEMPO
python backend/pipeline/ingest_tempo.py

# Test AirNow
python backend/pipeline/ingest_ground.py

# Test full pipeline
python backend/app.py
# Then: curl -X POST http://localhost:5000/ingest
```

---

## Code Templates

Complete code templates with error handling, retry logic, and caching are in the stub functions. Search for `raise NotImplementedError` and replace with actual HTTP requests using the patterns shown in comments.

For questions, see NASA Earthdata forum or AirNow support.
