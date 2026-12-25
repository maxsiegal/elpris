# Electricity price on a Kindle
`site/index.html` is the page the Kindle opens. `fetch_prices.py` fetches prices, run by GitHub Actions.
Add a repository secret called `TIBBER_TOKEN` to show your Tibber price; without it the page shows the SE4 spot price.
