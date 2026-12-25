let socket, context, stream, node, paused = false, queue = Promise.resolve();

function setState(text, recording) {
  $('state').textContent = text;
  $('dot').classList.toggle('on', recording);
}

function release() {
  node?.disconnect();
  stream?.getTracks().forEach(t => t.stop());
  context?.close();
  node = stream = context = null;
  $('level').style.width = '0';
  $('stop').disabled = true;
}

function finish(text) {
  release();
  if (socket) socket.onerror = socket.onclose = socket.onmessage = null;
  socket?.close();
  socket = null;
  $('start').disabled = false;
  setState(text, false);
}

// Sentences are spoken one at a time; the microphone is ignored meanwhile.
function autoSpeak(text, language) {
  queue = queue.then(async () => {
    paused = true;
    try {
      setLanguage(language);
      const player = await speakText(text, $('ttsLanguage').value);
      if (!player.paused) await new Promise(done => ['ended', 'pause', 'error'].forEach(e => player.addEventListener(e, done, {once: true})));
      await new Promise(done => setTimeout(done, 400));
    } catch (error) { notify(error.message); }
    paused = false;
  });
}

function onMessage(event) {
  const m = JSON.parse(event.data);
  if (m.type === 'partial') $('partial').textContent = m.text + ' …';
  if (m.type === 'final') {
    $('partial').textContent = '';
    $('text').value = `${$('text').value} ${m.text}`.trim();
    showWords($('words'), m.words);
    $('latency').textContent = `Measured delay from end of speech to text: ${m.latency} s`;
    setLanguage(m.language);
    if ($('autoSpeak').checked) autoSpeak(m.text, m.language);
  }
  if (m.type === 'done') {
    finish('Finished');
    if (m.id) {
      recordId = m.id;
      $('saved').href = `/result/${m.id}`;
      $('saved').classList.remove('d-none');
      api(`/api/records/${m.id}`, {method: 'PATCH', json: {text: $('text').value}});
    } else notify('No speech was recognized.', 'warning');
  }
  if (m.type === 'error') { notify(m.message); finish('Error'); }
}

async function start() {
  await ready;
  if (!navigator.mediaDevices) throw new Error('Microphone access needs http://localhost or HTTPS.');
  $('text').value = ''; $('words').replaceChildren(); recordId = null;
  $('saved').classList.add('d-none');
  const audio = {echoCancellation: true, noiseSuppression: false, channelCount: 1};
  if (status_.settings.microphone) audio.deviceId = status_.settings.microphone;
  try {
    stream = await navigator.mediaDevices.getUserMedia({audio});
  } catch (e) {
    throw new Error('Microphone permission was not granted, or no microphone was found.');
  }
  context = new AudioContext();
  await context.audioWorklet.addModule('/static/js/pcm-worklet.js');
  socket = new WebSocket(`${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/ws/live`);
  socket.binaryType = 'arraybuffer';
  socket.onmessage = onMessage;
  socket.onerror = () => { notify('Live connection failed.'); finish('Error'); };
  socket.onclose = () => { if (socket) finish('Connection closed'); };
  await new Promise((done, fail) => { socket.onopen = done; socket.addEventListener('error', fail); });
  socket.send(JSON.stringify({type: 'start', language: $('language').value}));
  node = new AudioWorkletNode(context, 'pcm');
  node.port.onmessage = ({data}) => {
    $('level').style.width = `${Math.min(100, data.level * 400)}%`;
    if (!paused && socket?.readyState === 1) socket.send(data.pcm);
    else if (paused && socket?.readyState === 1) socket.send(new ArrayBuffer(data.pcm.byteLength));
  };
  context.createMediaStreamSource(stream).connect(node);
  setState('Recording. Speak now.', true);
  $('stop').disabled = false;
}

$('start').addEventListener('click', async () => {
  $('start').disabled = true;
  try { await start(); } catch (error) { notify(error.message || 'Could not start.'); finish('Ready'); }
});
$('stop').addEventListener('click', () => {
  release();
  setState('Processing the last words…', false);
  socket?.send(JSON.stringify({type: 'stop'}));
});
