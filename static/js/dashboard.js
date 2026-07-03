// dashboard.js

document.addEventListener("DOMContentLoaded", async () => {

    console.log("Dashboard inicializado");

    // ============================
    // Inicializa o gráfico
    // ============================

    RealTimeChart.init("realTimeChart");
    await RealTimeChart.loadHistory("/metrics/history");

    // ============================
    // Carrega métricas imediatamente
    // ============================

    buscarMetricas();
    buscarPrevisoes();

    // ============================
    // Atualizações automáticas
    // ============================

    setInterval(buscarMetricas, INTERVALO_MS);
    setInterval(buscarPrevisoes, 30000);

    // ============================
    // Clique dos cards
    // ============================

    document
        .querySelectorAll(".grid-saude .glass")
        .forEach(card => {

            card.addEventListener("click", () => {

                abrirModal(card.dataset.metric);

            });

        });

    // ============================
    // Fechar modal
    // ============================

    const modal = document.getElementById("meuModal");

    if (modal) {

        window.addEventListener("click", e => {

            if (e.target === modal) {

                fecharModal();

            }

        });

    }

    console.log("Dashboard pronto.");

});