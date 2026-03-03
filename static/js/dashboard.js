async function atualizarMetricas() {
    try {
        const response = await fetch("/metrics/latest");
        const data = await response.json();

        if (data.length > 0) {
            const ultima = data[0];

            const cpuEl = document.getElementById("cpu-value");
            const ramEl = document.getElementById("ram-value");
            const discoEl = document.getElementById("disco-value");

            cpuEl.textContent = ultima.cpu + "%";
            ramEl.textContent = ultima.ram + "%";
            discoEl.textContent = ultima.disco + "%";

            // Alerta visual CPU
            const cpuCard = document.getElementById("cpu-card");

            if (ultima.cpu > 80) {
                cpuCard.classList.add("alerta");
            } else {
                cpuCard.classList.remove("alerta");
            }
        }

    } catch (error) {
        console.error("Erro ao buscar métricas:", error);
    }
}

// Atualiza a cada 5 segundos
setInterval(atualizarMetricas, 5000);

// Executa imediatamente ao abrir
atualizarMetricas();