const checks = ['consent', 'noise_reduction', 'translation_enabled', 'keep_audio'];
const values = ['language', 'voice', 'speed', 'vad', 'microphone'];

(async () => {
  const s = await api('/api/status');
  $('voice').add(new Option('Automatic', ''));
  s.voices.forEach(v => $('voice').add(new Option(v.name, v.id)));
  const devices = await navigator.mediaDevices?.enumerateDevices() || [];
  devices.filter(d => d.kind === 'audioinput' && d.deviceId).forEach((d, i) =>
    $('microphone').add(new Option(d.label || `Microphone ${i + 1}`, d.deviceId)));
  checks.forEach(k => $(k).checked = s.settings[k]);
  values.forEach(k => $(k).value = s.settings[k]);
})().catch(e => notify(e.message));

onClick('saveSettings', async () => {
  const data = {};
  checks.forEach(k => data[k] = $(k).checked);
  values.forEach(k => data[k] = $(k).value);
  data.speed = +data.speed || 1;
  await api('/api/settings', {method: 'POST', json: data});
  notify('Settings saved.', 'success');
});
onClick('deleteAll', async () => {
  if (!confirm('Delete ALL history and audio? This cannot be undone.')) return;
  await api('/api/records', {method: 'DELETE'});
  notify('All history and audio deleted.', 'success');
});
