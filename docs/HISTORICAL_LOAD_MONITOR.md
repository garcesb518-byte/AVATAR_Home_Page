# Historical load labels

Update your local project from main, stop the old server with Ctrl+C, and run
`python server.py` again. Open http://127.0.0.1:8000/load-forecasting.
Existing environment setup and requirements are unchanged.

The default backend is now a read-only LoadMonitor, not an ON/OFF controller.
Current time mode starts automatically. A newly fetched next-day forecast does
not describe today: choose Replay forecast to see tomorrow's labels immediately.
Replay advances one forecast hour every 30 seconds. Pause stops classification.

Each hourly prediction is compared with create_proxy_forecast's corresponding
Eastern-time hour and weekday/weekend historical Bartley profile, using the shared
BASELINE_DAILY_ENERGY_MWH campus anchor. It is NOT compared with tomorrow's own
average. The historical profile uses median normalized hourly shares from
2025-12-25 through 2026-10-22, scaled to the campus anchor. It is not a measured
campus-wide hourly arithmetic mean. DST days retain 23/25 intervals.

- Average load: 95% through 105% of reference, inclusive.
- Above average load: greater than 105%.
- Below average load: less than 95%.

The 5% band is a display tolerance, not an inferred statistical confidence range.
Static fallback predictions match this reference, so Average load is expected;
the UI explicitly warns when fallback is active. Missing, expired or disconnected
data do not receive a load classification. No physical relay commands are sent.
The older SimulatedLoad class remains for compatibility/testing but server.py
defaults to LoadMonitor and rejects set_load/configure commands.

Tests: `python -m unittest discover -s tests -v`.
