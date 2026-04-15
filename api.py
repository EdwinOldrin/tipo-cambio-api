import json
from datetime import date, timedelta
from typing import List

import requests
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

BCRP_URL = (
    "https://estadisticas.bcrp.gob.pe/estadisticas/series/api/"
    "PD04638PD-PD04640PD-PD04648PD/json/{start}/{end}/ing"
)
HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/124.0.0.0"}

app = FastAPI(title="Tipo de Cambio API", version="1.0.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET"], allow_headers=["*"])


class Rate(BaseModel):
    date: str
    currency_name: str
    iso_code: str
    buy: float
    sell: float


def fetch_rates(days_back=7):
    end = date.today()
    start = end - timedelta(days=days_back)
    url = BCRP_URL.format(start=start.strftime("%Y-%m-%d"), end=end.strftime("%Y-%m-%d"))
    try:
        r = requests.get(url, headers=HEADERS, timeout=15)
        r.raise_for_status()
    except requests.exceptions.RequestException as e:
        raise HTTPException(status_code=502, detail=str(e))
    data = json.loads(r.text)
    records = []
    for period in data.get("periods", []):
        values = period.get("values", [])
        name = period["name"]
        if len(values) >= 2 and values[0] and values[1]:
            try:
                records.append(Rate(date=name, currency_name="Dólar de N.A.", iso_code="USD",
                                    buy=float(values[0]), sell=float(values[1])))
            except (ValueError, TypeError):
                pass
        if len(values) >= 3 and values[2]:
            try:
                eur = float(values[2])
                records.append(Rate(date=name, currency_name="Euro", iso_code="EUR",
                                    buy=eur, sell=eur))
            except (ValueError, TypeError):
                pass
    return records


@app.get("/tipo-cambio", response_model=List[Rate])
def get_tipo_cambio(days: int = Query(default=7, ge=1, le=30)):
    return fetch_rates(days)


@app.get("/tipo-cambio/{iso_code}", response_model=List[Rate])
def get_by_currency(iso_code: str, days: int = Query(default=7, ge=1, le=30)):
    records = [r for r in fetch_rates(days) if r.iso_code.upper() == iso_code.upper()]
    if not records:
        raise HTTPException(status_code=404, detail=f"Moneda '{iso_code}' no encontrada")
    return records


@app.get("/health")
def health():
    return {"status": "ok"}
