import json
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

FRANKFURTER_URL = "https://api.frankfurter.dev/v2/rates?base=USD"
FAWAZ_PRIMARY = "https://cdn.jsdelivr.net/npm/@fawazahmed0/currency-api@latest/v1/currencies/usd.min.json"
FAWAZ_FALLBACK = "https://latest.currency-api.pages.dev/v1/currencies/usd.min.json"


def fetch_json(url: str, timeout: int = 20):
    req = urllib.request.Request(url, headers={"User-Agent": "KaltrikRatesBot/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def load_fawaz() -> dict[str, float]:
    for url in (FAWAZ_PRIMARY, FAWAZ_FALLBACK):
        try:
            data = fetch_json(url)
            raw = data.get("usd", {})
            return {
                k.upper(): float(v)
                for k, v in raw.items()
                if isinstance(v, (int, float)) and v > 0 and 2 <= len(k) <= 5
            }
        except Exception:
            continue
    return {}


def load_frankfurter() -> dict[str, float]:
    try:
        data = fetch_json(FRANKFURTER_URL)
        rates = {}
        if isinstance(data, list):
            for item in data:
                quote = item.get("quote")
                rate = item.get("rate")
                if quote and isinstance(rate, (int, float)) and rate > 0:
                    rates[quote.upper()] = float(rate)
        elif isinstance(data, dict) and isinstance(data.get("rates"), dict):
            for k, v in data["rates"].items():
                if isinstance(v, (int, float)) and v > 0:
                    rates[k.upper()] = float(v)
        return rates
    except Exception:
        return {}


def main():
    # Start with broad global coverage (160+ currencies + XAU/XAG), then overlay central-bank rates
    merged = load_fawaz()
    central_bank = load_frankfurter()
    merged.update(central_bank)
    merged["USD"] = 1.0

    if len(merged) < 50:
        raise RuntimeError(f"Sanity check failed: only {len(merged)} rates fetched")

    # Round cleanly to keep payload tiny (~4-5 KB) while preserving precision for metals/crypto
    compact_rates = {
        code: (round(val, 8) if val < 0.01 else round(val, 6))
        for code, val in sorted(merged.items())
    }

    output = {
        "base": "USD",
        "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": "frankfurter+exchange-api",
        "rates": compact_rates,
    }

    out_path = Path("public/rates.min.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps(output, separators=(",", ":"), ensure_ascii=True),
        encoding="utf-8",
    )
    print(f"Wrote {len(compact_rates)} rates to {out_path} ({out_path.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
