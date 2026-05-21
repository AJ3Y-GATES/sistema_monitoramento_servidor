// ─────────────────────────────────────────────
//  Central de Alertas — lê dados reais da BD
// ─────────────────────────────────────────────
const INTERVALO_MS    = 10000; // actualiza a cada 10s
let   filtroActivo    = "todos";

// ── Ícones e classes por tipo de alerta ──────
const TIPO_CONFIG = {
  cpu:            { icon: "bi bi-cpu-fill",              classe: "alert-critical", label: "CPU Alta"       },
  ram:            { icon: "bi bi-memory",           classe: "alert-warning",  label: "RAM Alta"       },
  disco:          { icon: "bi bi-database-fill",         classe: "alert-warning",  label: "Disco Cheio"    },
  servico_parado: { icon: "bi bi-exclamation-octagon-fill",  classe: "alert-critical", label: "Serviço Parado" },
  default:        { icon:  "bi bi-info-circle-fill",             classe: "alert-info",     label: "Info"           },
};

function getTipoConfig(tipo) {
  const base = (tipo || "").split("::")[0];
  return TIPO_CONFIG[base] || TIPO_CONFIG.default;
}

// ── Formatar data/hora ────────────────────────
function formatarData(isoString) {
  if (!isoString) return "—";
  const d = new Date(isoString);
  const agora = new Date();
  const diffMs = agora - d;
  const diffMin = Math.floor(diffMs / 60000);
  const diffH   = Math.floor(diffMs / 3600000);

  if (diffMin < 1)   return "Agora mesmo";
  if (diffMin < 60)  return `Há ${diffMin} min`;
  if (diffH   < 24)  return `Há ${diffH}h`;
  return d.toLocaleDateString("pt-PT") + " " + d.toLocaleTimeString("pt-PT", { hour: "2-digit", minute: "2-digit" });
}

// ── Renderizar um alerta ──────────────────────
function renderAlerta(a) {
  const tipoBase = a.tipo_base || (a.tipo || "").split("::")[0];
  const cfg   = getTipoConfig(a.tipo);
  const valor = a.valor > 0 ? `${a.valor}% (limite: ${a.limite}%)` : "";
  const resolvido = a.status === "resolvido";
  const servicoNome = a.servico_nome || ((a.tipo || "").includes("::") ? a.tipo.split("::")[1] : null);
  const titulo = tipoBase === "servico_parado" && servicoNome
    ? `${cfg.label} (${servicoNome}) — ${a.servidor || "Servidor " + a.servidor_id}`
    : `${cfg.label} — ${a.servidor || "Servidor " + a.servidor_id}`;

  return `
    <div class="alert-item glass ${cfg.classe} ${resolvido ? "resolvido" : ""}" data-id="${a.id}" data-tipo="${tipoBase}">
      <div class="alert-icon bg-${cfg.classe.replace("alert-", "")}-glow">
        <i class="ph ${cfg.icon}"></i>
      </div>
      <div class="alert-body">
        <h3>${titulo}</h3>
        <p>${valor ? `Valor actual: <strong>${valor}</strong>` : "Serviço fora do ar"}</p>
      </div>
      <div class="alert-meta">
        <span class="time">${formatarData(a.data_alerta)}</span>
        ${!resolvido
          ? `<!-- <button class="btn-action" onclick="resolverAlerta(${a.id})">Resolver</button> --> `
          : `<span class="badge-resolvido">Resolvido</span>`
        }
      </div>
    </div>
  `;
}

// ── Carregar alertas da BD ────────────────────
async function carregarAlertas() {
  try {
    const resp = await fetch("/alerts");
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    const alertas = await resp.json();

    // Actualiza contador no badge do menu
    const activos = alertas.filter(a => a.status === "ativo").length;
    document.querySelectorAll(".badge-pulse").forEach(el => {
      el.textContent = activos;
      el.style.display = activos > 0 ? "inline" : "none";
    });

    // Filtra conforme o filtro activo
    const filtrados = filtroActivo === "todos"
      ? alertas
      : alertas.filter(a => (a.tipo_base || (a.tipo || "").split("::")[0]) === filtroActivo);

    const container = document.getElementById("alertas-lista");
    if (!container) return;

    if (filtrados.length === 0) {
      container.innerHTML = `
        <div class="alert-item glass alert-info">
          <div class="alert-icon bg-info-glow"><i class="ph ph-check-circle"></i></div>
          <div class="alert-body"><h3>Sem alertas</h3><p>Nenhum alerta encontrado para este filtro.</p></div>
        </div>`;
      return;
    }

    container.innerHTML = filtrados.map(renderAlerta).join("");

  } catch (err) {
    console.error("Erro ao carregar alertas:", err);
  }
}

// ── Resolver alerta ───────────────────────────
/*async function resolverAlerta(id) {
  try {
    const resp = await fetch(`/alerts/resolve/${id}`, { method: "GET" });
    if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
    await carregarAlertas(); // Recarrega a lista
  } catch (err) {
    console.error("Erro ao resolver alerta:", err);
  }
}
*/

// ── Filtros ───────────────────────────────────
function setFiltro(tipo) {
  filtroActivo = tipo;
  document.querySelectorAll(".filtro-btn").forEach(btn => {
    btn.classList.toggle("active", btn.dataset.tipo === tipo);
  });
  carregarAlertas();
}

// ── Arranque ──────────────────────────────────
console.log("Alertas JS carregado!");
carregarAlertas();
setInterval(carregarAlertas, INTERVALO_MS);
