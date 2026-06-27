/**
 * tooltip.js - Módulo de gestão de tooltips de métricas
 */
/*
const _tooltip = document.getElementById("metric-tooltip");
let   _tooltipTimer = null;

function _corBarra(pct) {
  if (pct >= 85) return "var(--danger)";
  if (pct >= 60) return "var(--warning)";
  return "var(--cyan)";
}

function _buildTooltipCPU(m) {
  // Tenta cpu_raw (payload completo) com fallback para m.cpu (float resumido)
  const cpu     = (m.cpu_raw && typeof m.cpu_raw === "object") ? m.cpu_raw : {};
  const nucleos = Array.isArray(cpu.uso_por_nucleo) ? cpu.uso_por_nucleo : [];
  const pct     = typeof cpu.uso_total === "number" ? cpu.uso_total : (m.cpu || 0);

  console.log("[Tooltip CPU] cpu_raw=", m.cpu_raw, "pct=", pct);

  const rows = [
    ["Uso Total",        `${Number(pct).toFixed(1)}%`],
    ["Frequência",       cpu.frequencia_mhz ? `${cpu.frequencia_mhz} MHz` : "—"],
    ["Núcleos Físicos",  cpu.nucleo_fisicos  != null ? cpu.nucleo_fisicos  : "—"],
    ["Núcleos Lógicos",  cpu.nucleo_logicos  != null ? cpu.nucleo_logicos  : "—"],
  ];

  const nucleosHTML = nucleos.length
    ? `<div class="tooltip-row" style="flex-direction:column;align-items:flex-start;gap:4px">
         <span class="lbl" style="margin-bottom:4px">Uso por Núcleo</span>
         <div style="display:flex;flex-wrap:wrap;gap:6px">
           ${nucleos.map((v,i)=>`<span class="val" style="font-size:12px">C${i}: ${Number(v).toFixed(0)}%</span>`).join("")}
         </div>
       </div>`
    : "";

  return { icone: "ph-cpu", titulo: "CPU — Detalhes", rows, extra: nucleosHTML, pct };
}

function _buildTooltipRAM(m) {
  const mem = (m.memoria && typeof m.memoria === "object") ? m.memoria : {};
  const pct = typeof mem.ram_percent === "number" ? mem.ram_percent : (m.ram || 0);

  console.log("[Tooltip RAM] memoria=", m.memoria, "pct=", pct);

  const rows = [
    ["Uso",        `${Number(pct).toFixed(1)}%`],
    ["Usado",      mem.ram_usado_gb  != null ? `${Number(mem.ram_usado_gb).toFixed(2)} GB`  : `${Number(m.ram_free != null ? (m.ram/100*(m.ram_total_gb||0)) : 0).toFixed(2)} GB`],
    ["Livre",      mem.ram_livre_gb  != null ? `${Number(mem.ram_livre_gb).toFixed(2)} GB`  : (m.ram_free != null ? `${m.ram_free} GB` : "—")],
    ["Total",      mem.ram_total_gb  != null ? `${Number(mem.ram_total_gb).toFixed(2)} GB`  : "—"],
    ["Swap Usado", mem.swap_usado_gb != null ? `${Number(mem.swap_usado_gb).toFixed(2)} GB` : "—"],
    ["Swap Total", mem.swap_total_gb != null ? `${Number(mem.swap_total_gb).toFixed(2)} GB` : "—"],
  ];
  return { icone: "ph-memory", titulo: "RAM — Detalhes", rows, extra: "", pct };
}

function _buildTooltipDisco(m) {
  const disco = (m.disco_raw && typeof m.disco_raw === "object") ? m.disco_raw : {};
  const parts = Array.isArray(disco.partitions) ? disco.partitions : [];

  console.log("[Tooltip Disco] disco_raw=", m.disco_raw, "parts=", parts.length);

  const partsRows = parts.map(p => ({
    device: p.device || "?",
    fstype: p.fstype || "?",
    pct:    Number(p.percent  || 0),
    usado:  Number(p.usado_gb || 0),
    livre:  Number(p.livre_gb || 0),
    total:  Number(p.total_gb || 0),
  }));

  const rows = partsRows.flatMap(p => [
    [`${p.device} (${p.fstype})`,  `${p.pct.toFixed(1)}% usado`],
    ["Usado / Livre / Total",       `${p.usado.toFixed(1)} / ${p.livre.toFixed(1)} / ${p.total.toFixed(1)} GB`],
  ]);

  const ioRows = [
    ["IO Leituras",  disco.io_leituras     != null ? `${disco.io_leituras} ops`                              : "—"],
    ["IO Escritas",  disco.io_escritas     != null ? `${disco.io_escritas} ops`                              : "—"],
    ["Vol. Leitura", disco.io_leitura_bytes != null ? `${(disco.io_leitura_bytes/1e9).toFixed(2)} GB`        : "—"],
    ["Vol. Escrita", disco.io_escrita_bytes != null ? `${(disco.io_escrita_bytes/1e9).toFixed(2)} GB`        : "—"],
  ];

  const pct = partsRows.length ? partsRows[0].pct : (m.disco || 0);
  return { icone: "ph-database", titulo: "Disco — Detalhes", rows: [...rows, ...ioRows], extra: "", pct };
}

function _renderTooltip(data) {
  const { icone, titulo, rows, extra, pct } = data;
  const cor = _corBarra(pct);
  const rowsHTML = rows.map(([l, v]) =>
    `<div class="tooltip-row"><span class="lbl">${l}</span><span class="val" style="color:${cor}">${v}</span></div>`
  ).join("");
  return `
    <div class="tooltip-title"><i class="ph ${icone}"></i> ${titulo}</div>
    ${rowsHTML}
    ${extra}
    <div class="tooltip-bar-wrap">
      <div class="tooltip-bar" style="width:${Math.min(pct,100)}%;background:${cor}"></div>
    </div>`;
}

function mostrarTooltip(e, tipo) {
  if (!_tooltip || !_lastPayload) return;
  clearTimeout(_tooltipTimer);

  let data;
  if (tipo === "cpu")   data = _buildTooltipCPU(_lastPayload);
  if (tipo === "ram")   data = _buildTooltipRAM(_lastPayload);
  if (tipo === "disco") data = _buildTooltipDisco(_lastPayload);
  if (!data) return;

  _tooltip.innerHTML  = _renderTooltip(data);
  _tooltip.style.display = "block";
  _posicionarTooltip(e);
}

function _posicionarTooltip(e) {
  if (!_tooltip) return;
  const margin = 16;
  const tw = _tooltip.offsetWidth  || 300;
  const th = _tooltip.offsetHeight || 200;
  let x = e.clientX + margin;
  let y = e.clientY + margin;
  if (x + tw > window.innerWidth)  x = e.clientX - tw - margin;
  if (y + th > window.innerHeight) y = e.clientY - th - margin;
  _tooltip.style.left = x + "px";
  _tooltip.style.top  = y + "px";
}

function esconderTooltip() {
  _tooltipTimer = setTimeout(() => {
    if (_tooltip) _tooltip.style.display = "none";
  }, 120);
}

// Bind events to metric cards
document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll(".grid-saude .card[data-metric]").forEach(card => {
    const tipo = card.dataset.metric;
    card.addEventListener("mouseenter", e => mostrarTooltip(e, tipo));
    card.addEventListener("mousemove",  e => _posicionarTooltip(e));
    card.addEventListener("mouseleave", esconderTooltip);
  });
});

*/