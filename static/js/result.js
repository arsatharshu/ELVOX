async function load() {
  await ready;
  recordId = +$('result').dataset.id;
  const r = await api(`/api/records/${recordId}`);
  const confidence = r.confidence == null ? 'not available' : `${Math.round(r.confidence * 100)}%`;
  $('meta').textContent = `${r.filename} · ${r.status} · language: ${r.language} · model confidence: ${confidence}` +
    (r.processing ? ` · processed in ${r.processing} s` : '');
  $('text').value = r.text;
  $('words').replaceChildren();
  showWords($('words'), r.words);
  setLanguage(r.language);
  if (r.audio) {
    $('original').src = `/media/${recordId}/audio`;
    $('original').classList.remove('d-none');
  }
  $('retryRow').classList.toggle('d-none', !r.audio || r.kind !== 'upload');
  if (r.error) notify(r.error);
}
onClick('save', async () => {
  await api(`/api/records/${recordId}`, {method: 'PATCH', json: {text: $('text').value}});
  notify('Saved.', 'success');
});
onClick('retry', async () => {
  notify('Processing…', 'info');
  await api(`/api/records/${recordId}/retry`, {method: 'POST', json: {language: $('language').value}});
  await load();
  notify('Processed again.', 'success');
});
load().catch(e => notify(e.message));
