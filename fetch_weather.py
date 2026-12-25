"""Writes site/weather.json: hourly forecast and sun times for Vellinge, from
Open-Meteo (free, no key). Town centre, not an address, as the page is public."""
import json, os, sys, time, urllib.request

URL = ("https://api.open-meteo.com/v1/forecast?latitude=55.47&longitude=13.02"
       "&hourly=temperature_2m,precipitation,weather_code,wind_speed_10m,is_day"
       "&daily=sunrise,sunset&timezone=Europe%2FStockholm&timeformat=unixtime"
       "&wind_speed_unit=ms&forecast_days=4")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "site", "weather.json")
LAST = "https://maxsiegal.github.io/elpris/weather.json"  # our own previous forecast


def get(url):
    with urllib.request.urlopen(url, timeout=30) as r:
        return json.load(r)


for wait in (5, 15, 30, 0):
    try:
        d = get(URL)
        break
    except Exception as e:  # shared servers sometimes get "too many requests"
        print("weather:", e)
        time.sleep(wait)
else:
    old = get(LAST)
    with open(OUT, "w") as f:
        json.dump(old, f, separators=(",", ":"))
    sys.exit("using the previous forecast")
h = d["hourly"]
out = {"hours": {str(t // 3600): {"t": h["temperature_2m"][i], "mm": h["precipitation"][i],
                                  "code": h["weather_code"][i], "wind": h["wind_speed_10m"][i],
                                  "day": h["is_day"][i]} for i, t in enumerate(h["time"])},
       "sun": list(zip(d["daily"]["sunrise"], d["daily"]["sunset"]))}
with open(OUT, "w") as f:
    json.dump(out, f, separators=(",", ":"))
print("weather:", len(out["hours"]), "hours")
