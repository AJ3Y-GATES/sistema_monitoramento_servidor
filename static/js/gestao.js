  // ─────────────────────────────────────────────
    //  Helpers
    // ─────────────────────────────────────────────
    function toast(msg, tipo = "ok") {
        const el = document.getElementById("toast");
        el.textContent = msg;
        el.className = `toast ${tipo} show`;
        setTimeout(() => el.className = "toast", 3000);
    }

    function avatarCor(nivel) {
        return nivel === "admin" ? "cyan" : "";
    }

    function badgeNivel(nivel) {
        return `<span class="badge ${nivel}">${nivel === "admin" ? "Admin" : "Técnico"}</span>`;
    }

    // ─────────────────────────────────────────────
    //  Listar Técnicos
    // ─────────────────────────────────────────────
    async function carregarTecnicos() {
        const lista = document.getElementById("team-list");
        try {
            const resp = await fetch("/tecnico/");
            const tecnicos = await resp.json();

            if (!tecnicos.length) {
                lista.innerHTML = `
                    <div class="empty-state">
                        <i class="bi bi-people"></i>
                        Nenhum operador registado ainda.
                    </div>`;
                return;
            }

            lista.innerHTML = tecnicos.map(t => `
                <div class="user-card" id="user-${t.id}">
                    <div class="avatar ${avatarCor(t.nivel)}">
                        <i class="bi bi-person-fill${t.nivel === "admin" ? "" : ""}"></i>
                    </div>
                    <div class="user-info">
                        <strong>${t.nome}</strong>
                        <span>${t.email} &nbsp;${badgeNivel(t.nivel)}</span>
                    </div>
                    <div class="actions">
                        <button class="icon-btn edit" title="Editar" onclick="abrirEdicao(${t.id}, '${t.nome}', '${t.email}', '${t.nivel}')">
                            <i class="bi bi-pencil"></i>
                        </button>
                        <button class="icon-btn del" title="Eliminar" onclick="eliminarTecnico(${t.id})">
                            <i class="bi bi-trash"></i>
                        </button>
                    </div>
                </div>`).join("");
        } catch {
            lista.innerHTML = `
                <div class="empty-state">
                    <i class="bi bi-exclamation-triangle"></i>
                    Erro ao carregar operadores.
                </div>`;
        }
    }

    // ─────────────────────────────────────────────
    //  Criar Técnico
    // ─────────────────────────────────────────────
    async function criarTecnico() {
        const nome  = document.getElementById("f-nome").value.trim();
        const email = document.getElementById("f-email").value.trim();
        const senha = document.getElementById("f-senha").value;
        const nivel = document.getElementById("f-nivel").value;

        if (!nome || !email || !senha) {
            toast("Preenche todos os campos obrigatórios.", "err"); return;
        }

        const btn = document.getElementById("btn-criar");
        btn.disabled = true;
        btn.innerHTML = `<span class="spinner"></span> A provisionar…`;

        try {
            const resp = await fetch("/tecnico/", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ nome, email, senha, nivel }),
            });
            const data = await resp.json();

            if (!resp.ok) { toast(data.erro || "Erro ao criar técnico.", "err"); return; }

            toast(`✓ ${nome} adicionado com sucesso!`);
            document.getElementById("f-nome").value  = "";
            document.getElementById("f-email").value = "";
            document.getElementById("f-senha").value = "";
            document.getElementById("f-nivel").value = "tecnico";
            carregarTecnicos();
        } catch {
            toast("Erro de ligação ao servidor.", "err");
        } finally {
            btn.disabled = false;
            btn.innerHTML = `Provisionar Acesso <i class="bi bi-arrow-right-circle-fill"></i>`;
        }
    }

    // ─────────────────────────────────────────────
    //  Editar Técnico
    // ─────────────────────────────────────────────
    function abrirEdicao(id, nome, email, nivel) {
        document.getElementById("e-id").value    = id;
        document.getElementById("e-nome").value  = nome;
        document.getElementById("e-email").value = email;
        document.getElementById("e-senha").value = "";
        document.getElementById("e-nivel").value = nivel;
        document.getElementById("modal-editar").classList.add("open");
    }

    function fecharModal() {
        document.getElementById("modal-editar").classList.remove("open");
    }

    async function salvarEdicao() {
        const id    = document.getElementById("e-id").value;
        const nome  = document.getElementById("e-nome").value.trim();
        const email = document.getElementById("e-email").value.trim();
        const senha = document.getElementById("e-senha").value;
        const nivel = document.getElementById("e-nivel").value;

        const payload = { nome, email, nivel };
        if (senha) payload.senha = senha;

        try {
            const resp = await fetch(`/tecnico/${id}`, {
                method: "PUT",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(payload),
            });
            const data = await resp.json();

            if (!resp.ok) { toast(data.erro || "Erro ao atualizar.", "err"); return; }

            toast("✓ Operador atualizado com sucesso!");
            fecharModal();
            carregarTecnicos();
        } catch {
            toast("Erro de ligação ao servidor.", "err");
        }
    }

    // ─────────────────────────────────────────────
    //  Eliminar Técnico
    // ─────────────────────────────────────────────
    async function eliminarTecnico(id) {
        if (!confirm("Tens a certeza que queres eliminar este operador?")) return;

        try {
            const resp = await fetch(`/tecnico/${id}`, { method: "DELETE" });
            const data = await resp.json();

            if (!resp.ok) { toast(data.erro || "Erro ao eliminar.", "err"); return; }

            toast("Operador removido.", "ok");
            document.getElementById(`user-${id}`)?.remove();

            // Mostra empty state se não restar nenhum
            const lista = document.getElementById("team-list");
            if (!lista.querySelector(".user-card")) {
                lista.innerHTML = `
                    <div class="empty-state">
                        <i class="ph ph-users-three"></i>
                        Nenhum operador registado ainda.
                    </div>`;
            }
        } catch {
            toast("Erro de ligação ao servidor.", "err");
        }
    }

    // Fecha modal ao clicar fora
    document.getElementById("modal-editar").addEventListener("click", function(e) {
        if (e.target === this) fecharModal();
    });

    // ─────────────────────────────────────────────
    //  Arranque
    // ─────────────────────────────────────────────
    carregarTecnicos();
