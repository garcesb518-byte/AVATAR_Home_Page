/* Labels are computed by Python, not by browser thresholds. */
(() => {
 const panel = document.querySelector('#load-control');
 if (!panel) return;
 const base = document.querySelector('meta[name="avatar-control-url"]')?.content?.replace(/\/$/, '');
 const text = (id, value) => { document.getElementById(id).textContent = value; };
 const buttons = [...panel.querySelectorAll('button[data-mode]')];
 const eastern = value => new Intl.DateTimeFormat('en-US', {timeZone:'America/New_York',dateStyle:'medium',timeStyle:'short'}).format(new Date(value));
 let busy = false;
 if (base === undefined || base === 'disabled') {
   document.getElementById('control-local-setup').hidden = false;
   text('control-connection', 'Local Python backend required');
   text('control-message', 'Run the updated project locally to see historical load labels.');
   return;
 }
 async function request(body) {
   const response = await fetch(base + (body ? '/api/command' : '/api/status'), {
     method:body ? 'POST':'GET', cache:'no-store', signal:AbortSignal.timeout(12000),
     ...(body ? {headers:{'Content-Type':'application/json'},body:JSON.stringify(body)} : {})
   });
   const data = await response.json();
   if (!response.ok || data.status === 'error') throw new Error(data.message || 'Backend request failed');
   if (!data.monitor_only) throw new Error('Update your local project and restart python server.py to enable historical labels.');
   return data;
 }
 function show(data) {
   text('control-connection', data.connected ? 'Python monitor connected' : 'Monitor disconnected');
   text('control-state', data.load_label);
   text('control-value', data.active_interval ? data.active_interval.value.toFixed(1)+' kW' : 'No active interval');
   text('control-reference', data.historical_reference_kw == null ? 'Unavailable' : data.historical_reference_kw.toFixed(1)+' kW');
   text('control-difference', data.difference_percent == null ? 'Unavailable' : (data.difference_percent >= 0 ? '+' : '')+data.difference_percent.toFixed(1)+'%');
   text('control-mode', data.mode === 'replay' ? 'FORECAST REPLAY · 120×' : data.mode === 'manual' ? 'PAUSED' : 'CURRENT TIME');
   text('control-clock', eastern(data.effective_time));
   text('control-interval', data.active_interval ? eastern(data.active_interval.interval_start)+' to '+eastern(data.active_interval.interval_end) : 'No forecast interval covers the selected time.');
   text('control-decision', data.reason);
   text('control-source', data.reference_source+' Historical period: '+data.reference_period+'.');
   text('control-warning', [data.fallback_used ? 'Static fallback forecast is active. It follows the reference profile, so Average load is expected; this is not a live measurement.' : '',data.source_error ? 'Forecast fetch failed. '+(data.using_cached_forecast ? 'Using an unexpired cached interval.' : 'No valid cached interval.') : ''].filter(Boolean).join(' '));
   buttons.forEach(button => {button.disabled = busy || !data.connected || (button.dataset.mode === 'replay' && !data.cached_forecast_count);button.setAttribute('aria-pressed',String(button.dataset.mode === data.mode));});
   text('control-message','Labels are calculated by Python using the historical reference. No ON/OFF commands are issued.');
 }
 function failed(error) {
   text('control-state','Load unavailable');
   ['control-value','control-reference','control-difference'].forEach(id=>text(id,'Unavailable'));
   text('control-connection','Backend unavailable');
   text('control-message',error.message);
   buttons.forEach(button=>button.disabled=true);
 }
 buttons.forEach(button=>button.addEventListener('click',async()=>{
   busy=true; buttons.forEach(b=>b.disabled=true);
   try {const data=await request({action:'mode',mode:button.dataset.mode});busy=false;show(data);}
   catch(error){busy=false;failed(error);}
 }));
 async function poll(){if(!busy){try{show(await request());}catch(error){failed(error);}}setTimeout(poll,2000);}
 poll();
})();

