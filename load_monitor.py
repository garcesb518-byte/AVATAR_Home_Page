"""Read-only forecast classification using the forecasting tab's historical shape."""
from functools import lru_cache
from load_control import SimulatedLoad, ControlError
from forecast_contract import EASTERN, instant

AVERAGE_BAND_PERCENT = 5.0


@lru_cache(maxsize=16)
def historical_reference(day):
    from avatar_load_forecasting import create_proxy_forecast
    from forecast_pipeline import BASELINE_DAILY_ENERGY_MWH
    result = create_proxy_forecast(BASELINE_DAILY_ENERGY_MWH, day)
    return {ts.isoformat(): float(row['forecast_kw']) for ts, row in result.forecast.iterrows()}


def classify(value, baseline):
    import math
    if any(isinstance(x, bool) or not isinstance(x, (int, float)) or not math.isfinite(x) for x in (value, baseline)) or value < 0 or baseline <= 0:
        raise ValueError('Comparison requires finite nonnegative load and positive reference.')
    difference = (value / baseline - 1) * 100
    label = ('Above average load' if value > baseline * 1.05 else
             'Below average load' if value < baseline * 0.95 else 'Average load')
    return label, difference


class LoadMonitor(SimulatedLoad):
    """Reuse validated forecast cache and replay clock, never switch a load."""
    def __init__(self, clock=None, cache_path=None):
        super().__init__(clock, cache_path)
        self.mode = 'automatic'
        self.events = []
        self._event('Historical load monitor started; no relay switching.')
        self.tick()

    def comparison(self):
        data, row, quality = self._selection(self._time())
        result = {'load_label': 'Load unavailable', 'historical_reference_kw': None,
                  'difference_percent': None, 'average_band_percent': AVERAGE_BAND_PERCENT,
                  'reference_source': 'Bartley historical median hourly shape (weekday/weekend), scaled to the campus baseline; not a measured campus hourly mean.',
                  'reference_period': '2025-12-25 through 2026-10-22',
                  'fallback_used': bool(data and (data.get('fallback_used') or data.get('forecast_type') == 'temporary_proxy'))}
        if not self.connected:
            result['load_label'] = 'Monitor disconnected'
        elif self.mode == 'manual':
            result['load_label'] = 'Monitoring paused'
        elif row is None:
            result['load_label'] = {'waiting_for_interval': 'Waiting for forecast interval', 'stale': 'Forecast expired', 'unavailable': 'Load unavailable'}[quality]
            if self.mode == 'replay' and self._time() >= self.replay_end:
                result['load_label'] = 'Replay complete'
        else:
            start = instant(row['interval_start']).astimezone(EASTERN)
            try:
                baseline = historical_reference(start.date().isoformat())[start.isoformat()]
                label, difference = classify(row['value'], baseline)
                result.update(load_label=label, historical_reference_kw=baseline, difference_percent=difference)
            except (ValueError, KeyError, OSError):
                result['load_label'] = 'Historical reference unavailable'
        return result

    def tick(self):
        with self.lock:
            comparison = self.comparison()
            self.reason = comparison['load_label']
            if comparison['historical_reference_kw'] is not None:
                self.reason += f"; {comparison['difference_percent']:+.1f}% versus the same-hour historical-profile reference."

    def command(self, body):
        if not isinstance(body, dict) or body.get('action') not in ('mode', 'connection'):
            raise ControlError('Read-only monitor: use mode or connection; relay commands are disabled.')
        return super().command(body)

    def status(self):
        with self.lock:
            self.tick()
            result = super().status()
            for key in ('simulated_state', 'commanded_state', 'illustrative_load_w', 'rules'):
                result.pop(key, None)
            result.update(self.comparison())
            result['monitor_only'] = True
            return result
