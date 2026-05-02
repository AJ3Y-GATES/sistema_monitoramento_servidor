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
/*   function exportarCSV() {
        const dias = document.getElementById("f-dias").value;
        window.location.href = `/api/historico/exportar/csv?dias=${dias}`;
    }*/

    // ─────────────────────────────────────────────
    //  Reload ao mudar filtros
    // ─────────────────────────────────────────────
    function recarregar() {
        carregarMTTR();
        carregarIncidentes();
    }

    // ─────────────────────────────────────────────
    //  Arranque
    // ─────────────────────────────────────────────
    carregarMTTR();
    carregarIncidentes();
    carregarLogs();
