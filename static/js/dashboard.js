// ─────────────────────────────────────────────
//  Configuração
// ─────────────────────────────────────────────
const INTERVALO_MS = 5000;

const LIMITES = {
  cpu:   { aviso: 60, critico: 80 },
  ram:   { aviso: 60, critico: 80 },
  disco: { aviso: 70, critico: 90 },
};

const CORES  = { normal: "text-cyan", aviso: "text-warning", critico: "text-danger" };
const TEXTOS = { normal: "Normal",    aviso: "Atenção",      critico: "Crítico"     };

// Mapeamento estado do serviço → classe CSS, texto e ícone (segue padrão lista-servicos)
const SERVICO_ESTADO = {
  running:        { cor: "text-cyan",    texto: "A correr",       icone: "bi bi-check-circle-fill", pulse: false },
  stopped:        { cor: "text-danger",  texto: "Parado",         icone: "bi bi-x-circle-fill",     pulse: true  },
  paused:         { cor: "text-warning", texto: "Pausado",        icone: "bi bi-pause-circle-fill", pulse: false },
  nao_encontrado: { cor: "text-warning", texto: "Não encontrado", icone: "bi bi-question-circle-fill",     pulse: false },
};


// ─────────────────────────────────────────────
//  Cache do último payload — usado pelo tooltip
// ─────────────────────────────────────────────
let _lastPayload = null;

function getEstado(valor, limites) {
  if (valor >= limites.critico) return "critico";
  if (valor >= limites.aviso)   return "aviso";
  return "normal";
}

// ─────────────────────────────────────────────
//  Atualizar cada card de métrica
// ─────────────────────────────────────────────
function atualizarMetrica(elementoId, valor, tipo) {
  const el = document.getElementById(elementoId);
  if (!el) { console.warn("Elemento não encontrado:", elementoId); return; }

  const estado = getEstado(valor, LIMITES[tipo]);
  const cor    = CORES[estado];

  el.className = `metric-value ${cor}`;
  el.innerHTML = `${valor.toFixed(1)}<span>%</span>`;

  const cardTop = el.closest(".card")?.querySelector(".card-top");
  if (cardTop) {
    const statusEl = cardTop.querySelector(".status-text");
    if (statusEl) {
      statusEl.className   = `status-text ${cor}${estado === "critico" ? " pulse" : ""}`;
      statusEl.textContent = TEXTOS[estado];
    }
  }
}

// ─────────────────────────────────────────────
//  Status geral no header
// ─────────────────────────────────────────────
function atualizarStatusGeral(m) {
  const statusEl = document.querySelector(".system-status");
  if (!statusEl) return;

  const estados = ["cpu", "ram", "disco"].map(t => getEstado(m[t], LIMITES[t]));

if (estados.includes("critico")) {

  statusEl.className = "system-status danger";

  statusEl.innerHTML = `
    <i class="bi bi-exclamation-octagon-fill"></i>
    Atenção Crítica
  `;

} else if (estados.includes("aviso")) {

  statusEl.className = "system-status warning";

  statusEl.innerHTML = `
    <i class="bi bi-exclamation-triangle-fill"></i>
    Atenção
  `;

} else {

  statusEl.className = "system-status ok";

  statusEl.innerHTML = `
    <i class="bi bi-check-circle-fill"></i>
    Sistema Online
  `;
}
}

// ─────────────────────────────────────────────
//  Atualizar lista de serviços (padrão lista-servicos)
// ─────────────────────────────────────────────
function atualizarServicos(servicos) {
  const container = document.getElementById("services-container");
  if (!container) { console.warn("Elemento #services-container não encontrado."); return; }

  if (!servicos || servicos.length === 0) {
    container.innerHTML = `<li><i class="ph ph-warning text-muted"></i> <div><strong>Sem dados</strong><span>Nenhum serviço disponível</span></div></li>`;
    return;
  }

  container.innerHTML = servicos.map(svc => {
    const estado = SERVICO_ESTADO[svc.estado] ?? SERVICO_ESTADO["nao_encontrado"];
    const pulseClass = estado.pulse ? " pulse" : "";

    return `<li>
      <i class="ph-fill ${estado.icone} ${estado.cor}${pulseClass}"></i>
      <div>
        <strong>${svc.display_name}</strong>
        <span>${estado.texto} — Início: ${svc.inicio}</span>
      </div>
    </li>`;
  }).join("");
}


// ─────────────────────────────────────────────
//  Atualizar card de temperatura
// ─────────────────────────────────────────────
function atualizarTemperatura(temperaturas) {
  const el       = document.getElementById("card-temperatura");
  const statusEl = document.getElementById("card-temp-status");
  if (!el) return;

  // temperaturas pode vir como dict {sensor: valor} ou ausente
  const valores = temperaturas && typeof temperaturas === "object"
    ? Object.values(temperaturas).filter(v => typeof v === "number" && v > 0)
    : [];

  if (!valores.length) {
    el.className   = "metric-value text-muted";
    el.innerHTML   = "N/D<span style='font-size:16px'> sem sensor</span>";
    if (statusEl) { statusEl.className = "status-text text-muted"; statusEl.textContent = "Sem dados"; }
    return;
  }

  const maxTemp = Math.max(...valores);
  let cor, estado;

  if (maxTemp >= 85) {
    cor    = "text-danger";  estado = "Crítico";
  } else if (maxTemp >= 70) {
    cor    = "text-warning"; estado = "Atenção";
  } else {
    cor    = "text-success"; estado = "Estável";
  }

  el.className = `metric-value ${cor}`;
  el.innerHTML = `${maxTemp.toFixed(1)}<span>°C</span>`;

  if (statusEl) {
    statusEl.className   = `status-text ${cor}`;
    statusEl.textContent = estado;
  }
}


// ─────────────────────────────────────────────
//  Tendências & Previsões
// ─────────────────────────────────────────────
const FORECAST_ICONES = {
  cpu:             "bi bi-cpu-fill",
  ram:             "bi bi-memory",
  disco:           "bi bi-database-fill",
  servico:         "bi bi-gear-fill",
  hardware_disco:  "bi bi-hdd-rack-fill",
  hardware_ram:    "bi bi-memory",
  hardware_cpu:    "bi bi-cpu-fill",
  hardware_events: "bi bi-exclamation-triangle-fill",
};
const FORECAST_CORES = {
  normal:  "text-cyan",
  aviso:   "text-warning",
  critico: "text-danger",
};

function slopeIcone(slope) {
  if (!slope && slope !== 0) return "";

  if (slope > 1.0)
    return ' <i class="bi bi-graph-up-arrow text-danger" title="Crescimento rápido"></i>';

  if (slope > 0.1)
    return ' <i class="bi bi-graph-up text-warning" title="Em crescimento"></i>';

  if (slope < -0.1)
    return ' <i class="bi bi-graph-down text-cyan" title="A diminuir"></i>';

  return ' <i class="bi bi-dash-lg text-muted" title="Estável"></i>';
}

async function buscarPrevisoes() {
  const container = document.getElementById("forecast-container");
  if (!container) return;

  try {
    const resp = await fetch("/metrics/forecast");

if (resp.status === 204) {
  container.innerHTML = `
    <li>
      <i class="bi bi-hourglass-split text-muted"></i>
      <div>
        <strong>A aguardar dados</strong>
        <span>O predictor corre a cada 5 minutos</span>
      </div>
    </li>
  `;
  return;
}
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);

    const dados = await resp.json();

    // Flatten todas as previsões — exclui serviços (já mostrados no card da esquerda)
    const previsoes = Object.values(dados).flat().filter(p => p.componente !== 'servico');

    if (!previsoes.length) {
      container.innerHTML = `<li><i class="ph ph-hourglass text-muted"></i> <div><strong>Sem previsões</strong><span>Dados insuficientes ainda</span></div></li>`;
      return;
    }

    // Ordena: crítico → aviso → normal
    const ordem = { critico: 0, aviso: 1, normal: 2 };
    previsoes.sort((a, b) => (ordem[a.nivel_risco] ?? 3) - (ordem[b.nivel_risco] ?? 3));

    container.innerHTML = previsoes.map(p => {
      const cor    = FORECAST_CORES[p.nivel_risco] ?? "text-muted";
      const icone  = FORECAST_ICONES[p.componente] ?? "ph-chart-line-up";
      const pulseC = p.nivel_risco === "critico" ? " pulse" : "";
      const horas  = p.horas_ate_critico ? ` — crítico em ~${p.horas_ate_critico}h` : "";
      const slope  = slopeIcone(p.tendencia_hora);

      return `<li>
        <i class="ph-fill ${icone} ${cor}${pulseC}"></i>
        <div>
          <strong>${p.mensagem}${slope}</strong>
          <span>${p.detalhe}${horas}</span>
        </div>
      </li>`;
    }).join("");

  } catch (err) {
    container.innerHTML = `<li><i class="ph ph-warning text-muted"></i> <div><strong>Erro</strong><span>${err.message}</span></div></li>`;
    console.error("Erro ao buscar previsões:", err);
  }
}

// ─────────────────────────────────────────────
//  Fetch à API — lê do agente Windows
// ─────────────────────────────────────────────
async function buscarMetricas() {
  try {
    const resp = await fetch("/api/metrics/latest/agent");

    if (resp.status === 204) {
      console.warn("Agente ainda não enviou dados.");
      return;
    }
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);

    const m = await resp.json();

    if (!m || m.cpu === undefined) {
      console.warn("Dados inválidos:", m);
      return;
    }

    console.log("Métricas do agente:", m);
    _lastPayload = m;

    atualizarMetrica("card-cpu",   m.cpu,   "cpu");
    atualizarMetrica("card-ram",   m.ram,   "ram");
    atualizarMetrica("card-disco", m.disco, "disco");
    atualizarStatusGeral(m);
    atualizarServicos(m.servicos ?? []);
    atualizarTemperatura(m.cpu?.temperaturas ?? m.temperaturas ?? {});

  } catch (err) {
    console.error("Erro ao buscar métricas do agente:", err);
  }
}


// ─────────────────────────────────────────────
//  Tooltip de detalhes dos cards
// ─────────────────────────────────────────────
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

// ─────────────────────────────────────────────
//  Arranque
// ─────────────────────────────────────────────
console.log("Dashboard JS carregado — modo agente Windows!");
buscarMetricas();
setInterval(buscarMetricas, INTERVALO_MS);

// Previsões — actualiza a cada 30s (predictor corre a cada 5 min)
buscarPrevisoes();
setInterval(buscarPrevisoes, 30000);
