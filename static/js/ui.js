/**
 * ui.js - Módulo de renderização de interface
 */

const UI = {
    // Atualiza o valor numérico e as cores de um card de métrica
    atualizarMetrica(elementoId, valor, tipo, limites) {
        const el = document.getElementById(elementoId);
        if (!el) return;

        const estado = this.getEstado(valor, limites[tipo]);
        const cor = this.CORES[estado];

        el.className = `metric-value ${cor}`;
        el.innerHTML = `${valor.toFixed(1)}<span>%</span>`;

        const cardTop = el.closest(".card")?.querySelector(".card-top");
        if (cardTop) {
            const statusEl = cardTop.querySelector(".status-text");
            if (statusEl) {
                statusEl.className = `status-text ${cor}${estado === "critico" ? " pulse" : ""}`;
                statusEl.textContent = this.TEXTOS[estado];
            }
        }
    },

    // Atualiza o status geral do sistema no topo
    atualizarStatusGeral(m, limites) {
        const statusEl = document.querySelector(".system-status");
        if (!statusEl) return;

        const estados = ["cpu", "ram", "disco"].map(t => this.getEstado(m[t], limites[t]));

        if (estados.includes("critico")) {
            statusEl.className = "system-status danger";
            statusEl.innerHTML = `<i class="bi bi-exclamation-octagon-fill"></i> Atenção Crítica`;
        } else if (estados.includes("aviso")) {
            statusEl.className = "system-status warning";
            statusEl.innerHTML = `<i class="bi bi-exclamation-triangle-fill"></i> Atenção`;
        } else {
            statusEl.className = "system-status ok";
            statusEl.innerHTML = `<i class="bi bi-check-circle-fill"></i> Sistema Online`;
        }
    },

    // Renderiza a lista de serviços
    atualizarServicos(servicos, estadosMap) {
        const container = document.getElementById("services-container");
        if (!container) return;

        if (!servicos || servicos.length === 0) {
            container.innerHTML = `<li><i class="ph ph-warning text-muted"></i> <div><strong>Sem dados</strong></div></li>`;
            return;
        }

        container.innerHTML = servicos.map(svc => {
            const estado = estadosMap[svc.estado] ?? estadosMap["nao_encontrado"];
            return `<li>
                <i class="ph-fill ${estado.icone} ${estado.cor} ${estado.pulse ? 'pulse' : ''}"></i>
                <div>
                    <strong>${svc.display_name}</strong>
                    <span>${estado.texto} — ${svc.inicio}</span>
                </div>
            </li>`;
        }).join("");
    },

    // Renderiza a temperatura
    atualizarTemperatura(temps) {
        const el = document.getElementById("card-temperatura");
        if (!el) return;
        const valores = Object.values(temps).filter(v => v > 0);
        const val = valores.length ? Math.max(...valores) : 0;
        
        el.innerHTML = val > 0 ? `${val.toFixed(1)}<span>°C</span>` : "N/D";
    },

    // Helpers de estado compartilhados
    getEstado(valor, limites) {
        if (valor >= limites.critico) return "critico";
        if (valor >= limites.aviso) return "aviso";
        return "normal";
    },

    CORES: { normal: "text-cyan", aviso: "text-warning", critico: "text-danger" },
    TEXTOS: { normal: "Normal", aviso: "Atenção", critico: "Crítico" }
};