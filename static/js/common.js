const $ = id => document.getElementById(id);

function notify(message, type = 'danger') {
  const box = $('alert');
  box.textContent = message;
  box.className = `alert alert-${type}`;
  box.scrollIntoView({block: 'nearest'});
}

async function api(url, options = {}) {
  options.headers = {'X-ELVox': '1', ...(options.headers || {})};
  if (options.json !== undefined) {
    options.headers['Content-Type'] = 'application/json';
    options.body = JSON.stringify(options.json);
  }
  const response = await fetch(url, options);
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error || `Request failed (${response.status}).`);
  return data;
}

// Run a button action with a disabled state and visible errors.
function onClick(id, action) {
  const button = $(id);
  if (!button) return;
  button.addEventListener('click', async event => {
    event.preventDefault();
    button.disabled = true;
    try { await action(); } catch (error) { notify(error.message); }
    button.disabled = false;
  });
}

function showWords(box, words) {
  for (const w of words) {
    const span = document.createElement('span');
    span.textContent = w.word;
    span.className = w.probability < 0.55 ? 'uncertain' : 'word';
    span.title = `Confidence ${Math.round(w.probability * 100)}%`;
    box.append(span, ' ');
  }
}
