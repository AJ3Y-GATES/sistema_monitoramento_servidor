  // ─────────────────────────────────────────────
    //  Helpers
    // ─────────────────────────────────────────────
    function fmtMin(min) {
        if (!min && min !== 0) return "—";
        if (min < 60) return `${min}m`;
        const h = Math.floor(min / 60), m = min % 60;
        return m ? `${h}h ${m}m` : `${h}h`;
    }

    function fmtData(iso) {
        if (!iso) return "—";
        const d = new Date(iso);
        return d.toLocaleDateString("pt-PT") + " " + d.toLocaleTimeString("pt-PT", {hour:"2-digit", minute:"2-digit"});
    }

    function riscoClass(r) {
        if (!r) return "";
        const m = { alto:"risco-alto", medio:"risco-medio", baixo:"risco-baixo" };
        return m[r.toLowerCase()] || "";
    }

    function estadoClass(e) {
        return e === "resolvido" ? "est-resolvido" : "est-aberto";
    }

    // ─────────────────────────────────────────────
    //  Cards MTTR
    // ─────────────────────────────────────────────
    async function carregarMTTR() {
        const dias = document.getElementById("f-dias").value;
        try {
            const resp = await fetch(`/api/historico/mttr?dias=${dias}`);
            const d = await resp.json();

            // Cards
            const upEl = document.getElementById("card-uptime");
            upEl.className = "val text-cyan";
            upEl.innerHTML = `${d.uptime_global_pct}<span>%</span>`;

            const mtEl = document.getElementById("card-mttr");
            mtEl.className = "val text-main";
            mtEl.textContent = fmtMin(d.mttr_global_min);

            const incEl = document.getElementById("card-incidentes");
            incEl.className = "val text-danger";
            incEl.textContent = d.total_incidentes;

            // MTTR por servidor
            const lista = document.getElementById("mttr-servidores");
            if (!d.por_servidor.length) {
                lista.innerHTML = `<p style="color:var(--text-muted);font-size:14px">Sem dados no período.</p>`;
                return;
            }
            const maxMttr = Math.max(...d.por_servidor.map(s => s.mttr_min || 0), 1);
            lista.innerHTML = d.por_servidor.map(s => {
                const pct    = Math.min((s.mttr_min / maxMttr) * 100, 100);
                const cls    = pct < 33 ? "ok" : pct < 66 ? "med" : "bad";
                return `
                <div class="mttr-row">
                    <span class="srv-name">${s.servidor}</span>
                    <div class="barra-fundo">
                        <div class="barra-fill ${cls}" style="width:${pct}%"></div>
                    </div>
                    <span class="mttr-val">${fmtMin(s.mttr_min)}</span>
                </div>`;
            }).join("");

        } catch(e) {
            console.error("Erro MTTR:", e);
        }
    }

    // ─────────────────────────────────────────────
    //  Tabela de Incidentes
    // ─────────────────────────────────────────────
    async function carregarIncidentes() {
        const dias   = document.getElementById("f-dias").value;
        const estado = document.getElementById("f-estado").value;
        const tbody  = document.getElementById("tabela-incidentes");

        tbody.innerHTML = `<tr><td colspan="9" style="text-align:center;color:var(--text-muted);padding:30px">A carregar…</td></tr>`;

        try {
            let url = `/api/historico/incidentes?dias=${dias}`;
            if (estado) url += `&estado=${estado}`;

            const resp = await fetch(url);
            const inc  = await resp.json();

            if (!inc.length) {
                tbody.innerHTML = `<tr class="empty-row"><td colspan="9">Nenhum incidente encontrado no período.</td></tr>`;
                return;
            }

            tbody.innerHTML = inc.map(i => `
                <tr>
                    <td>${fmtData(i.data_inicio)}</td>
                    <td>${i.servidor}</td>
                    <td>${i.tipo_falha || "—"}</td>
                    <td style="max-width:160px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis" title="${i.servicos_afetados || ''}">${i.servicos_afetados || "—"}</td>
                    <td>${fmtMin(i.duracao_min)}</td>
                    <td>${fmtMin(i.mttr_min)}</td>
                    <td>${i.risco ? `<span class="risco-badge ${riscoClass(i.risco)}">${i.risco}</span>` : "—"}</td>
                    <td>${i.tecnico_responsavel || "—"}</td>
                    <td><span class="estado-badge ${estadoClass(i.estado)}">${i.estado || "—"}</span></td>
                </tr>`).join("");

        } catch(e) {
            tbody.innerHTML = `<tr class="empty-row"><td colspan="9">Erro ao carregar incidentes.</td></tr>`;
            console.error(e);
        }
    }

    // ─────────────────────────────────────────────
    //  Terminal de Logs
    // ─────────────────────────────────────────────
    const NIVEL_CLS = { INFO: "t-info", WARNING: "t-warn", WARN: "t-warn", ERROR: "t-err", FATAL: "t-err" };

    async function carregarLogs() {
        const viewer = document.getElementById("log-viewer");
        try {
            const resp = await fetch("/api/historico/logs?n=40");
            const logs = await resp.json();

            if (!logs.length) {
                viewer.innerHTML = `<span class="t-time">— Sem registos disponíveis —</span>`;
                return;
            }

            viewer.innerHTML = logs.map((l, idx) => {
                const hora  = new Date(l.data_hora).toLocaleTimeString("pt-PT");
                const cls   = NIVEL_CLS[l.nivel] || "t-info";
                const cursor = idx === logs.length - 1 ? ' <span class="cursor">_</span>' : '';
                return `<span class="log-line"><span class="t-time">${hora}</span> <span class="${cls}">${l.nivel}:</span> [${l.origem || "sys"}] ${l.mensagem}${cursor}</span>`;
            }).join("\n");

            viewer.scrollTop = viewer.scrollHeight;

        } catch(e) {
            viewer.innerHTML = `<span class="t-err">Erro ao carregar logs.</span>`;
        }
    }


    // ─────────────────────────────────────────────
    //  Exportar CSV
    // ─────────────────────────────────────────────
    function exportarCSV() {
        const dias = document.getElementById("f-dias").value;
        window.location.href = `/api/historico/exportar/csv?dias=${dias}`;
    }


// ─────────────────────────────────────────────
//  Rotinas de Manutencao Preventiva
// ─────────────────────────────────────────────
const MANUT_ICONES = {
    cpu:              "bi bi-cpu-fill",
    ram:              "bi bi-memory",
    disco:            "bi bi-database-fill",

    hardware_disco:   "bi bi-database-fill",
    hardware_ram:     "bi bi-memory",
    hardware_cpu:     "bi bi-thermometer-half",
    hardware_events:  "bi bi-exclamation-triangle-fill",

    degradacao_cpu:   "bi bi-cpu-fill",
    degradacao_ram:   "bi bi-memory",
    degradacao_disco: "bi bi-database-fill",
};

const MANUT_ESTADO_COR = {
    pendente:  { cor: "var(--danger)",  texto: "Pendente",  icone: "ph-clock"        },
    em_curso:  { cor: "var(--warning)", texto: "Em Curso",  icone: "ph-spinner"      },
    concluida: { cor: "var(--success)", texto: "Concluída", icone: "ph-check-circle" },
    cancelada: { cor: "var(--text-muted)", texto: "Cancelada", icone: "ph-x-circle"  },
};

function fmtPrazo(iso) {
    if (!iso) return "—";
    const d    = new Date(iso);
    const diff = d - Date.now();
    const h    = Math.floor(diff / 3600000);
    if (diff < 0)   return `<span style="color:var(--danger)">Expirado ${fmtData(iso)}</span>`;
    if (h < 1)      return `<span style="color:var(--danger)">Menos de 1h</span>`;
    if (h < 6)      return `<span style="color:var(--danger)">Em ~${h}h</span>`;
    if (h < 24)     return `<span style="color:var(--warning)">Em ~${h}h</span>`;
    return fmtData(iso);
}

async function carregarManutencoes() {
    const lista   = document.getElementById("manut-lista");
    const badge   = document.getElementById("badge-manut");
    const estado  = document.getElementById("f-manut-estado")?.value || "";
    const dias    = document.getElementById("f-dias")?.value || 30;

    if (!lista) return;
    lista.innerHTML = `<p style="color:var(--text-muted);font-size:14px;text-align:center;padding:20px">A carregar…</p>`;

    try {
        const resp = await fetch(`/api/historico/manutencoes?estado=${estado}&dias=${dias}`);
        const data = await resp.json();

        if (!data.length) {
            lista.innerHTML = `<p style="color:var(--text-muted);font-size:14px;text-align:center;padding:20px">
                <i class="ph ph-check-circle" style="color:var(--success)"></i> Nenhuma rotina pendente.</p>`;
            if (badge) badge.style.display = "none";
            return;
        }

        // Badge com total pendentes
        const pendentes = data.filter(m => m.estado === "pendente" || m.estado === "em_curso").length;
        if (badge) {
            badge.textContent   = pendentes;
            badge.style.display = pendentes > 0 ? "inline" : "none";
        }

        lista.innerHTML = data.map(m => {
            const ec    = MANUT_ESTADO_COR[m.estado] || MANUT_ESTADO_COR.pendente;
            const icone = MANUT_ICONES[m.componente] || "ph-wrench";
            const prio  = m.prioridade === "alta"
                ? `<span style="color:var(--danger);font-size:11px;font-weight:700;text-transform:uppercase">● Alta</span>`
                : `<span style="color:var(--warning);font-size:11px;font-weight:700;text-transform:uppercase">● Média</span>`;

            const acoes = m.estado !== "concluida" && m.estado !== "cancelada" ? `
                <div style="display:flex;gap:8px;margin-top:12px;flex-wrap:wrap">
                    ${m.estado === "pendente" ? `<button class="btn-manut" onclick="atualizarManut(${m.id},'em_curso')" style="border-color:var(--warning);color:var(--warning)">
                        <i class="ph ph-play"></i> Iniciar</button>` : ""}
                    ${m.estado === "em_curso" ? `<button class="btn-manut" onclick="atualizarManut(${m.id},'concluida')" style="border-color:var(--success);color:var(--success)">
                        <i class="ph ph-check"></i> Concluir</button>` : ""}
                    <button class="btn-manut" onclick="atualizarManut(${m.id},'cancelada')" style="border-color:var(--text-muted);color:var(--text-muted)">
                        <i class="ph ph-x"></i> Cancelar</button>
                </div>` : "";

            return `
            <div class="manut-card" id="manut-${m.id}">
                <div style="display:flex;align-items:flex-start;gap:16px">
                    <div style="width:42px;height:42px;border-radius:10px;background:rgba(255,255,255,0.06);display:flex;align-items:center;justify-content:center;font-size:22px;flex-shrink:0">
                        <i class="ph ${icone}" style="color:${ec.cor}"></i>
                    </div>
                    <div style="flex:1;min-width:0">
                        <div style="display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:6px">
                            <span style="font-weight:600;font-size:15px">${m.descricao}</span>
                            ${prio}
                            <span style="font-size:12px;color:${ec.cor};display:flex;align-items:center;gap:4px;margin-left:auto">
                                <i class="ph-fill ${ec.icone}"></i> ${ec.texto}
                            </span>
                        </div>
                        <p style="font-size:13px;color:var(--text-muted);margin-bottom:8px;line-height:1.5">${m.acao_sugerida}</p>
                        <div style="display:flex;gap:20px;font-size:12px;color:var(--text-muted);flex-wrap:wrap">
                            <span><i class="ph ph-clock"></i> Prazo: ${fmtPrazo(m.prazo)}</span>
                            <span><i class="ph ph-calendar-blank"></i> Criada: ${fmtData(m.criada_em)}</span>
                            ${m.horas_ate_critico ? `<span><i class="ph ph-warning"></i> Previsão: ~${m.horas_ate_critico}h</span>` : ""}
                        </div>
                        ${acoes}
                    </div>
                </div>
            </div>`;
        }).join("");

    } catch (err) {
        lista.innerHTML = `<p style="color:var(--danger);padding:20px">Erro ao carregar rotinas.</p>`;
        console.error(err);
    }
}

async function atualizarManut(id, estado) {
    try {
        const resp = await fetch(`/api/historico/manutencoes/${id}/estado`, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ estado })
        });
        if (!resp.ok) throw new Error("Erro ao actualizar");
        await carregarManutencoes();
    } catch (err) {
        console.error(err);
        alert("Erro ao actualizar rotina.");
    }
}

    // ─────────────────────────────────────────────
    //  Reload ao mudar filtros
    // ─────────────────────────────────────────────
    function recarregar() {
        carregarMTTR();
        carregarIncidentes();
        carregarManutencoes();
    }

    // ─────────────────────────────────────────────
    //  Arranque
    // ─────────────────────────────────────────────
    carregarMTTR();
    carregarIncidentes();
    carregarManutencoes();
    carregarLogs();
