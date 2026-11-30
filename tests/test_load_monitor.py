import unittest
from datetime import datetime, timedelta
from unittest.mock import patch
from forecast_contract import UTC, EASTERN, LOCATION
from load_monitor import LoadMonitor, classify, historical_reference
from load_control import ControlError


class MonitorTests(unittest.TestCase):
    def test_boundaries(self):
        for value, label in [(94.9,'Below average load'),(95,'Average load'),(100,'Average load'),(105,'Average load'),(105.1,'Above average load')]:
            self.assertEqual(classify(value,100)[0], label)
        for value in [float('nan'),float('inf'),-1,True]:
            with self.assertRaises(ValueError): classify(value,100)
        with self.assertRaises(ValueError): classify(1,0)

    def test_monitor_replay_and_no_switch(self):
        now = datetime(2026,11,30,12,tzinfo=UTC)
        monitor = LoadMonitor(lambda: now)
        start = datetime(2026,12,1,tzinfo=EASTERN)
        rows = [{'interval_start':(start+timedelta(hours=i)).isoformat(),'interval_end':(start+timedelta(hours=i+1)).isoformat(),'value':v} for i,v in enumerate([90,100,110])]
        data = {'status':'success','forecast_type':'trained_model','location_id':LOCATION,'unit':'kW','timezone':'America/New_York','generated_at':now.isoformat(),'valid_until':rows[-1]['interval_end'],'predictions':rows}
        monitor.ingest(data)
        self.assertEqual(monitor.status()['load_label'],'Waiting for forecast interval')
        refs = {row['interval_start']:100 for row in rows}
        with patch('load_monitor.historical_reference',return_value=refs), patch.object(monitor,'_switch',side_effect=AssertionError('Must not switch')):
            self.assertEqual(monitor.command({'action':'mode','mode':'replay'})['load_label'],'Below average load')
            now += timedelta(seconds=30)
            self.assertEqual(monitor.status()['load_label'],'Average load')
            now += timedelta(seconds=30)
            self.assertEqual(monitor.status()['load_label'],'Above average load')
            now += timedelta(seconds=30)
            self.assertEqual(monitor.status()['load_label'],'Replay complete')
            self.assertNotIn('simulated_state',monitor.status())
        with self.assertRaises(ControlError): monitor.command({'action':'set_load','state':'OFF'})
        monitor.command({'action':'connection','connected':False})
        self.assertEqual(monitor.status()['load_label'],'Monitor disconnected')

    def test_reference_uses_shared_profile_and_dst(self):
        from avatar_load_forecasting import create_proxy_forecast
        for day,count in [('2026-03-08',23),('2026-11-01',25),('2026-11-30',24)]:
            reference = historical_reference(day)
            self.assertEqual(len(reference),count)
            self.assertAlmostEqual(sum(reference.values()),104000)
            expected = create_proxy_forecast(forecast_date=day)
            for ts,row in expected.forecast.iterrows():
                self.assertAlmostEqual(reference[ts.isoformat()],row['forecast_kw'])

    def test_default_api_monitor(self):
        from server import create_app
        client=create_app().test_client()
        self.assertTrue(client.get('/api/status').get_json()['monitor_only'])
        self.assertEqual(client.post('/api/command',json={'action':'set_load','state':'ON'}).status_code,400)
        page=client.get('/load-forecasting').get_data(as_text=True)
        self.assertIn('control-reference',page)
        self.assertNotIn('Turn ON (manual)',page)

if __name__ == '__main__': unittest.main()
