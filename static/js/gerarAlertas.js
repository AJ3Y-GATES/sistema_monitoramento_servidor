/**
 * alerts.js - Módulo de gestão de previsões e alertas
 */

const Alerts = {
    // Definições de UI para os diferentes tipos de previsão
    ICONES: {
        cpu:             "bi bi-cpu-fill",
        ram:             "bi bi-memory",
        disco:           "bi bi-database-fill",
        servico:         "bi bi-gear-fill",
        hardware_disco:  "bi bi-hdd-rack-fill",
        hardware_ram:    "bi bi-memory",
        hardware_cpu:    "bi bi-cpu-fill",
        hardware_events: "bi bi-exclamation-triangle-fill",
    },
    
    CORES: {
        normal:  "text-cyan",
        aviso:   "text-warning",
        critico: "text-danger",
    },

    // Calcula o ícone de tendência baseado no slope (declive)
    getSlopeIcone(slope) {
        if (!slope && slope !== 0) return "";
        if (slope > 1.0) return ' <i class="bi bi-graph-up-arrow text-danger" title="Crescimento rápido"></i>';
        if (slope > 0.1) return ' <i class="bi bi-graph-up text-warning" title="Em crescimento"></i>';
        if (slope < -0.1) return ' <i class="bi bi-graph-down text-cyan" title="A diminuir"></i>';
        return ' <i class="bi bi-dash-lg text-muted" title="Estável"></i>';
    },

    // Renderiza a lista de previsões no container fornecido
    render(previsoes, containerId = "forecast-container") {
        const container = document.getElementById(containerId);
        if (!container) return;

        if (!previsoes || previsoes.length === 0) {
            container.innerHTML = `<li><i class="ph ph-hourglass text-muted"></i> <div><strong>Sem previsões</strong><span>Dados insuficientes</span></div></li>`;
            return;
        }

        // Ordenação: Crítico -> Aviso -> Normal
        const ordem = { critico: 0, aviso: 1, normal: 2 };
        previsoes.sort((a, b) => (ordem[a.nivel_risco] ?? 3) - (ordem[b.nivel_risco] ?? 3));

        container.innerHTML = previsoes.map(p => {
            const cor    = this.CORES[p.nivel_risco] ?? "text-muted";
            const icone  = this.ICONES[p.componente] ?? "ph-chart-line-up";
            const pulseC = p.nivel_risco === "critico" ? " pulse" : "";
            const horas  = p.horas_ate_critico ? ` — crítico em ~${p.horas_ate_critico}h` : "";
            const slope  = this.getSlopeIcone(p.tendencia_hora);

            return `<li>
                <i class="ph-fill ${icone} ${cor}${pulseC}"></i>
                <div>
                    <strong>${p.mensagem}${slope}</strong>
                    <span>${p.detalhe}${horas}</span>
                </div>
            </li>`;
        }).join("");
    },

    // Lógica para buscar os dados na API
    async fetchAndRender() {
        const container = document.getElementById("forecast-container");
        try {
            const resp = await fetch("/metrics/forecast");
            if (resp.status === 204) {
                container.innerHTML = `<li><i class="bi bi-hourglass-split text-muted"></i> <div><strong>A aguardar dados</strong><span>Predictor corre a cada 5 min</span></div></li>`;
                return;
            }
            if (!resp.ok) throw new Error(`HTTP ${resp.status}`);

            const dados = await resp.json();
            const previsoes = Object.values(dados).flat().filter(p => p.componente !== 'servico');
            this.render(previsoes);
        } catch (err) {
            console.error("Erro ao buscar previsões:", err);
        }
    }
};