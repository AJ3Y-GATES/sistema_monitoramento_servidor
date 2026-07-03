const SERVIDOR_ID = window._servidor_id || 1;

async function carregarConfiguracoes() {
    try {
        const res = await fetch(`/api/configuracoes?servidor_id=${SERVIDOR_ID}`);
        const cfg = await res.json();

        document.getElementById("cpu_threshold").value    = cfg.cpu_threshold;
        document.getElementById("ram_threshold").value    = cfg.ram_threshold;
        document.getElementById("disco_threshold").value  = cfg.disco_threshold;
        document.getElementById("algoritmo_principal").value = cfg.algoritmo_principal;
    } catch (e) {
        mostrarToast("Erro ao carregar configuracoes.", "erro");
    }
}

async function gravarThresholds() {
    const btn = document.getElementById("btn-thresholds");
    document.getElementById("erro-thresholds").textContent = "";
    btn.disabled = true;
    btn.innerHTML = '<i class="ph ph-spinner"></i> A gravar...';

    const body = {
        servidor_id:     SERVIDOR_ID,
        cpu_threshold:   parseFloat(document.getElementById("cpu_threshold").value),
        ram_threshold:   parseFloat(document.getElementById("ram_threshold").value),
        disco_threshold: parseFloat(document.getElementById("disco_threshold").value),
    };

    try {
        const res  = await fetch("/api/configuracoes/thresholds", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(body),
        });
        const data = await res.json();
        if (!res.ok) {
            document.getElementById("erro-thresholds").textContent = data.erro || "Erro desconhecido.";
            mostrarToast("Erro ao gravar.", "erro");
        } else {
            mostrarToast(data.msg, "sucesso");
        }
    } catch (e) {
        mostrarToast("Falha de conexao.", "erro");
    } finally {
        btn.disabled = false;
        btn.innerHTML = '<i class="ph ph-floppy-disk"></i> Gravar Thresholds';
    }
}

async function recalibrarIA() {
    const btn = document.getElementById("btn-ia");
    document.getElementById("erro-ia").textContent = "";
    btn.disabled = true;
    btn.innerHTML = '<i class="ph ph-spinner"></i> A recalibrar...';

    const body = {
        servidor_id:         SERVIDOR_ID,
        algoritmo_principal: document.getElementById("algoritmo_principal").value,
    };

    try {
        const res  = await fetch("/api/configuracoes/ia", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(body),
        });
        const data = await res.json();
        if (!res.ok) {
            document.getElementById("erro-ia").textContent = data.erro || "Erro desconhecido.";
            mostrarToast("Erro ao recalibrar.", "erro");
        } else {
            mostrarToast(data.msg, "sucesso");
        }
    } catch (e) {
        mostrarToast("Falha de conexao.", "erro");
    } finally {
        btn.disabled = false;
        btn.innerHTML = '<i class="ph ph-arrows-clockwise"></i> Recalibrar IA';
    }
}

function mostrarToast(msg, tipo) {
    const t = document.getElementById("toast");
    t.textContent = msg;
    t.className = "toast " + (tipo === "sucesso" ? "toast-sucesso" : "toast-erro");
    
    // Força reflow para a animação de entrada funcionar
    void t.offsetWidth;
    t.classList.add("show");

    setTimeout(() => {
        t.classList.remove("show");
        t.classList.add("hide");
        setTimeout(() => {
            t.className = "toast";
            t.textContent = "";
        }, 400); // tempo da animação de saída
    }, 3000);
}

document.addEventListener("DOMContentLoaded", carregarConfiguracoes);