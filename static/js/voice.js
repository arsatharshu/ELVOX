let status_ = {voices: [], settings: {speed: 1}};
let recordId = null;

function fillVoices() {
  const language = $('ttsLanguage').value;
  const list = status_.voices.filter(v => v.language === language);
  $('voice').replaceChildren(...list.map(v => new Option(v.name, v.id)));
  if (!list.length) $('voice').add(new Option('No voice installed for this language', ''));
  if (list.some(v => v.id === status_.settings.voice)) $('voice').value = status_.settings.voice;
}

function setLanguage(code) {
  if (![...$('ttsLanguage').options].some(o => o.value === code)) return;
  $('ttsLanguage').value = code;
  if ($('source')) $('source').value = code;
  fillVoices();
}

async function speakText(text, language) {
  const data = await api('/api/speak', {method: 'POST', json: {
    text, language, voice: $('voice').value, speed: +$('speed').value, record_id: recordId}});
  const player = $('player');
  player.src = data.url;
  player.classList.remove('d-none');
  $('downloadVoice').href = data.url + '?download=1';
  $('downloadVoice').classList.remove('d-none');
  await player.play().catch(() => {});
  return player;
}

const ready = (async () => {
  status_ = await api('/api/status');
  $('speed').value = status_.settings.speed;
  $('speedValue').textContent = (+$('speed').value).toFixed(1);
  if ($('language')) $('language').value = status_.settings.language;
  if (status_.settings.language !== 'auto') setLanguage(status_.settings.language);
  else fillVoices();
  if ($('translatePanel') && status_.settings.translation_enabled) {
    $('translatePanel').classList.remove('d-none');
    $('target').value = 'hi';
  }
  if (!status_.settings.consent) notify('Please accept the consent statement on the Settings page before converting speech.', 'warning');
})().catch(e => notify(e.message));

$('ttsLanguage').addEventListener('change', fillVoices);
$('speed').addEventListener('input', () => $('speedValue').textContent = (+$('speed').value).toFixed(1));
onClick('speak', () => speakText($('text').value, $('ttsLanguage').value));
onClick('translate', async () => {
  const data = await api('/api/translate', {method: 'POST', json: {
    text: $('text').value, source: $('source').value, target: $('target').value, record_id: recordId}});
  $('translation').value = data.text;
});
onClick('speakTranslation', async () => {
  setLanguage($('target').value);
  await speakText($('translation').value, $('target').value);
});
