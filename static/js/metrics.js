// metrics.js

const INTERVALO_MS = 5000;

const DashboardState = {
    latest: null
};

const LIMITES = {
    cpu:   { aviso: 60, critico: 80 },
    ram:   { aviso: 60, critico: 80 },
    disco: { aviso: 70, critico: 90 }
};

const CORES = {
    normal: "text-cyan",
    aviso: "text-warning",
    critico: "text-danger"
};

const TEXTOS = {
    normal: "Normal",
    aviso: "Atenção",
    critico: "Crítico"
};

const SERVICO_ESTADO = {

    running: {
        cor: "text-cyan",
        texto: "A correr",
        icone: "bi bi-check-circle-fill",
        pulse: false
    },

    stopped: {
        cor: "text-danger",
        texto: "Parado",
        icone: "bi bi-x-circle-fill",
        pulse: true
    },

    paused: {
        cor: "text-warning",
        texto: "Pausado",
        icone: "bi bi-pause-circle-fill",
        pulse: false
    },

    nao_encontrado: {
        cor: "text-warning",
        texto: "Não encontrado",
        icone: "bi bi-question-circle-fill",
        pulse: false
    }

};

function getEstado(valor, limites) {

    if (valor >= limites.critico)
        return "critico";

    if (valor >= limites.aviso)
        return "aviso";

    return "normal";

}

function atualizarMetrica(id, valor, tipo) {

    const el = document.getElementById(id);

    if (!el)
        return;

    const estado = getEstado(valor, LIMITES[tipo]);

    el.className = `metric-value ${CORES[estado]}`;

    el.innerHTML = `${valor.toFixed(1)}<span>%</span>`;

    const status = el
        .closest(".card")
        ?.querySelector(".status-text");

    if (status) {

        status.className =
            `status-text ${CORES[estado]} ${estado === "critico" ? "pulse" : ""}`;

        status.textContent = TEXTOS[estado];

    }

}

function atualizarStatusGeral(m) {

    const el = document.querySelector(".system-status");

    if (!el)
        return;

    const estados = [

        getEstado(m.cpu, LIMITES.cpu),
        getEstado(m.ram, LIMITES.ram),
        getEstado(m.disco, LIMITES.disco)

    ];

    if (estados.includes("critico")) {

        el.className = "system-status danger";

        el.innerHTML = `
            <i class="bi bi-exclamation-octagon-fill"></i>
            Atenção Crítica
        `;

        return;

    }

    if (estados.includes("aviso")) {

        el.className = "system-status warning";

        el.innerHTML = `
            <i class="bi bi-exclamation-triangle-fill"></i>
            Atenção
        `;

        return;

    }

    el.className = "system-status ok";

    el.innerHTML = `
        <i class="bi bi-check-circle-fill"></i>
        Sistema Online
    `;

}

function atualizarServicos(lista) {

    const container =
        document.getElementById("services-container");

    if (!container)
        return;

    if (!lista || !lista.length) {

        container.innerHTML = `
            <li>
                <i class="bi bi-question-circle"></i>
                <div>
                    <strong>Sem serviços</strong>
                    <span>Nenhum dado recebido</span>
                </div>
            </li>
        `;

        return;

    }

    container.innerHTML = lista.map(servico => {

        const estado =
            SERVICO_ESTADO[servico.estado] ??
            SERVICO_ESTADO.nao_encontrado;

        return `

        <li>

            <i class="${estado.icone} ${estado.cor} ${estado.pulse ? "pulse" : ""}"></i>

            <div>

                <strong>${servico.display_name}</strong>

                <span>${estado.texto}</span>

            </div>

        </li>

        `;

    }).join("");

}

function atualizarTemperatura(temperaturas) {

    const valor =
        document.getElementById("card-temperatura");

    const status =
        document.getElementById("card-temp-status");

    if (!valor)
        return;

    const temps =
        Object.values(temperaturas ?? {})
        .filter(v => typeof v === "number");

    if (!temps.length) {

        valor.className = "metric-value text-muted";

        valor.innerHTML = "N/D";

        if (status) {

            status.className = "status-text text-muted";

            status.textContent = "Sem sensor";

        }

        return;

    }

    const max = Math.max(...temps);

    let cor = "text-success";

    let texto = "Estável";

    if (max >= 85) {

        cor = "text-danger";
        texto = "Crítico";

    }

    else if (max >= 70) {

        cor = "text-warning";
        texto = "Atenção";

    }

    valor.className = `metric-value ${cor}`;

    valor.innerHTML = `${max.toFixed(1)}<span>°C</span>`;

    if (status) {

        status.className = `status-text ${cor}`;

        status.textContent = texto;

    }

}

async function buscarMetricas() {

    try {

        const response =
            await fetch("/api/metrics/latest/agent");

        if (response.status === 204)
            return;

        if (!response.ok)
            throw new Error(response.status);

        const dados =
            await response.json();

        DashboardState.latest = dados;

        atualizarMetrica("card-cpu", dados.cpu, "cpu");

        atualizarMetrica("card-ram", dados.ram, "ram");

        atualizarMetrica("card-disco", dados.disco, "disco");

        atualizarStatusGeral(dados);

        atualizarServicos(dados.servicos);

        atualizarTemperatura(
            dados.cpu?.temperaturas ??
            dados.temperaturas ??
            {}
        );

        RealTimeChart.addPoint(dados);

    }

    catch (e) {

        console.error("Erro:", e);

    }

}