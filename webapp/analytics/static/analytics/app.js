/* CommerceIQ shared UI: icons, theme, toasts, loading states, formatters, chart cards. */
(function () {
'use strict';
const root = document.documentElement;
const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];

/* ---------- icons (inline SVG, no icon font) ---------- */
const P = {
  grid: '<rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/>',
  chart: '<path d="M3 3v18h18"/><path d="M7 16v-4M12 16V8M17 16v-7"/>',
  table: '<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M3 9h18M3 15h18M9 3v18"/>',
  pie: '<path d="M21.2 15.9A10 10 0 1 1 8 2.8"/><path d="M22 12A10 10 0 0 0 12 2v10z"/>',
  db: '<ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v14c0 1.7 3.6 3 8 3s8-1.3 8-3V5M4 12c0 1.7 3.6 3 8 3s8-1.3 8-3"/>',
  report: '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6M8 17v-3M12 17v-6M16 17v-4"/>',
  bolt: '<path d="M13 2 3 14h9l-1 8 10-12h-9z"/>',
  users: '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75"/>',
  compass: '<circle cx="12" cy="12" r="10"/><path d="m16.2 7.8-2.1 6.3-6.3 2.1 2.1-6.3z"/>',
  upload: '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4M17 8l-5-5-5 5M12 3v12"/>',
  download: '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4M7 10l5 5 5-5M12 15V3"/>',
  dollar: '<path d="M12 2v20M17 5H9.5a3.5 3.5 0 0 0 0 7h5a3.5 3.5 0 0 1 0 7H6"/>',
  trend: '<path d="m22 7-8.5 8.5-5-5L2 17"/><path d="M16 7h6v6"/>',
  cart: '<circle cx="8" cy="21" r="1"/><circle cx="19" cy="21" r="1"/><path d="M2.05 2.05h2l2.66 12.42a2 2 0 0 0 2 1.58h9.78a2 2 0 0 0 1.95-1.57l1.65-7.43H5.12"/>',
  receipt: '<path d="M4 2v20l2-1 2 1 2-1 2 1 2-1 2 1 2-1 2 1V2l-2 1-2-1-2 1-2-1-2 1-2-1-2 1z"/><path d="M8 7h8M8 11h8M8 15h5"/>',
  percent: '<path d="M19 5 5 19"/><circle cx="6.5" cy="6.5" r="2.5"/><circle cx="17.5" cy="17.5" r="2.5"/>',
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41"/>',
  moon: '<path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9z"/>',
  menu: '<path d="M4 6h16M4 12h16M4 18h16"/>',
  logout: '<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4M16 17l5-5-5-5M21 12H9"/>',
  spark: '<path d="M12 3l1.8 4.9L19 9.7l-4.9 1.8L12 16.4l-1.8-4.9L5.3 9.7l4.9-1.8z"/><path d="M19 15l.8 2.2L22 18l-2.2.8L19 21l-.8-2.2L16 18l2.2-.8z"/>',
  search: '<circle cx="11" cy="11" r="8"/><path d="m21 21-4.3-4.3"/>',
  check: '<path d="M20 6 9 17l-5-5"/>', x: '<path d="M18 6 6 18M6 6l12 12"/>',
  info: '<circle cx="12" cy="12" r="10"/><path d="M12 16v-4M12 8h.01"/>',
  warn: '<path d="m21.7 18-8-14a2 2 0 0 0-3.4 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.7-3z"/><path d="M12 9v4M12 17h.01"/>',
  calendar: '<rect x="3" y="4" width="18" height="18" rx="2"/><path d="M16 2v4M8 2v4M3 10h18"/>',
  pin: '<path d="M20 10c0 6-8 12-8 12s-8-6-8-12a8 8 0 0 1 16 0z"/><circle cx="12" cy="10" r="3"/>',
  box: '<path d="M21 8 12 3 3 8v8l9 5 9-5z"/><path d="m3 8 9 5 9-5M12 13v8"/>',
  play: '<path d="m6 3 14 9-14 9z"/>', pause: '<path d="M6 4h4v16H6zM14 4h4v16h-4z"/>',
  trash: '<path d="M3 6h18M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2M19 6l-1 14a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2L5 6"/>',
  file: '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6"/>',
  shield: '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>',
  mail: '<rect x="2" y="4" width="20" height="16" rx="2"/><path d="m22 7-10 6L2 7"/>',
  arrow: '<path d="M5 12h14M12 5l7 7-7 7"/>', left: '<path d="m15 18-6-6 6-6"/>', right: '<path d="m9 18 6-6-6-6"/>',
  up: '<path d="m18 15-6-6-6 6"/>', down: '<path d="m6 9 6 6 6-6"/>', reset: '<path d="M3 12a9 9 0 1 0 3-6.7L3 8"/><path d="M3 3v5h5"/>',
  admin: '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06A1.65 1.65 0 0 0 4.6 15a1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06A1.65 1.65 0 0 0 9 4.6a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06A1.65 1.65 0 0 0 19.4 9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/>'
};
const ic = (n, s = 18) => `<svg class="i" viewBox="0 0 24 24" width="${s}" height="${s}" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${P[n] || ''}</svg>`;
const hydrate = (el = document) => $$('[data-ic]', el).forEach(e => { e.innerHTML = ic(e.dataset.ic, +e.dataset.sz || 18); });

/* ---------- theme (same preference key as the standalone dashboard) ---------- */
function readTheme() { try { return localStorage.getItem('ciq-theme'); } catch (e) { return null; } }
function applyTheme(t) { root.dataset.theme = t; const b = $('#themeBtn'); if (b) b.innerHTML = ic(t === 'dark' ? 'sun' : 'moon', 17); }
applyTheme(readTheme() || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'));

/* ---------- formatting ---------- */
const nf = new Intl.NumberFormat('en-US');
const fmt = {
  sym: '$',
  money(v, d = 0) { if (v == null || isNaN(v)) return '—'; const s = fmt.sym; const n = Math.abs(v).toLocaleString(s === '₹' ? 'en-IN' : 'en-US', { maximumFractionDigits: d, minimumFractionDigits: d }); return (v < 0 ? '−' : '') + s + n; },
  short(v) { if (v == null || isNaN(v)) return '—'; const a = Math.abs(v), s = fmt.sym, sg = v < 0 ? '−' : '';
    if (s === '₹') { if (a >= 1e7) return sg + s + (a / 1e7).toFixed(2) + 'Cr'; if (a >= 1e5) return sg + s + (a / 1e5).toFixed(2) + 'L'; }
    if (a >= 1e9) return sg + s + (a / 1e9).toFixed(2) + 'B'; if (a >= 1e6) return sg + s + (a / 1e6).toFixed(2) + 'M'; if (a >= 1e3) return sg + s + (a / 1e3).toFixed(1) + 'K'; return sg + s + a.toFixed(0); },
  num: v => v == null ? '—' : nf.format(Math.round(v)),
  pct: (v, d = 1) => v == null || isNaN(v) ? '—' : v.toFixed(d) + '%',
  pill(v, unit = '%') { if (v == null || isNaN(v)) return '<span class="pill flat">—</span>'; const c = v > 0.05 ? 'up' : v < -0.05 ? 'down' : 'flat';
    return `<span class="pill ${c}">${v > 0 ? '▲' : v < 0 ? '▼' : ''} ${Math.abs(v).toFixed(1)}${unit}</span>`; },
};
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

/* ---------- toasts / overlay ---------- */
function toast(kind, msg, ms = 6000) {
  const box = $('#toasts'); if (!box) return;
  const el = document.createElement('div'); el.className = 'toast ' + kind; el.setAttribute('role', kind === 'error' ? 'alert' : 'status');
  el.innerHTML = `${ic(kind === 'error' ? 'warn' : kind === 'success' ? 'check' : 'info', 17)}<div>${msg}</div><button aria-label="Dismiss">×</button>`;
  el.querySelector('button').onclick = () => el.remove(); box.appendChild(el); if (ms) setTimeout(() => el.remove(), ms);
}
const overlay = { show(t) { const o = $('#overlay'); if (o) { $('#overlayText').textContent = t || 'Working…'; o.classList.add('show'); } }, hide() { const o = $('#overlay'); if (o) o.classList.remove('show'); } };

function csrf() { const m = document.cookie.match(/csrftoken=([^;]+)/); return m ? decodeURIComponent(m[1]) : ($('[name=csrfmiddlewaretoken]') || {}).value; }
async function api(url, opts = {}) {
  const r = await fetch(url, { credentials: 'same-origin', headers: { 'Accept': 'application/json', ...(opts.body ? { 'Content-Type': 'application/json', 'X-CSRFToken': csrf() } : {}) }, ...opts });
  let data = null; try { data = await r.json(); } catch (e) { /* non-JSON */ }
  if (!r.ok) throw new Error((data && data.error) || (r.status === 403 ? 'You do not have permission for this action.' : `Request failed (${r.status})`));
  return data;
}

/* ---------- charts ---------- */
let K = {};
function tokens() {
  const cs = getComputedStyle(root), g = n => cs.getPropertyValue(n).trim();
  K = { text: g('--text'), text2: g('--text-2'), text3: g('--text-3'), grid: g('--grid'), axis: g('--axis'), surface: g('--surface'), neg: g('--neg'),
        s: ['--s1', '--s2', '--s3', '--s4', '--s5', '--s6', '--s7', '--s8'].map(g) };
  if (window.Chart) { Chart.defaults.color = K.text2; Chart.defaults.borderColor = K.grid; Chart.defaults.font.family = 'Inter, system-ui, sans-serif'; Chart.defaults.font.size = 11.5;
    Chart.defaults.maintainAspectRatio = false; Chart.defaults.plugins.legend.display = false; Chart.defaults.animation.duration = 450;
    Object.assign(Chart.defaults.plugins.tooltip, { padding: 10, cornerRadius: 9, boxPadding: 4, usePointStyle: true, backgroundColor: getComputedStyle(root).getPropertyValue('--text').trim(), titleColor: K.surface, bodyColor: K.surface }); }
  return K;
}
const hexA = (hex, a) => { const h = hex.replace('#', ''); const n = parseInt(h.length === 3 ? h.replace(/./g, '$&$&') : h, 16); return `rgba(${n >> 16 & 255},${n >> 8 & 255},${n & 255},${a})`; };
const axisMoney = v => fmt.short(v).replace(/\.0+(?=[KMBLC])|\.00(?=Cr)/, '');

/**
 * ChartCard — every chart gets Graph / Table / Pie views.
 * spec = { kind: 'line'|'bar'|'hbar', labels, datasets:[{label,data,color,dashed,fill,band}], money:true,
 *          pie:{labels,values,colors}?, table:{head,rows}, onClick:(i)=>{} }
 */
class ChartCard {
  constructor(card) {
    this.card = card; this.view = card.dataset.default || 'graph'; this.chart = null; this.pie = null; this.spec = null;
    const tools = card.querySelector('.tools') || card.querySelector('.card-head').appendChild(Object.assign(document.createElement('div'), { className: 'tools' }));
    const vw = document.createElement('div'); vw.className = 'seg sm vw'; vw.setAttribute('role', 'group'); vw.setAttribute('aria-label', 'Chart view');
    vw.innerHTML = [['graph', 'chart', 'Graph'], ['table', 'table', 'Table'], ['pie', 'pie', 'Pie chart']].map(([v, i, l]) => `<button type="button" data-v="${v}" aria-pressed="${v === this.view}">${ic(i, 13)}${l}</button>`).join('');
    tools.appendChild(vw);
    vw.addEventListener('click', e => { const b = e.target.closest('button'); if (b) this.setView(b.dataset.v); });
    this.body = card.querySelector('.cc-body') || card;
    this.body.insertAdjacentHTML('beforeend', `<div class="chart cc-graph"><canvas role="img"></canvas></div><div class="tbl-wrap cc-table" hidden></div><div class="cc-pie" hidden style="display:none;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:16px;align-items:center;height:var(--h,290px)"><div class="chart" style="height:100%"><canvas role="img"></canvas></div><div class="cc-legend" style="overflow:auto;max-height:100%"></div></div>`);
    this.vw = vw;
    if (this.view !== 'graph') this.setView(this.view);
  }
  setView(v) {
    this.view = v; this.vw.querySelectorAll('button').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.v === v)));
    this.card.querySelector('.cc-graph').hidden = v !== 'graph'; this.card.querySelector('.cc-table').hidden = v !== 'table';
    const pe = this.card.querySelector('.cc-pie'); pe.hidden = v !== 'pie'; pe.style.display = v === 'pie' ? 'grid' : 'none';
    if (this.spec) this.draw();
  }
  render(spec) { this.spec = spec; this.draw(); }
  draw() {
    const s = this.spec; if (!s) return;
    if (!s.labels.length) { this.card.querySelector('.cc-table').hidden = false; this.card.querySelector('.cc-table').innerHTML = '<div class="empty" style="padding:30px"><h3>No data</h3>Nothing matches the current filters.</div>'; this.card.querySelector('.cc-graph').hidden = true; return; }
    if (this.view === 'graph') this.drawGraph(s);
    else if (this.view === 'table') this.drawTable(s);
    else this.drawPie(s);
  }
  drawGraph(s) {
    const money = s.money !== false, f = s.fmt || (money ? v => fmt.money(v) : v => fmt.num(v));
    const ds = s.datasets.map((d, k) => {
      const color = d.color || K.s[k % 8];
      if (s.kind === 'line') return { label: d.label, data: d.data, borderColor: color, backgroundColor: d.band ? hexA(K.s[0], .12) : hexA(color, .1), borderWidth: d.band ? 0 : 2,
        borderDash: d.dashed ? [6, 5] : [], tension: .3, pointRadius: d.points ? 4 : 0, pointHoverRadius: 5, fill: d.fill ?? (k === 0 && !d.band ? 'origin' : false), spanGaps: true, _band: d.band, showLine: d.showLine ?? true,
        pointBackgroundColor: color };
      return { label: d.label, data: d.data, backgroundColor: d.colors || color, borderRadius: 4, maxBarThickness: s.kind === 'hbar' ? 16 : 34, categoryPercentage: .78, barPercentage: .9, type: d.type, borderColor: color, yAxisID: d.yAxisID };
    });
    const horiz = s.kind === 'hbar', vAxis = { grid: { color: K.grid, drawTicks: false }, border: { display: false }, ticks: { padding: 8, callback: money ? axisMoney : v => fmt.num(v), maxTicksLimit: 6 }, beginAtZero: true };
    const cAxis = { grid: { display: false }, border: { color: K.axis }, ticks: { maxRotation: 0, autoSkipPadding: 12, autoSkip: !horiz, callback(v) { const l = this.getLabelForValue(v); return l && l.length > 22 ? l.slice(0, 21) + '…' : l; } } };
    const cfg = { type: s.kind === 'hbar' ? 'bar' : s.kind, data: { labels: s.labels, datasets: ds },
      options: { indexAxis: horiz ? 'y' : 'x', interaction: { mode: 'index', intersect: false }, onHover: (e, el) => { e.native.target.style.cursor = s.onClick && el.length ? 'pointer' : 'default'; },
        onClick: (e, el) => { if (s.onClick && el.length) s.onClick(el[0].index); },
        plugins: { legend: { display: s.datasets.filter(d => !d.band && !d.hideLegend).length > 1, position: 'top', align: 'end', labels: { usePointStyle: true, boxWidth: 8, filter: it => !s.datasets[it.datasetIndex].band && !s.datasets[it.datasetIndex].hideLegend } },
          tooltip: { filter: it => it.raw != null && !it.dataset._band, callbacks: { label: c => ' ' + c.dataset.label + ': ' + f(c.raw) } } },
        scales: horiz ? { x: vAxis, y: cAxis } : { y: vAxis, x: cAxis } } };
    const canvas = this.card.querySelector('.cc-graph canvas');
    if (this.chart && this.chart.config.type === cfg.type) { this.chart.data = cfg.data; this.chart.options = cfg.options; this.chart.update(); }
    else { if (this.chart) this.chart.destroy(); this.chart = new Chart(canvas, cfg); }
  }
  drawTable(s) {
    const t = s.table || { head: ['Label', ...s.datasets.filter(d => !d.band).map(d => d.label)], rows: s.labels.map((l, i) => [l, ...s.datasets.filter(d => !d.band).map(d => d.data[i] == null ? '—' : (s.money === false ? fmt.num(d.data[i]) : fmt.money(d.data[i])))]) };
    this.card.querySelector('.cc-table').innerHTML = '<table class="tbl"><thead><tr>' + t.head.map((h, j) => `<th class="${j ? 'num' : ''}">${esc(h)}</th>`).join('') + '</tr></thead><tbody>' +
      t.rows.map((r, i) => `<tr${s.onClick ? ` class="clickable" data-i="${i}"` : ''}>` + r.map((v, j) => `<td class="${j ? 'num' : ''}">${typeof v === 'string' && v.startsWith('<') ? v : esc(v)}</td>`).join('') + '</tr>').join('') + '</tbody></table>';
    if (s.onClick) this.card.querySelectorAll('.cc-table tr[data-i]').forEach(tr => tr.onclick = () => s.onClick(+tr.dataset.i));
  }
  drawPie(s) {
    let items = s.pie ? s.pie.labels.map((l, i) => ({ l, v: s.pie.values[i], c: s.pie.colors && s.pie.colors[i], i })) : s.labels.map((l, i) => ({ l, v: s.datasets[0].data[i], i }));
    const neg = items.filter(o => !(o.v > 0)).length; items = items.filter(o => o.v > 0);
    if (!s.ordered) items.sort((a, b) => b.v - a.v);
    if (items.length > 10) { const rest = items.slice(9); items = items.slice(0, 9).concat([{ l: `Other (${rest.length})`, v: rest.reduce((a, b) => a + b.v, 0), c: K.text3 }]); }
    items.forEach((o, k) => o.c = o.c || (k < 8 ? K.s[k] : hexA(K.s[k % 8], .55)));
    const tot = items.reduce((a, b) => a + b.v, 0), f = s.money === false ? fmt.num : fmt.short;
    const cfg = { type: 'doughnut', data: { labels: items.map(o => o.l), datasets: [{ data: items.map(o => o.v), backgroundColor: items.map(o => o.c), borderColor: K.surface, borderWidth: 2, hoverOffset: 8, borderRadius: 4, spacing: 1 }] },
      options: { cutout: '62%', layout: { padding: 8 }, onClick: (e, el) => { if (s.onClick && el.length && items[el[0].index].i != null) s.onClick(items[el[0].index].i); },
        plugins: { tooltip: { callbacks: { label: c => ` ${f(items[c.dataIndex].v)} · ${(items[c.dataIndex].v / tot * 100).toFixed(1)}%` } } } } };
    const canvas = this.card.querySelector('.cc-pie canvas');
    if (this.pie) this.pie.destroy(); this.pie = new Chart(canvas, cfg);
    this.card.querySelector('.cc-legend').innerHTML = items.map(o => `<div class="list-row"><span><i style="display:inline-block;width:10px;height:10px;border-radius:3px;background:${o.c};margin-right:8px"></i>${esc(o.l)}</span><span class="num"><b>${f(o.v)}</b> <span class="faint">${(o.v / tot * 100).toFixed(1)}%</span></span></div>`).join('') +
      (neg ? `<div class="help">${neg} item(s) with zero or negative values not shown.</div>` : '');
  }
  destroy() { if (this.chart) this.chart.destroy(); if (this.pie) this.pie.destroy(); this.chart = this.pie = null; }
}

/* ---------- page wiring ---------- */
document.addEventListener('DOMContentLoaded', () => {
  hydrate(); tokens();
  const tb = $('#themeBtn'); if (tb) { applyTheme(root.dataset.theme); tb.onclick = () => { const t = root.dataset.theme === 'dark' ? 'light' : 'dark'; try { localStorage.setItem('ciq-theme', t); } catch (e) { } applyTheme(t); tokens(); document.dispatchEvent(new Event('ciq:theme')); }; }
  const mb = $('#menuBtn'); if (mb) mb.onclick = () => document.body.classList.toggle('nav-open');
  document.addEventListener('click', e => {
    if (document.body.classList.contains('nav-open') && !e.target.closest('.sidebar') && !e.target.closest('#menuBtn')) document.body.classList.remove('nav-open');
    const dd = e.target.closest('[data-dropdown]'); $$('.dropdown.open').forEach(d => { if (!d.contains(e.target) || (dd && d !== dd.parentElement)) d.classList.remove('open'); });
    if (dd) dd.parentElement.classList.toggle('open');
  });
  document.addEventListener('keydown', e => { if (e.key === 'Escape') { $$('.dropdown.open').forEach(d => d.classList.remove('open')); document.body.classList.remove('nav-open'); } });
  // confirmations + loading states
  document.addEventListener('submit', e => {
    const f = e.target;
    if (f.dataset.confirm && !confirm(f.dataset.confirm)) { e.preventDefault(); return; }
    if (f.dataset.loading) { overlay.show(f.dataset.loading); const b = f.querySelector('[type=submit]'); if (b) { b.disabled = true; b.classList.add('loading'); } }
  });
  $$('.toast').forEach(t => { const b = t.querySelector('button'); if (b) b.onclick = () => t.remove(); setTimeout(() => t.remove(), 8000); });
});
window.addEventListener('pageshow', () => overlay.hide());

window.CIQ = { $, $$, ic, hydrate, fmt, esc, toast, overlay, api, tokens, hexA, ChartCard, get K() { return K; } };
})();
