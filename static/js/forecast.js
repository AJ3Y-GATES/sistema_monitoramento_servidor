const FORECAST_ICONES = {
    cpu: "bi bi-cpu-fill",
    ram: "bi bi-memory",
    disco: "bi bi-database-fill",
    servico: "bi bi-gear-fill",
    hardware_cpu: "bi bi-cpu-fill",
    hardware_ram: "bi bi-memory",
    hardware_disco: "bi bi-hdd-fill",
    hardware_events: "bi bi-exclamation-triangle-fill"
};

const FORECAST_CORES = {
    normal: "text-cyan",
    aviso: "text-warning",
    critico: "text-danger"
};

function slopeIcone(valor) {

    if (valor === null || valor === undefined)
        return "";

    if (valor > 1)
        return '<i class="bi bi-graph-up-arrow text-danger ms-1"></i>';

    if (valor > 0.1)
        return '<i class="bi bi-graph-up text-warning ms-1"></i>';

    if (valor < -0.1)
        return '<i class="bi bi-graph-down text-cyan ms-1"></i>';

    return '<i class="bi bi-dash-lg text-muted ms-1"></i>';
}

async function buscarPrevisoes() {

    const container = document.getElementById("forecast-container");

    if (!container)
        return;

    try {

        const response = await fetch("/metrics/forecast");

        if (response.status === 204) {

            container.innerHTML = `
                <li>
                    <i class="bi bi-hourglass-split text-muted"></i>
                    <div>
                        <strong>A aguardar dados</strong>
                        <span>O predictor executa a cada 5 minutos.</span>
                    </div>
                </li>
            `;

            return;
        }

        if (!response.ok)
            throw new Error(response.status);

        const dados = await response.json();

        let previsoes = [];

        Object.values(dados).forEach(lista => {

            lista.forEach(item => {

                if (item.componente !== "servico")
                    previsoes.push(item);

            });

        });

        if (previsoes.length === 0) {

            container.innerHTML = `
                <li>
                    <i class="bi bi-check-circle-fill text-success"></i>
                    <div>
                        <strong>Sem previsões críticas</strong>
                        <span>Todos os componentes estão estáveis.</span>
                    </div>
                </li>
            `;

            return;
        }

        const ordem = {
            critico: 0,
            aviso: 1,
            normal: 2
        };

        previsoes.sort((a, b) => {

            return (ordem[a.nivel_risco] ?? 3) -
                   (ordem[b.nivel_risco] ?? 3);

        });

        container.innerHTML = previsoes.map(item => {

            const cor =
                FORECAST_CORES[item.nivel_risco] ??
                "text-muted";

            const icone =
                FORECAST_ICONES[item.componente] ??
                "bi bi-bar-chart-fill";

            const pulse =
                item.nivel_risco === "critico"
                ? " pulse"
                : "";

            const tempo =
                item.horas_ate_critico
                ? `<br><small>Crítico em aproximadamente ${item.horas_ate_critico}h</small>`
                : "";

            return `

                <li>

                    <i class="${icone} ${cor}${pulse}"></i>

                    <div>

                        <strong>

                            ${item.mensagem}

                            ${slopeIcone(item.tendencia_hora)}

                        </strong>

                        <span>

                            ${item.detalhe}

                            ${tempo}

                        </span>

                    </div>

                </li>

            `;

        }).join("");

    }

    catch (err) {

        console.error(err);

        container.innerHTML = `
            <li>
                <i class="bi bi-exclamation-circle text-danger"></i>
                <div>
                    <strong>Erro</strong>
                    <span>Não foi possível carregar as previsões.</span>
                </div>
            </li>
        `;
    }
}

function iniciarForecast() {

    buscarPrevisoes();

    setInterval(
        buscarPrevisoes,
        30000
    );

}