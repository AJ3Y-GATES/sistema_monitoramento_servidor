const RealTimeChart = {

    instance: null,

    currentMetric: "cpu",

    maxPoints: 60,

    history: {
        labels: [], 
        cpu: [],
        ram: [],
        disco: [],
        temperatura: []
    },

    colors: {
        cpu: "#06b6d4",
        ram: "#f59e0b",
        disco: "#ef4444",
        temperatura: "#10b981"
    },

    labels: {
        cpu: "CPU (%)",
        ram: "RAM (%)",
        disco: "Disco (%)",
        temperatura: "Temperatura (°C)"
    },

    init(canvasId) {

        const canvas = document.getElementById(canvasId);

        if (!canvas) {
            console.error("Canvas não encontrado:", canvasId);
            return;
        }

        if (this.instance)
            this.instance.destroy();

        const ctx = canvas.getContext("2d");

        this.instance = new Chart(ctx, {

            type: "line",

            data: {
                labels: [],
                datasets: [{
                    label: this.labels.cpu,
                    data: [],
                    borderColor: this.colors.cpu,
                    backgroundColor: this.colors.cpu + "33",
                    fill: true,
                    tension: .35,
                    pointRadius: 2,
                    pointHoverRadius: 5,
                    borderWidth: 2
                }]
            },

            options: {
                responsive: true,
                maintainAspectRatio: false,
                animation: { duration: 400 },
                interaction: { intersect: false, mode: "index" },
                plugins: {
                    legend: { labels: { color: "#fff" } }
                },
                scales: {
                    x: {
                        ticks: { color: "#9ca3af" },
                        grid: { color: "rgba(255,255,255,.05)" }
                    },
                    y: {
                        beginAtZero: true,
                        max: 100,
                        ticks: { color: "#9ca3af" },
                        grid: { color: "rgba(255,255,255,.06)" }
                    }
                }
            }
        });
    },

    async loadHistory(url){

        try{
            const response = await fetch(url);

            if(!response.ok)
                throw new Error(response.status);

            const data = await response.json();

            // Reinicia o histórico incluindo os labels
            this.history = {
                labels: [],
                cpu: [],
                ram: [],
                disco: [],
                temperatura: []
            };

            data.forEach(item => {
                this.history.cpu.push(item.cpu);
                this.history.ram.push(item.ram);
                this.history.disco.push(item.disco);

                if(item.temperatura !== undefined)
                    this.history.temperatura.push(item.temperatura);

                // <-- ADICIONADO: Guarda a hora no histórico central
                this.history.labels.push(
                    new Date(item.timestamp).toLocaleTimeString([], {
                        hour: "2-digit",
                        minute: "2-digit"
                    })
                );
            });

            this.setMetric(this.currentMetric);
        }
        catch(err){
            console.error(err);
        }
    },

    setMetric(metric) {

        if (!this.instance) return;

        if (!this.history[metric]) return;

        this.currentMetric = metric;

        const dataset = this.instance.data.datasets[0];

        dataset.label = this.labels[metric];
        dataset.borderColor = this.colors[metric];
        dataset.backgroundColor = this.colors[metric] + "33";

        if (metric === "temperatura") {
            this.instance.options.scales.y.max = 100;
        } else {
            this.instance.options.scales.y.max = 100;
        }

        dataset.data = [...this.history[metric]];

        // <-- CORRIGIDO: Usa o array de tempo real em vez de i + 1
        this.instance.data.labels = [...this.history.labels];

        this.instance.update();
    },

    addPoint(payload) {

        if (!this.instance || !payload) return;

        // <-- ADICIONADO: Regista a hora do novo ponto em tempo real
        const now = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });
        this.history.labels.push(now);

        if (this.history.labels.length > this.maxPoints) {
            this.history.labels.shift();
        }

        const valores = {
            cpu: payload.cpu,
            ram: payload.ram,
            disco: payload.disco,
            temperatura: (() => {
                const temps = payload.temperaturas ??
                              payload.cpu?.temperaturas ??
                              {};

                const vals = Object.values(temps).filter(v => typeof v === "number");
                return vals.length ? Math.max(...vals) : null;
            })()
        };

        Object.entries(valores).forEach(([metric, value]) => {
            if (value === null || value === undefined) return;

            this.history[metric].push(Number(value));

            if (this.history[metric].length > this.maxPoints)
                this.history[metric].shift();
        });

        const dados = this.history[this.currentMetric];

        // <-- CORRIGIDO: Aplica a linha temporal ao gráfico
        this.instance.data.labels = [...this.history.labels];
        this.instance.data.datasets[0].data = [...dados];

        this.instance.update("none");
    },

    clear() {

        if (!this.instance) return;

        Object.keys(this.history).forEach(k => {
            this.history[k] = [];
        });

        this.instance.data.labels = [];
        this.instance.data.datasets[0].data = [];
        this.instance.update();
    }
};
window.RealTimeChart = RealTimeChart;