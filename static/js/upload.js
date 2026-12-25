$('file').addEventListener('change', () => {
  const file = $('file').files[0];
  if (!file) return;
  $('preview').src = URL.createObjectURL(file);
  $('preview').classList.remove('d-none');
});
$('form').addEventListener('submit', async event => {
  event.preventDefault();
  const file = $('file').files[0];
  if (!/\.(wav|mp3|m4a)$/i.test(file.name)) return notify('Only WAV, MP3 and M4A files are accepted.');
  if (file.size > 25 * 1024 * 1024) return notify('The file is larger than 25 MB.');
  const form = new FormData();
  form.append('audio', file);
  form.append('language', $('language').value);
  $('go').disabled = true;
  $('busy').classList.remove('d-none');
  try {
    const data = await api('/api/upload', {method: 'POST', body: form});
    location.href = `/result/${data.id}`;
  } catch (error) {
    notify(error.message);
    $('go').disabled = false;
    $('busy').classList.add('d-none');
  }
});
api('/api/status').then(s => {
  $('language').value = s.settings.language;
  if (!s.settings.consent) notify('Please accept the consent statement on the Settings page first.', 'warning');
}).catch(e => notify(e.message));
