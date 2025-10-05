# 🚀 AirFlow Quick Start Guide

## Immediate Setup (3 Commands)

```bash
# 1. Create virtual environment and install dependencies
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt

# 2. Start the Flask server
python backend/app.py

# 3. Open browser
# Navigate to: http://localhost:5000
```

## What You'll See

1. **Interactive map** centered on San Francisco
2. Click **"Refresh Data"** button (top left)
   - Ingests 24 hours of mock TEMPO satellite + ground station data
   - Trains machine learning model
   - Displays ~2400 observations on map (~15 seconds)
3. **Use the time slider** to view different hours
4. **Click anywhere on the map** to get 6-hour air quality forecast
5. **Toggle heatmap** to show/hide PM2.5 intensity overlay

## API Testing

```bash
# Health check
curl http://localhost:5000/health

# Ingest data
curl -X POST http://localhost:5000/ingest \
  -H "Content-Type: application/json" \
  -d '{"center": [37.7749, -122.4194], "hours": 24}'

# Train model
curl -X POST http://localhost:5000/train

# Get forecast
curl "http://localhost:5000/predict?lat=37.7749&lon=-122.4194"
```

## Running Tests

```bash
source venv/bin/activate
pytest tests/ -v
```

**Expected:** All 8 tests pass ✓

## Docker Alternative

```bash
# Build
docker build -t airflow-demo .

# Run
docker run -p 5000:5000 airflow-demo

# Open http://localhost:5000
```

## Using Real NASA APIs

See `TODO_REAL_API.md` for detailed instructions.

**Summary:**
1. Get credentials from https://urs.earthdata.nasa.gov/ and https://docs.airnowapi.org/
2. Copy `.env.example` to `.env` and add your credentials
3. Set `DEMO_MODE=0` in `.env`
4. Implement the API stubs in `backend/pipeline/ingest_*.py` files

## Project Structure

```
backend/
  app.py              # Flask server (run this)
  config.py           # Configuration
  pipeline/           # Data processing
    ingest_tempo.py   # TEMPO satellite data
    ingest_ground.py  # Ground station data
    fuse.py           # Data fusion
    train_model.py    # ML training
    utils.py          # Helper functions
  data/               # Generated data (gitignored)
  models/             # Trained models (gitignored)

frontend/
  index.html          # Main UI
  static/
    js/main.js        # Frontend logic
    css/styles.css    # Styling

tests/
  test_api.py         # API tests

scripts/
  run_local.sh        # Setup script
  package_for_submission.sh  # Create submission package
```

## Troubleshooting

### ModuleNotFoundError
```bash
# Make sure virtual environment is activated
source venv/bin/activate
pip install -r requirements.txt
```

### Port 5000 already in use
```bash
# Kill existing process
lsof -ti:5000 | xargs kill -9

# Or change port in backend/app.py (line 281)
app.run(host='0.0.0.0', port=5001)
```

### Map tiles not loading
- Requires internet connection for OpenStreetMap tiles
- Check browser console for errors

## Next Steps

1. ✅ **Basic demo**: Use mock data (default)
2. 🔌 **Real APIs**: Follow `TODO_REAL_API.md`
3. 🚀 **Deploy**: Use Docker or deploy to cloud
4. 📊 **Extend**: Add more pollutants, regions, or models

## Support

- **Full documentation**: See `README.md`
- **Pitch materials**: See `pitch.md` and `2_minute_pitch.txt`
- **Demo recording**: See `demo-recording-steps.txt`

---

**Built for NASA Space Apps Challenge 2025** 🛰️🌍
