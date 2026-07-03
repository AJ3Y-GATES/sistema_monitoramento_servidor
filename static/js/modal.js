// modal.js

function abrirModal(tipo) {

    if (!DashboardState.latest) {
        console.warn("Ainda não existem métricas.");
        return;
    }

    const modal = document.getElementById("meuModal");

    if (!modal)
        return;

    preencherModal(tipo);

    modal.style.display = "flex";

}

function fecharModal() {

    const modal = document.getElementById("meuModal");

    if (modal)
        modal.style.display = "none";

}

function preencherModal(tipo) {

    const dados = DashboardState.latest;

    const titulo = document.getElementById("modal-titulo");
    const icone = document.getElementById("modal-icon");
    const conteudo = document.getElementById("modal-conteudo");

    if (!titulo || !icone || !conteudo)
        return;

    let html = "";

    switch (tipo) {

        case "cpu":


            const cpu = dados.cpu_raw;

            html = `

                <div class="info-grid">

                    <div class="info-box">
                        <span>Modelo</span>
                        <strong>${cpu.modelo}</strong>
                    </div>

                    <div class="info-box">
                        <span>Frequência</span>
                        <strong>${cpu.frequencia_mhz} MHz</strong>
                    </div>

                    <div class="info-box">
                        <span>Núcleos físicos</span>
                        <strong>${cpu.nucleo_fisicos}</strong>
                    </div>

                    <div class="info-box">
                        <span>Núcleos lógicos</span>
                        <strong>${cpu.nucleo_logicos}</strong>
                    </div>

                    <div class="info-box">
                        <span>Uso</span>
                        <strong>${dados.cpu}%</strong>
                    </div>

                    <div class="info-box">
                        <span>Arquitetura</span>
                        <strong>${cpu.arquitetura ?? "N/D"}</strong>
                    </div>

                </div>

            `;

            if (cpu.temperaturas) {

                html += "<h3>Sensores</h3>";

                Object.entries(cpu.temperaturas).forEach(([sensor, temp]) => {

                    html += `
                        <div class="info-box">
                            <span>${sensor}</span>
                            <strong>${temp} °C</strong>
                        </div>
                    `;

                });

            }

        break;

        case "ram":


            const ram = dados.memoria;

            html = `

                <div class="info-grid">

                    <div class="info-box">
                        <span>Total</span>
                        <strong>${ram.ram_total_gb} GB</strong>
                    </div>

                    <div class="info-box">
                        <span>Usada</span>
                        <strong>${ram.ram_usado_gb} GB</strong>
                    </div>

                    <div class="info-box">
                        <span>Livre</span>
                        <strong>${ram.ram_livre_gb} GB</strong>
                    </div>

                    <div class="info-box">
                        <span>Uso</span>
                        <strong>${ram.ram_percent}%</strong>
                    </div>

                    <div class="info-box">
                        <span>Swap</span>
                        <strong>${ram.swap_percent}%</strong>
                    </div>

                </div>

            `;

            if (ram.modulos?.length) {

                html += "<h3>Módulos</h3>";

                ram.modulos.forEach(modulo => {

                    html += `

                        <div class="module">

                            <strong>${modulo.fabricante}</strong>

                            <p>${modulo.capacidade_gb} GB</p>

                            <p>${modulo.velocidade_mhz} MHz</p>

                            <small>${modulo.part_number}</small>

                        </div>

                    `;

                });

            }

        break;

        case "disco":


            const hw = dados.disco_raw.hardware[0];

            html = `

                <div class="info-grid">

                    <div class="info-box">
                        <span>Modelo</span>
                        <strong>${hw.modelo}</strong>
                    </div>

                    <div class="info-box">
                        <span>Capacidade</span>
                        <strong>${hw.tamanho_gb} GB</strong>
                    </div>

                    <div class="info-box">
                        <span>Interface</span>
                        <strong>${hw.interface}</strong>
                    </div>

                    <div class="info-box">
                        <span>Firmware</span>
                        <strong>${hw.firmware}</strong>
                    </div>

                    <div class="info-box">
                        <span>Serial</span>
                        <strong>${hw.serial}</strong>
                    </div>

                    <div class="info-box">
                        <span>Estado</span>
                        <strong>${hw.status}</strong>
                    </div>

                </div>

                <h3>Partições</h3>

                <table class="table">

                    <thead>

                        <tr>

                            <th>Unidade</th>
                            <th>Total</th>
                            <th>Usado</th>
                            <th>Livre</th>
                            <th>%</th>

                        </tr>

                    </thead>

                    <tbody>

                        ${dados.disco_raw.partitions.map(p => `

                            <tr>

                                <td>${p.mountpoint}</td>

                                <td>${p.total_gb} GB</td>

                                <td>${p.usado_gb} GB</td>

                                <td>${p.livre_gb} GB</td>

                                <td>${p.percent}%</td>

                            </tr>

                        `).join("")}

                    </tbody>

                </table>

                <h3>I/O</h3>

                <div class="info-grid">

                    <div class="info-box">
                        <span>Leituras</span>
                        <strong>${dados.disco_raw.io_leituras}</strong>
                    </div>

                    <div class="info-box">
                        <span>Escritas</span>
                        <strong>${dados.disco_raw.io_escritas}</strong>
                    </div>

                </div>

            `;

        break;

    }

    conteudo.innerHTML = html;

    if (window.RealTimeChart)
        RealTimeChart.setMetric(tipo);

}