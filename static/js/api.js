/**
 * api.js - Módulo de comunicação com o backend
 */

const API = {
    // Endpoints base
    ENDPOINTS: {
        METRICAS: "/api/metrics/latest/agent",
        PREVISOES: "/metrics/forecast"
    },

    /**
     * Busca as métricas mais recentes do agente
     * @returns {Promise<Object|null>}
     */
    async getMetrics() {
        try {
            const resp = await fetch(this.ENDPOINTS.METRICAS);
            
            if (resp.status === 204) {
                console.warn("Agente ainda não enviou dados.");
                return null;
            }
            if (!resp.ok) throw new Error(`HTTP ${resp.status}`);

            const data = await resp.json();
            return (data && data.cpu !== undefined) ? data : null;

        } catch (err) {
            console.error("Erro ao buscar métricas:", err);
            return null;
        }
    },

    /**
     * Busca as previsões do sistema
     * @returns {Promise<Object|null>}
     */
    async getForecasts() {
        try {
            const resp = await fetch(this.ENDPOINTS.PREVISOES);
            
            if (resp.status === 204) return { status: 'no_data' };
            if (!resp.ok) throw new Error(`HTTP ${resp.status}`);

            return await resp.json();
        } catch (err) {
            console.error("Erro ao buscar previsões:", err);
            return null;
        }
    }
};