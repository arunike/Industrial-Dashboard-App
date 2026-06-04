# Industrial Dashboard

A Django REST API plus React/TypeScript single-page dashboard for monitoring facilities, assets, and timestamped sensor readings.

## What Is Included

- Database schema for facilities, assets, and sensor readings in `api/models.py`
- Initial Django migration in `api/migrations/0001_initial.py`
- Seed process in `api/management/commands/seed_sensor_data.py`
- Real public sensor import from OpenAQ in `api/management/commands/import_openaq_data.py`
- REST API endpoints for facilities, readings, and dashboard summary
- React dashboard with prominent plant metrics, a live power trend chart, facility selection, asset state, loading/error states, and 10-second polling refresh

## Backend Setup

```bash
python3 -m pip install -r requirements.txt
python3 manage.py migrate
python3 manage.py runserver 8000
```

## Real Public Data

OpenAQ provides public air-quality sensor measurements. The importer maps OpenAQ locations to facilities, sensors to assets, and measurements to timestamped sensor readings.

Get a free OpenAQ API key, then run:

```bash
OPENAQ_API_KEY=your_key_here python3 manage.py import_openaq_data --city Detroit --country US --locations 3 --measurements 100
```

The importer uses a known latitude/longitude for common city names such as Detroit, Reno, Los Angeles, New York, Chicago, and Houston. For any other area, pass coordinates directly:

```bash
OPENAQ_API_KEY=your_key_here python3 manage.py import_openaq_data --city "Custom Site" --country US --coordinates 42.3314,-83.0458
```

You can import another city the same way:

```bash
OPENAQ_API_KEY=your_key_here python3 manage.py import_openaq_data --city Reno --country US
```

Or import several U.S. cities in one run:

```bash
OPENAQ_API_KEY=your_key_here python3 manage.py import_openaq_data --cities Detroit,Chicago,Houston,Los Angeles,New York --country US --locations 10 --measurements 1000
```

Imported OpenAQ metrics such as `pm25`, `pm10`, `o3`, `no2`, `co`, `temperature`, and `humidity` appear in the same dashboard cards, chart, and readings API.

For offline demos only, you can still generate synthetic plant data:

```bash
python3 manage.py seed_sensor_data --clear
```

API endpoints:

- `GET /api/facilities/`
- `GET /api/facilities/<id>/`
- `GET /api/readings/?facility=<id>&asset=<id>&metric=power_consumption&start=<iso>&end=<iso>`
- `GET /api/dashboard/summary/?facility=<id>`

## Frontend Setup

```bash
npm install
npm run dev
```

The frontend expects the API at `http://localhost:8000/api`. Override it with:

```bash
VITE_API_BASE_URL=http://localhost:8000/api npm run dev
```

## Verification

```bash
python3 manage.py test api
npm run build
```
