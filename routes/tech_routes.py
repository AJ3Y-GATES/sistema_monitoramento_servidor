import re
from flask import Blueprint, request, jsonify, render_template
from models.models import db, Tecnico

tech_bp = Blueprint("tech", __name__)

# ── Validacao ────────────────────────────────────────────────────
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]{2,}$")
NOME_MIN  = 3
NOME_MAX  = 100
SENHA_MIN = 6


def _validar_tecnico(data, novo=True):
    """
    Valida campos de criacao ou edicao de tecnico.
    Devolve lista de erros (vazia = valido).
    """
    erros = []

    nome  = (data.get("nome") or "").strip()
    email = (data.get("email") or "").strip()
    senha = data.get("senha") or ""
    nivel = data.get("nivel") or ""

    if novo or nome:
        if len(nome) < NOME_MIN:
            erros.append(f"Nome deve ter pelo menos {NOME_MIN} caracteres.")
        if len(nome) > NOME_MAX:
            erros.append(f"Nome demasiado longo (max {NOME_MAX} caracteres).")
        if not nome.replace(" ", "").isalpha():
            erros.append("Nome deve conter apenas letras.")

    if novo or email:
        if not EMAIL_RE.match(email):
            erros.append("Email invalido.")

    if novo and len(senha) < SENHA_MIN:
        erros.append(f"Senha deve ter pelo menos {SENHA_MIN} caracteres.")
    if not novo and senha and len(senha) < SENHA_MIN:
        erros.append(f"Nova senha deve ter pelo menos {SENHA_MIN} caracteres.")

    if nivel and nivel not in ("tecnico", "admin"):
        erros.append("Nivel invalido. Use \'tecnico\' ou \'admin\'.")

    return erros


# ── Pagina HTML ──────────────────────────────────────────────────
@tech_bp.route("/dashboard/tecnico")
def tecnico():
    return render_template("gestao.html")


# ── Criar ────────────────────────────────────────────────────────
@tech_bp.route("/tecnico/", methods=["POST"])
def create_tecnico():
    data = request.json or {}

    erros = _validar_tecnico(data, novo=True)
    if erros:
        return jsonify({"erro": " | ".join(erros)}), 400

    email = data["email"].strip()
    if Tecnico.query.filter_by(email=email).first():
        return jsonify({"erro": "Email ja cadastrado."}), 400

    t = Tecnico(
        nome  = data["nome"].strip(),
        email = email,
        nivel = data.get("nivel", "tecnico"),
    )
    t.set_password(data["senha"])
    db.session.add(t)
    db.session.commit()
    return jsonify({"msg": "Tecnico criado com sucesso.", "id": t.id}), 201


# ── Listar ───────────────────────────────────────────────────────
@tech_bp.route("/tecnico/", methods=["GET"])
def listar_tecnicos():
    tecnicos = Tecnico.query.all()
    return jsonify([
        {"id": t.id, "nome": t.nome, "email": t.email, "nivel": t.nivel}
        for t in tecnicos
    ])


# ── Actualizar ───────────────────────────────────────────────────
@tech_bp.route("/tecnico/<int:tid>", methods=["PUT"])
def update_tecnico(tid):
    t = db.session.get(Tecnico, tid)
    if not t:
        return jsonify({"erro": "Tecnico nao encontrado."}), 404

    data = request.json or {}

    erros = _validar_tecnico(data, novo=False)
    if erros:
        return jsonify({"erro": " | ".join(erros)}), 400

    # Verifica email duplicado (ignorando o proprio)
    novo_email = (data.get("email") or "").strip()
    if novo_email and novo_email != t.email:
        if Tecnico.query.filter_by(email=novo_email).first():
            return jsonify({"erro": "Email ja cadastrado por outro tecnico."}), 400

    if data.get("nome"):
        t.nome  = data["nome"].strip()
    if novo_email:
        t.email = novo_email
    if data.get("senha"):
        t.set_password(data["senha"])
    if data.get("nivel"):
        t.nivel = data["nivel"]

    db.session.commit()
    return jsonify({"msg": "Tecnico actualizado com sucesso."})


# ── Eliminar ─────────────────────────────────────────────────────
@tech_bp.route("/tecnico/<int:tid>", methods=["DELETE"])
def delete_tecnico(tid):
    t = db.session.get(Tecnico, tid)
    if not t:
        return jsonify({"erro": "Tecnico nao encontrado."}), 404
    db.session.delete(t)
    db.session.commit()
    return jsonify({"msg": "Tecnico eliminado com sucesso."})


# ── Login ────────────────────────────────────────────────────────
@tech_bp.route("/login", methods=["POST"])
def login_tecnico():
    data  = request.json or {}
    email = (data.get("email") or "").strip()
    senha = data.get("senha") or ""

    if not email or not senha:
        return jsonify({"erro": "Email e senha sao obrigatorios."}), 400

    t = Tecnico.query.filter_by(email=email).first()
    if not t or not t.check_password(senha):
        return jsonify({"erro": "Credenciais invalidas."}), 401

    return jsonify({"id": t.id, "nome": t.nome, "email": t.email, "nivel": t.nivel})
