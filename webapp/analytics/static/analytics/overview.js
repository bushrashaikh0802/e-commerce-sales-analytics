/* Overview page: filters → JSON API → KPI cards and chart cards. */
(function () {
'use strict';
const { $, $$, fmt, esc, toast, api, ChartCard } = window.CIQ;

document.addEventListener('DOMContentLoaded', () => {
  const DS = JSON.parse($('#dsId').textContent);
  fmt.sym = JSON.parse($('#dsCur').textContent) || '$';
  const form = $('#filters');
  const cards = {};
  ['trendCard', 'periodCard', 'drillCard', 'regionCard', 'fcCard', 'rfmCard', 'paretoCard'].forEach(id => { const el = $('#' + id); if (el) cards[id] = new ChartCard(el); });
  const S = { metric: 'sales', periodGrain: 'month', drill: {}, last: null, seq: 0 };

  // ---------- state <-> URL ----------
  const params = () => {
    const p = new URLSearchParams();
    for (const [k, v] of new FormData(form)) if (v) p.set(k, v);
    if (p.get('preset') !== 'custom') { p.delete('start'); p.delete('end'); }
    return p;
  };
  const fromURL = () => {
    const u = new URLSearchParams(location.search);
    for (const [k, v] of u) { const el = form.elements[k]; if (el) el.value = v; }
    $('#customDates').hidden = form.preset.value !== 'custom';
  };
  const validate = () => {
    const msg = $('#filterMsg'); msg.classList.remove('show');
    if (form.preset.value === 'custom') {
      const s = form.start.value, e = form.end.value;
      if (!s || !e) { msg.textContent = 'Choose both a start and an end date.'; msg.classList.add('show'); return false; }
      if (s > e) { msg.textContent = 'The start date must be on or before the end date.'; msg.classList.add('show'); return false; }
    }
    return true;
  };

  // ---------- KPI cards ----------
  function renderKPIs(d) {
    const k = d.kpis, c = k.current, cp = k.change_prev, cy = k.change_yoy;
    const items = [
      ['Total sales', 'dollar', fmt.money(c.sales), cp.sales, cy.sales],
      d.has_profit && ['Total profit', 'trend', fmt.money(c.profit), cp.profit, cy.profit],
      ['Orders', 'receipt', fmt.num(c.orders), cp.orders, cy.orders],
      ['Customers', 'users', fmt.num(c.customers), cp.customers, cy.customers],
      ['Avg order value', 'cart', fmt.money(c.aov), cp.aov, cy.aov],
      d.has_profit && ['Profit margin', 'percent', fmt.pct(c.margin), k.margin_pts_prev, k.margin_pts_yoy, ' pts'],
    ].filter(Boolean);
    $('#kpis').innerHTML = items.map(([lab, icon, val, a, b, unit]) => `<div class="kpi"><div class="top"><span class="lab">${lab}</span><span class="ico">${CIQ.ic(icon, 16)}</span></div>
      <div class="val" title="${esc(val)}">${val}</div><div class="chg">${fmt.pill(a, unit || '%')}<span>vs prev period</span>${fmt.pill(b, unit || '%')}<span>vs last year</span></div></div>`).join('');
  }

  // ---------- trend ----------
  function renderTrend(d) {
    const m = S.metric, money = m !== 'orders';
    const an = new Set((d.anomalies || []).map(a => a.label));
    const data = d.trend.map(r => r[m]);
    const g = { day: 'Daily', week: 'Weekly', month: 'Monthly', quarter: 'Quarterly', year: 'Yearly' }[d.grain];
    $('#trendCap').textContent = `${g} ${m} · ${d.range.start} to ${d.range.end}`;
    const ds = [{ label: m[0].toUpperCase() + m.slice(1), data }];
    if (m === 'sales' && an.size) ds.push({ label: 'Anomaly', data: d.trend.map(r => an.has(r.label) ? r.sales : null), color: CIQ.K.neg, points: true, showLine: false, fill: false });
    cards.trendCard.render({ kind: 'line', labels: d.trend.map(r => r.label), datasets: ds, money,
      table: { head: ['Period', 'Sales', 'Profit', 'Orders'], rows: d.trend.map(r => [r.label + (an.has(r.label) ? ' ⚠' : ''), fmt.money(r.sales), fmt.money(r.profit), fmt.num(r.orders)]) }, ordered: true });
    $('#anomNote').textContent = an.size ? `${an.size} unusual ${d.grain}(s) flagged in red.` : '';
  }

  // ---------- breakdowns ----------
  function renderRegions(d) {
    if (!cards.regionCard) return;
    const rows = d.regions.filter(r => !r.other);
    cards.regionCard.render({ kind: 'hbar', labels: d.regions.map(r => r.name), datasets: [{ label: 'Sales', data: d.regions.map(r => r.sales) }],
      table: { head: ['Region', 'Sales', 'Share', 'Margin', 'Orders'], rows: d.regions.map(r => [r.name, fmt.money(r.sales), fmt.pct(r.share), fmt.pct(r.margin), fmt.num(r.orders)]) },
      onClick: i => { const r = d.regions[i]; if (!r || r.other || !form.region) return; form.region.value = r.name; load(); toast('info', `Filtered to region <b>${esc(r.name)}</b>.`, 3500); } });
  }
  async function loadDrill() {
    if (!cards.drillCard) return;
    const p = params(); Object.entries(S.drill).forEach(([k, v]) => p.set(k, v));
    try {
      const d = await api(`/api/datasets/${DS}/drill/?${p}`);
      const levelName = { category: 'Category', sub_category: 'Sub-category', product: 'Product' }[d.level];
      const crumbs = [`<button type="button" data-k="">All categories</button>`];
      Object.entries(d.path).forEach(([k, v]) => crumbs.push(`<span class="sep">›</span><button type="button" data-k="${k}">${esc(v)}</button>`));
      $('#crumbs').innerHTML = crumbs.join('') + `<span class="sep">›</span><b>${levelName}</b>`;
      const order = ['category', 'sub_category'];
      $$('#crumbs button').forEach(b => b.onclick = () => {
        const upto = order.indexOf(b.dataset.k);
        S.drill = upto < 0 ? {} : Object.fromEntries(order.slice(0, upto + 1).map(k => [k, S.drill[k]]));
        loadDrill();
      });
      const colors = d.rows.map((r, i) => r.other ? CIQ.K.text3 : CIQ.K.s[i % 8]);
      cards.drillCard.render({ kind: 'hbar', labels: d.rows.map(r => r.name), datasets: [{ label: 'Sales', data: d.rows.map(r => r.sales), colors }],
        pie: { labels: d.rows.map(r => r.name), values: d.rows.map(r => r.sales), colors },
        table: { head: [levelName, 'Sales', 'Share', 'Profit', 'Margin', 'Orders'], rows: d.rows.map(r => [r.name, fmt.money(r.sales), fmt.pct(r.share), fmt.money(r.profit), fmt.pct(r.margin), fmt.num(r.orders)]) },
        onClick: d.can_drill ? (i => { const r = d.rows[i]; if (!r || r.other) return; S.drill = { ...d.path, [d.level]: r.name }; loadDrill(); }) : null });
    } catch (e) { toast('error', esc(e.message)); }
  }

  // ---------- period comparison ----------
  async function loadPeriods() {
    const p = params(); p.set('grain', S.periodGrain);
    try {
      const d = await api(`/api/datasets/${DS}/periods/?${p}`);
      const lab = { month: ['MoM', 'month'], quarter: ['QoQ', 'quarter'], year: ['YoY', 'year'] }[d.grain];
      cards.periodCard.render({ kind: 'bar', labels: d.rows.map(r => r.label), datasets: [{ label: 'Sales', data: d.rows.map(r => r.sales) }], ordered: true,
        table: { head: [lab[1][0].toUpperCase() + lab[1].slice(1), 'Sales', 'Orders', 'Margin', `${lab[0]} change`, d.grain === 'year' ? '' : 'vs last year'].filter(Boolean),
          rows: d.rows.slice().reverse().map(r => [r.label, fmt.money(r.sales), fmt.num(r.orders), fmt.pct(r.margin), fmt.pill(r.change_prev)].concat(d.grain === 'year' ? [] : [fmt.pill(r.change_yoy)])) } });
      $('#periodCap').textContent = `Sales by ${d.grain} (category, region and payment filters apply) · table shows ${lab[0]} and year-over-year change`;
    } catch (e) { toast('error', esc(e.message)); }
  }

  // ---------- models ----------
  async function loadModels(d) {
    try {
      const m = await api(`/api/datasets/${DS}/analytics/?${params()}`);
      const fc = m.forecast;
      if (fc && cards.fcCard) {
        const h = fc.history.slice(-24), f = fc.forecast, n = h.length, nul = x => Array(x).fill(null);
        const last = h[n - 1].sales;
        cards.fcCard.render({ kind: 'line', labels: h.map(r => r.label).concat(f.map(r => r.month)), ordered: true, datasets: [
          { label: 'High (95%)', data: nul(n - 1).concat([last], f.map(r => r.high_95)), band: true, fill: '+1' },
          { label: 'Low (95%)', data: nul(n - 1).concat([last], f.map(r => r.low_95)), band: true, fill: false },
          { label: 'Actual', data: h.map(r => r.sales).concat(nul(f.length)), fill: false, color: CIQ.K.s[0] },
          { label: 'Forecast', data: nul(n - 1).concat([last], f.map(r => r.forecast)), dashed: true, fill: false, color: CIQ.K.s[0] }],
          pie: { labels: f.map(r => r.month), values: f.map(r => r.forecast) },
          table: { head: ['Month', 'Forecast', 'Low (95%)', 'High (95%)'], rows: f.map(r => [r.month, fmt.money(r.forecast), fmt.money(r.low_95), fmt.money(r.high_95)]) } });
        $('#fcCap').textContent = (fc.seasonal ? `Seasonal trend model · peak ${fc.peak_month} (×${fc.peak_index.toFixed(2)}), low ${fc.low_month}` : 'Linear trend model (needs 24 months for seasonality)') +
          (fc.mape != null ? ` · backtest accuracy ${(100 - fc.mape).toFixed(1)}% (MAPE ${fc.mape.toFixed(1)}%)` : '');
      } else if (cards.fcCard) { $('#fcCap').textContent = 'At least 6 months of history are needed for a forecast.'; }
      if (m.rfm && cards.rfmCard) {
        const seg = m.rfm.segments, cols = [5, 0, 2, 3, 1, 7].map(i => CIQ.K.s[i]);
        cards.rfmCard.render({ kind: 'hbar', labels: seg.map(s => s.name), money: false, datasets: [{ label: 'Customers', data: seg.map(s => s.customers), colors: cols }],
          pie: { labels: seg.map(s => s.name), values: seg.map(s => s.customers), colors: cols }, ordered: true,
          table: { head: ['Segment', 'Customers', 'Revenue share', 'Avg spend', 'Next step'], rows: seg.map(s => [s.name, fmt.num(s.customers), fmt.pct(s.revenue_share), fmt.money(s.avg_spend), s.action]) } });
        $('#rfmCap').textContent = `${fmt.num(m.rfm.customers)} customers · 12 months to ${d.range.end}`;
      }
      if (m.pareto && cards.paretoCard) {
        const p = m.pareto, cc = { A: CIQ.K.s[0], B: CIQ.hexA(CIQ.K.s[0], .5), C: CIQ.hexA(CIQ.K.s[0], .22) };
        cards.paretoCard.render({ kind: 'bar', labels: p.top.map(r => r.name), datasets: [{ label: 'Sales', data: p.top.map(r => r.sales), colors: p.top.map(r => cc[r.cls]) }],
          // Pie view: revenue split by ABC class (values are revenue amounts)
          pie: { labels: [`Class A (${p.a_count} products)`, `Class B (${p.b_count})`, `Class C (${p.c_count})`], values: [p.a_revenue, p.b_revenue, p.c_revenue],
                 colors: [CIQ.K.s[0], CIQ.K.s[1], CIQ.K.s[2]] }, ordered: true,
          table: { head: ['Product', 'Sales', 'Cumulative', 'Class'], rows: p.top.map(r => [r.name, fmt.money(r.sales), fmt.pct(r.cumulative), r.cls]) } });
        $('#paretoCap').textContent = `${p.a_count} of ${p.products} products (${(p.a_count / p.products * 100).toFixed(0)}%) generate ${p.a_share.toFixed(0)}% of revenue · A ${p.a_count} · B ${p.b_count} · C ${p.c_count}` + (p.products > 25 ? ' · top 25 shown' : '');
      }
    } catch (e) { toast('error', 'Model analytics failed: ' + esc(e.message)); }
  }
  function renderAnomalies(d) {
    const a = d.anomalies || [];
    $('#anomCap').textContent = d.grain === 'day' || d.grain === 'week' ? `Robust z-score on ${d.grain}ly sales (|z| ≥ 3.5)` : 'Choose a range of 200 days or less (daily/weekly view) to scan for anomalies';
    $('#anomList').innerHTML = !(d.grain === 'day' || d.grain === 'week') ? '<div class="empty" style="padding:20px 4px"><p>Anomaly detection runs on daily or weekly data.</p></div>'
      : a.length ? a.slice(0, 8).map(x => `<div class="list-row"><span><span class="pill ${x.direction === 'above' ? 'up' : 'down'}">${x.direction === 'above' ? '▲' : '▼'} ${x.direction}</span> ${esc(x.label)}</span><span class="num"><b>${fmt.money(x.actual)}</b><br><span class="faint" style="font-size:11.5px">expected ~${fmt.money(x.expected)} · z ${x.score.toFixed(1)}</span></span></div>`).join('')
      : '<div class="empty" style="padding:20px 4px"><div class="ill" data-ic="check" data-sz="22"></div><p>No unusual periods in this range.</p></div>';
    CIQ.hydrate($('#anomList'));
  }

  // ---------- insights ----------
  function renderInsights(ins) {
    const src = $('#insSrc'); src.hidden = false; src.className = 'src ' + ins.source;
    src.innerHTML = ins.source === 'ai' ? CIQ.ic('spark', 12) + 'AI · ' + esc(ins.model || 'Claude') : 'Rule engine';
    $('#insBody').innerHTML = `<div class="summary">${esc(ins.summary)}</div>
      <b style="font-size:12.5px">Key findings</b><ul>${ins.findings.map(f => `<li>${esc(f)}</li>`).join('')}</ul>
      <div style="margin-top:10px">${ins.recommendations.map(r => `<div class="rec"><span class="p ${r.priority}">${r.priority}</span><div><b>${esc(r.title)}</b><div>${esc(r.detail)}</div></div></div>`).join('')}</div>
      ${ins.fallback_reason && ins.source === 'rules' ? `<div class="help">${esc(ins.fallback_reason)}.</div>` : ''}
      <button class="btn sm" id="insAgain" style="margin-top:10px">${CIQ.ic('reset', 13)}Regenerate for current filters</button>`;
    $('#insAgain').onclick = genInsights;
  }
  async function genInsights() {
    const btn = $('#insBtn') || $('#insAgain'); if (btn) { btn.disabled = true; btn.classList.add('loading'); }
    $('#insBody').insertAdjacentHTML('afterbegin', '<div class="help" id="insWait"><span class="spinner" style="display:inline-block;vertical-align:middle;width:14px;height:14px;border-width:2px"></span> Analysing the data…</div>');
    try { const body = Object.fromEntries(params()); const r = await api(`/api/datasets/${DS}/insights/`, { method: 'POST', body: JSON.stringify({ ...body, use_ai: true }) }); renderInsights(r.insights);
      if (r.insights.source === 'rules' && r.insights.fallback_reason) toast('info', 'AI unavailable: ' + esc(r.insights.fallback_reason) + '. Insights were written by the rule engine.');
    } catch (e) { toast('error', esc(e.message)); const w = $('#insWait'); if (w) w.remove(); if (btn) { btn.disabled = false; btn.classList.remove('loading'); } }
  }
  const ib = $('#insBtn'); if (ib) ib.onclick = genInsights;

  // ---------- main load ----------
  async function load() {
    if (!validate()) return;
    const my = ++S.seq, p = params();
    history.replaceState(null, '', '?' + p.toString());
    document.body.style.cursor = 'progress';
    ['exPdf', 'exXlsx', 'exCsv'].forEach((id, i) => { const el = $('#' + id); if (el) el.href = `/export/${DS}/${['pdf', 'xlsx', 'csv'][i]}/?${p}`; });
    const sr = $('#saveReport'); if (sr) { const q = new URLSearchParams({ period: 'custom' }); if (S.last) { q.set('start', S.last.range.start); q.set('end', S.last.range.end); } ['category', 'region'].forEach(k => p.get(k) && q.set(k, p.get(k))); sr.href = '/reports/new/?' + q; }
    try {
      const d = await api(`/api/datasets/${DS}/overview/?${p}`);
      if (my !== S.seq) return;
      S.last = d;
      if (sr) { const q = new URLSearchParams({ period: 'custom', start: d.range.start, end: d.range.end }); ['category', 'region'].forEach(k => p.get(k) && q.set(k, p.get(k))); sr.href = '/reports/new/?' + q; }
      $('#rangeText').textContent = `${$('#preset').selectedOptions[0].text} · ${d.range.start} to ${d.range.end} · ${d.range.days} days` + (Object.keys(d.filters).length ? ' · ' + Object.values(d.filters).join(', ') : '');
      if (form.preset.value !== 'custom') { form.start.value = d.range.start; form.end.value = d.range.end; }
      renderKPIs(d); renderTrend(d); renderRegions(d); renderAnomalies(d);
      if (!d.kpis.current.orders) toast('info', 'No orders match these filters. Try a wider date range or clear a filter.');
      S.drill = {}; loadDrill(); loadPeriods(); loadModels(d);
    } catch (e) { toast('error', esc(e.message)); }
    finally { document.body.style.cursor = ''; }
  }

  // ---------- events ----------
  form.addEventListener('change', e => { $('#customDates').hidden = form.preset.value !== 'custom'; if (e.target.type === 'date' && form.preset.value !== 'custom') return; load(); });
  form.addEventListener('submit', e => { e.preventDefault(); load(); });
  $('#resetBtn').onclick = () => { form.reset(); $('#customDates').hidden = true; load(); };
  $('#trendMetric').addEventListener('click', e => { const b = e.target.closest('button'); if (!b || !S.last) return; S.metric = b.dataset.m; $$('#trendMetric button').forEach(x => x.setAttribute('aria-pressed', String(x === b))); renderTrend(S.last); });
  $('#periodGrain').addEventListener('click', e => { const b = e.target.closest('button'); if (!b) return; S.periodGrain = b.dataset.g; $$('#periodGrain button').forEach(x => x.setAttribute('aria-pressed', String(x === b))); loadPeriods(); });
  document.addEventListener('ciq:theme', () => { Object.values(cards).forEach(c => c.destroy()); if (S.last) { renderTrend(S.last); renderRegions(S.last); loadDrill(); loadPeriods(); loadModels(S.last); } });
  fromURL(); load();
});
})();
