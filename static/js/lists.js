function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function card(r) {
  const box = el('div', '', 'card p-3 mb-3');
  box.append(el('h2', r.filename, 'h6'),
    el('p', `${new Date(r.created).toLocaleString()} · ${r.status}`, 'text-muted mb-1'),
    el('p', r.text || r.error || ''));
  for (const kind of ['audio', 'generated']) {
    if (!r[kind]) continue;
    box.append(el('small', kind === 'audio' ? 'Original' : 'Generated voice'));
    const player = el('audio');
    player.controls = true; player.preload = 'none';
    player.src = `/media/${r.id}/${kind}`;
    box.append(player);
  }
  const row = el('div', '', 'd-flex gap-2 mt-2');
  const open = el('a', 'Open', 'btn btn-outline-dark');
  open.href = `/result/${r.id}`;
  const remove = el('button', 'Delete', 'btn btn-outline-danger');
  remove.onclick = async () => {
    if (!confirm('Delete this record and its audio?')) return;
    await api(`/api/records/${r.id}`, {method: 'DELETE'}).catch(e => notify(e.message));
    location.reload();
  };
  row.append(open, remove);
  box.append(row);
  return box;
}

(async () => {
  const records = await api('/api/records');
  if ($('total')) $('total').textContent = (await api('/api/status')).total;
  if ($('recent')) {
    for (const r of records.slice(0, 5)) {
      const link = el('a', `${r.filename}: ${r.text.slice(0, 80)}`, 'list-group-item list-group-item-action');
      link.href = `/result/${r.id}`;
      $('recent').append(link);
    }
    if (!records.length) $('recent').append(el('p', 'No conversions yet.', 'text-muted'));
  }
  if ($('history')) {
    $('history').append(...records.map(card));
    if (!records.length) $('history').append(el('p', 'No history yet.', 'text-muted'));
  }
})().catch(e => notify(e.message));

onClick('deleteAll', async () => {
  if (!confirm('Delete ALL history and audio? This cannot be undone.')) return;
  await api('/api/records', {method: 'DELETE'});
  location.reload();
});
