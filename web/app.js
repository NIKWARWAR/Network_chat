const $ = id => document.getElementById(id);
let selected = '';
let peers = [];
let messages = [];
let pending = null;
const unread = new Set();
const drafts = new Map();

function element(tag, text) {
  const node = document.createElement(tag);
  node.textContent = text;
  return node;
}

function showPeople() {
  $('online').textContent = 'В сети · ' + peers.length;
  const people = new Map(peers.map(p => [p.id, p]));
  for (const msg of messages) {
    if (!people.has(msg.id)) people.set(msg.id, msg);
  }
  const list = $('people');
  list.replaceChildren();
  if (!people.size) list.append(element('p', 'Пока никого нет в сети.'));
  for (const person of people.values()) {
    const button = element('button', person.name + (unread.has(person.id) ? ' • новое' : ''));
    button.append(element('small', person.id + ' · ' + (person.ip || 'не в сети')));
    button.classList.toggle('active', selected === person.id);
    button.onclick = () => {
      drafts.set(selected, $('message').value);
      selected = person.id;
      unread.delete(selected);
      $('message').value = drafts.get(selected) || '';
      showPeople();
      showMessages();
      $('message').focus();
    };
    list.append(button);
  }
  const current = people.get(selected);
  $('title').textContent = current ? current.name + ' · ' + selected : 'Выберите собеседника';
  $('message').disabled = $('compose').querySelector('button').disabled = !current?.ip;
}

function showMessages() {
  const box = $('messages');
  box.replaceChildren();
  for (const msg of messages) {
    if (msg.id !== selected) continue;
    const row = element('div', msg.text);
    row.className = msg.status === 'incoming' ? 'incoming' : 'outgoing';
    const status = {ACK: ' · доставлено', NO_ACK: ' · нет подтверждения'};
    row.append(element('small', msg.time + (status[msg.status] || '')));
    box.append(row);
  }
  if (selected && !box.childElementCount) box.append(element('p', 'Здесь пока нет сообщений.'));
  box.scrollTop = box.scrollHeight;
}

function request(path, data = {}) {
  if (pending && path === 'state') return;
  const task = (pending || Promise.resolve()).then(() => update(path, data));
  pending = task;
  task.finally(() => {
    if (pending === task) pending = null;
  });
}

async function update(path, data) {
  const action = path !== 'state';
  if (action) {
    $('error').textContent = '';
    $('chat').inert = $('login').inert = true;
  }
  try {
    const since = String(messages.at(-1)?.n || 0);
    const response = await fetch('/' + path, {
      method: 'POST', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({...data, since})
    });
    const result = await response.json();
    if (result.error && !result.disconnected) {
      $('error').textContent = result.error;
      return;
    }
    $('login').hidden = Boolean(result.user);
    $('chat').hidden = !result.user;
    if (!result.user) {
      if (!selected && !peers.length && !messages.length && !result.error) return;
      selected = $('message').value = '';
      messages = [];
      peers = [];
      unread.clear();
      drafts.clear();
      showPeople();
      showMessages();
      if (result.error) $('error').textContent = result.error;
      return;
    }
    $('me').textContent = result.user.name + ' · ' + result.user.id;
    if (path === 'send') $('message').value = '';
    if (result.notice) $('error').textContent = result.notice;
    const changed = JSON.stringify(peers) !== JSON.stringify(result.peers);
    peers = result.peers;
    for (const msg of result.messages) {
      messages.push(msg);
      if (msg.id !== selected && msg.status === 'incoming') unread.add(msg.id);
    }
    if (changed || result.messages.length || action || !$('online').textContent) showPeople();
    if (result.messages.some(msg => msg.id === selected)) showMessages();
  } catch {
    $('error').textContent = 'Нет связи с программой. Запустите чат заново.';
  } finally {
    if (action) {
      $('chat').inert = $('login').inert = false;
      if (path === 'send') $('message').focus();
    }
  }
}

$('login').onsubmit = event => {
  event.preventDefault();
  request('login', Object.fromEntries(new FormData(event.target)));
};
$('compose').onsubmit = event => {
  event.preventDefault();
  request('send', {id: selected, text: $('message').value});
};
$('logout').onclick = () => request('logout');
request('state');
setInterval(() => request('state'), 1200);
