let recorder, blob, sentences = [], index = 0;

async function refresh() {
  const data = await api(`/api/dataset?language=${$('language').value}&speaker=${encodeURIComponent($('speaker').value)}`);
  sentences = data.prompts.filter(p => !data.done.includes(p));
  index = 0;
  $('sentence').value = sentences[0] || '';
  $('sentence').placeholder = 'Type the sentence you will read.';
  $('counts').replaceChildren(...Object.entries(data.counts).map(([speaker, n]) => {
    const row = document.createElement('p');
    row.textContent = `${speaker}: ${n} recordings `;
    const button = document.createElement('button');
    button.className = 'btn btn-outline-danger btn-sm';
    button.textContent = 'Withdraw and delete';
    button.onclick = async () => {
      if (!confirm(`Delete every recording of ${speaker}?`)) return;
      await api(`/api/dataset/${speaker}`, {method: 'DELETE'}).catch(e => notify(e.message));
      refresh();
    };
    row.append(button);
    return row;
  }));
}

onClick('skip', async () => { index++; $('sentence').value = sentences[index] || ''; });
$('record').addEventListener('click', async () => {
  if (!$('consentData').checked) return notify('Tick the consent box first.');
  try {
    const stream = await navigator.mediaDevices.getUserMedia({audio: {echoCancellation: false, noiseSuppression: false}});
    const chunks = [];
    recorder = new MediaRecorder(stream);
    recorder.ondataavailable = e => chunks.push(e.data);
    recorder.onstop = () => {
      stream.getTracks().forEach(t => t.stop());
      blob = new Blob(chunks, {type: recorder.mimeType});
      $('clip').src = URL.createObjectURL(blob);
      $('clip').classList.remove('d-none');
      $('keep').classList.remove('d-none');
    };
    recorder.start();
    $('record').disabled = true; $('stop').disabled = false;
  } catch (e) { notify('Microphone is not available.'); }
});
$('stop').addEventListener('click', () => {
  recorder.stop();
  $('record').disabled = false; $('stop').disabled = true;
});
onClick('keep', async () => {
  const form = new FormData();
  form.append('audio', blob, 'clip');
  form.append('speaker', $('speaker').value);
  form.append('language', $('language').value);
  form.append('transcript', $('sentence').value);
  form.append('recording_type', $('type').value);
  form.append('consent', $('consentData').checked ? 'yes' : 'no');
  await api('/api/dataset', {method: 'POST', body: form});
  $('clip').classList.add('d-none'); $('keep').classList.add('d-none');
  notify('Recording saved.', 'success');
  await refresh();
});
['language', 'speaker'].forEach(id => $(id).addEventListener('change', () => refresh().catch(e => notify(e.message))));
refresh().catch(e => notify(e.message));
