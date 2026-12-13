/** Shared presentation and connection lifecycle helpers; no access grants. */
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/;
export function sessionLabel(user, perSession = true) {
  return `${user?.name || 'Deelnemer'}${perSession && Number.isSafeInteger(user?.tab) && user.tab > 0 ? ` · tabblad ${user.tab}` : ''}`;
}
export function colorName(color) {
  const names = {
    '#7e22ce': 'paars',
    '#2563eb': 'blauw',
    '#dc2626': 'rood',
    '#059669': 'groen',
    '#9333ea': 'violet',
    '#c2410c': 'oranje',
    '#0891b2': 'cyaan',
    '#be185d': 'roze',
    '#4f46e5': 'indigo',
    '#4d7c0f': 'olijfgroen',
    '#0f766e': 'blauwgroen',
    '#a16207': 'oker',
  };
  if (typeof color !== 'string' || !/^#[0-9a-f]{6}$/i.test(color))
    return 'onbekende kleur';
  color = color.toLowerCase();
  if (names[color]) return names[color];
  const rgb = [1, 3, 5].map((i) => parseInt(color.slice(i, i + 2), 16) / 255),
    max = Math.max(...rgb),
    min = Math.min(...rgb),
    d = max - min;
  if (d < 0.08) return 'grijs';
  let h =
    max === rgb[0]
      ? (rgb[1] - rgb[2]) / d
      : max === rgb[1]
        ? 2 + (rgb[2] - rgb[0]) / d
        : 4 + (rgb[0] - rgb[1]) / d;
  h = (h * 60 + 360) % 360;
  return h < 20 || h >= 345
    ? 'rood'
    : h < 45
      ? 'oranje'
      : h < 75
        ? 'geel'
        : h < 165
          ? 'groen'
          : h < 200
            ? 'cyaan'
            : h < 260
              ? 'blauw'
              : h < 300
                ? 'paars'
                : 'roze';
}
export function resumeStorage(storage, project, value) {
  const key = 'csn-presence-resume:' + project;
  try {
    if (typeof value === 'string' && /^[0-9a-f]{32}$/.test(value))
      storage?.setItem(key, value);
    const stored = storage?.getItem(key);
    return typeof stored === 'string' && /^[0-9a-f]{32}$/.test(stored)
      ? stored
      : null;
  } catch {
    return null;
  }
}
export function participantRows(selections, consoles, sessions, nodeId) {
  return sessions
    .filter(
      (s) =>
        selections.get(s.id)?.includes(nodeId) ||
        consoles.get(s.id)?.includes(nodeId),
    )
    .map((s) => ({
      id: s.id,
      label: sessionLabel(s),
      color: s.color,
      colorName: colorName(s.color),
      selected: !!selections.get(s.id)?.includes(nodeId),
      console: !!consoles.get(s.id)?.includes(nodeId),
    }))
    .sort((a, b) => a.label.localeCompare(b.label) || a.id.localeCompare(b.id));
}
export class ConsoleState {
  constructor() {
    this.connections = new Map();
  }
  open(key, node) {
    if (typeof node === 'string' && UUID.test(node))
      this.connections.set(key, node);
  }
  close(key) {
    this.connections.delete(key);
  }
  nodes() {
    return [...new Set(this.connections.values())].sort();
  }
}
export function observeConsole(socket, node, notify, vnc = false) {
  if (!socket?.addEventListener || !UUID.test(node)) return () => {};
  let active = false,
    stopped = false;
  const set = (value) => {
    if (stopped || active === value) return;
    active = value;
    notify(node, value);
  };
  const opened = () => set(true),
    closed = () => set(false);
  const events = vnc
    ? [
        ['connect', opened],
        ['disconnect', closed],
        ['securityfailure', closed],
      ]
    : [
        ['open', opened],
        ['close', closed],
        ['error', closed],
      ];
  for (const [kind, listener] of events)
    socket.addEventListener(kind, listener);
  if (!vnc && socket.readyState === 1) opened();
  return () => {
    closed();
    stopped = true;
    for (const [kind, listener] of events)
      socket.removeEventListener(kind, listener);
  };
}
export function consoleFrameMessage(event, frames, origin, project) {
  const d = event.data;
  if (
    event.origin !== origin ||
    !d ||
    d.type !== 'csn-webconsole' ||
    d.project !== project ||
    !UUID.test(d.node) ||
    typeof d.connected !== 'boolean' ||
    typeof d.connection !== 'string' ||
    d.connection.length > 64
  )
    return null;
  return frames.some(
    (f) =>
      f.source === event.source && f.project === project && f.node === d.node,
  )
    ? d
    : null;
}
let connectionSequence = 0;
export function connectionId(crypto = globalThis.crypto) {
  try {
    return [...crypto.getRandomValues(new Uint8Array(16))]
      .map((v) => v.toString(16).padStart(2, '0'))
      .join('');
  } catch {
    // Correlation only, never authentication. Keep observation optional even
    // when browser cryptography is unavailable or blocked.
    return (
      Date.now().toString(16) +
      (++connectionSequence).toString(16) +
      Math.random().toString(16).slice(2)
    )
      .padEnd(32, '0')
      .slice(0, 32);
  }
}
export function pruneConsoleFrames(records, active, frames, project) {
  let changed = false;
  for (const [source, connections] of records) {
    for (const [id, key] of connections) {
      const item = active.get(key);
      if (
        !item ||
        !frames.some(
          (f) =>
            f.source === source &&
            f.project === project &&
            f.node === item.node,
        )
      ) {
        active.delete(key);
        connections.delete(id);
        changed = true;
      }
    }
    if (!connections.size) records.delete(source);
  }
  return changed;
}
export function withoutTooltipDescription(value) {
  return String(value || '')
    .split(/\s+/)
    .filter((x) => x && x !== 'csn-participant-tooltip')
    .join(' ');
}

export class ParticipantTooltip {
  constructor(read, doc = document) {
    this.read = read;
    this.doc = doc;
    this.over = (e) => {
      const target = e.target?.closest?.('g[data-rack-node],g.node[node_id]');
      if (!target) return;
      if (target !== this.target) this.hide();
      this.target = target;
      this.node =
        target.getAttribute('data-rack-node') || target.getAttribute('node_id');
      this.update();
    };
    this.out = (e) => {
      if (this.target && !this.target.contains(e.relatedTarget)) this.hide();
    };
    doc.addEventListener('pointerover', this.over, true);
    doc.addEventListener('focusin', this.over, true);
    doc.addEventListener('pointerout', this.out, true);
    doc.addEventListener('focusout', this.out, true);
  }
  update() {
    if (!this.target?.isConnected) return this.hide();
    const rows = this.read(this.node);
    if (!rows.length) {
      this.detachDescription();
      this.box?.remove();
      this.box = null;
      this.signature = null;
      return;
    }
    if (!this.box) {
      this.box = this.doc.createElement('div');
      this.box.className = 'csn-participant-tooltip';
      this.box.id = 'csn-participant-tooltip';
      this.box.setAttribute('role', 'tooltip');
      this.doc.body.append(this.box);
      const ids = new Set(
        (this.target.getAttribute('aria-describedby') || '')
          .split(/\s+/)
          .filter(Boolean),
      );
      ids.add(this.box.id);
      this.target.setAttribute('aria-describedby', [...ids].join(' '));
    }
    const signature = JSON.stringify(rows);
    if (signature !== this.signature) {
      this.signature = signature;
      const children = rows.map((row) => {
        const line = this.doc.createElement('div');
        line.className = 'csn-participant-row';
        const dot = this.doc.createElement('span');
        dot.className = 'csn-participant-dot';
        if (/^#[0-9a-f]{6}$/i.test(row.color))
          dot.style.backgroundColor = row.color;
        const text = this.doc.createElement('span');
        text.textContent = `${row.label} — ${row.colorName} · ${[row.selected ? 'geselecteerd' : '', row.console ? 'webconsole verbonden' : ''].filter(Boolean).join(' + ')}`;
        line.append(dot, text);
        return line;
      });
      this.box.replaceChildren(...children);
    }
    const r = this.target.getBoundingClientRect();
    this.box.style.left =
      Math.max(8, Math.min(innerWidth - this.box.offsetWidth - 8, r.left)) +
      'px';
    this.box.style.top =
      Math.max(
        8,
        Math.min(innerHeight - this.box.offsetHeight - 8, r.bottom + 8),
      ) + 'px';
  }
  detachDescription() {
    if (this.target) {
      const ids = withoutTooltipDescription(
        this.target.getAttribute('aria-describedby'),
      );
      if (ids) this.target.setAttribute('aria-describedby', ids);
      else this.target.removeAttribute('aria-describedby');
    }
  }
  hide() {
    this.detachDescription();
    this.box?.remove();
    this.box = null;
    this.target = null;
    this.node = null;
    this.signature = null;
  }
  stop() {
    this.hide();
    for (const [kind, listener] of [
      ['pointerover', this.over],
      ['focusin', this.over],
      ['pointerout', this.out],
      ['focusout', this.out],
    ])
      this.doc.removeEventListener(kind, listener, true);
  }
}
