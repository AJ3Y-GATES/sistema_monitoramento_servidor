from flask import Blueprint, request, jsonify, render_template
from models.models import db, Tecnico

tech_bp = Blueprint("tech", __name__)


#-----------------------------
#   Técnico
#-----------------------------
@tech_bp.route("/dashboard/tecnico")
def tecnico():
    return render_template("gestao.html")
    

# ----------------------------
# Criar Técnico
# ----------------------------
@tech_bp.route("/tecnico/", methods=["POST"])
def create_tecnico():
    data = request.json
    if not data.get("nome") or not data.get("email") or not data.get("senha"):
        return jsonify({"erro": "nome, email e senha são obrigatórios"}), 400

    # Verificar email duplicado
    if Tecnico.query.filter_by(email=data["email"]).first():
        return jsonify({"erro": "Email já cadastrado"}), 400

    tecnico = Tecnico(
        nome=data["nome"],
        email=data["email"],
        nivel=data.get("nivel", "tecnico")
    )
    tecnico.set_password(data["senha"])
    db.session.add(tecnico)
    db.session.commit()

    return jsonify({"msg": "Técnico criado com sucesso", "id": tecnico.id}), 201

# ----------------------------
# Listar Técnicos
# ----------------------------
@tech_bp.route("/tecnico/", methods=["GET"])
def listar_tecnicos():
    tecnicos = Tecnico.query.all()
    resultado = [
        {"id": t.id, "nome": t.nome, "email": t.email, "nivel": t.nivel}
        for t in tecnicos
    ]
    return jsonify(resultado)

# ----------------------------
# Atualizar Técnico
# ----------------------------
@tech_bp.route("/tecnico/<int:id>", methods=["PUT"])
def update_tecnico(id):
    data = request.json
    tecnico = Tecnico.query.get_or_404(id)

    tecnico.nome = data.get("nome", tecnico.nome)
    tecnico.email = data.get("email", tecnico.email)
    if "senha" in data:
        tecnico.set_password(data["senha"])
    tecnico.nivel = data.get("nivel", tecnico.nivel)

    db.session.commit()
    return jsonify({"msg": "Técnico atualizado com sucesso"})

# ----------------------------
# Deletar Técnico
# ----------------------------
@tech_bp.route("/tecnico/<int:id>", methods=["DELETE"])
def delete_tecnico(id):
    tecnico = Tecnico.query.get_or_404(id)
    db.session.delete(tecnico)
    db.session.commit()
    return jsonify({"msg": "Técnico deletado com sucesso"})

# ----------------------------
# Login Técnico
# ----------------------------
@tech_bp.route("/login", methods=["POST"])
def login_tecnico():
    data = request.json
    email = data.get("email")
    senha = data.get("senha")

    if not email or not senha:
        return jsonify({"erro": "email e senha são obrigatórios"}), 400

    tecnico = Tecnico.query.filter_by(email=email).first()
    if not tecnico or not tecnico.check_password(senha):
        return jsonify({"erro": "Credenciais inválidas"}), 401

    return jsonify({
        "id": tecnico.id,
        "nome": tecnico.nome,
        "email": tecnico.email,
        "nivel": tecnico.nivel
    })