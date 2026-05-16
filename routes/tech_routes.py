import re
from flask import Blueprint, request, jsonify, render_template
from marshmallow import fields, validate, validates, ValidationError, Schema, EXCLUDE
from models.models import db, Tecnico

tech_bp = Blueprint("tech", __name__)

# Constantes
NOME_MIN  = 3
NOME_MAX  = 100
SENHA_MIN = 6

# Validacao de email
_EMAIL_RE = re.compile(r"^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9\-]+\.[a-zA-Z]{2,6}$")

# Apenas dominios autorizados -- edita esta lista conforme necessario
_DOMINIOS_PERMITIDOS = {
    "ippls.ao",
    "gmail.com",
}

# Schema interno (nao exportado)
_NOME_RE = re.compile(r"^[\w\s'\-]+$", re.UNICODE)

class _TecnicoSchema(Schema):
    class Meta:
        unknown = EXCLUDE

    nome  = fields.Str(validate=[
        validate.Length(min=NOME_MIN, max=NOME_MAX,
                        error=f"Nome deve ter entre {NOME_MIN} e {NOME_MAX} caracteres."),
        validate.Regexp(_NOME_RE,
                        error="Nome deve conter apenas letras, hifens ou apostrofos."),
    ])
    email = fields.Str()
    senha = fields.Str(validate=validate.Length(
        min=SENHA_MIN, error=f"Senha deve ter pelo menos {SENHA_MIN} caracteres."))
    nivel = fields.Str(validate=validate.OneOf(
        ["tecnico", "admin"], error="Nivel invalido. Use 'tecnico' ou 'admin'."))

    @validates("email")
    def validar_email(self, value, **kwargs):
        if not _EMAIL_RE.match(value):
            raise ValidationError("Email invalido.")
        dominio = value.split("@")[1].lower()
        if dominio not in _DOMINIOS_PERMITIDOS:
            raise ValidationError(f"Dominio nao autorizado (@{dominio}).")

_schema = _TecnicoSchema()


# Validacao
def _validar_tecnico(data, novo=True):
    """
    Valida campos de criacao ou edicao de tecnico.
    Devolve lista de erros (vazia = valido).
    """
    erros = []

    campos = {}
    if novo or data.get("nome"):
        campos["nome"]  = data.get("nome") or ""
    if novo or data.get("email"):
        campos["email"] = data.get("email") or ""
    if novo or data.get("senha"):
        campos["senha"] = data.get("senha") or ""
    if data.get("nivel"):
        campos["nivel"] = data.get("nivel")

    try:
        _schema.load(campos)
    except ValidationError as err:
        for msgs in err.messages.values():
            erros.extend(msgs if isinstance(msgs, list) else [msgs])

    if novo:
        if not (data.get("nome") or "").strip():
            erros.append("Nome e obrigatorio.")
        if not (data.get("email") or "").strip():
            erros.append("Email e obrigatorio.")
        if not (data.get("senha") or ""):
            erros.append("Senha e obrigatoria.")

    return erros


# Pagina HTML
@tech_bp.route("/dashboard/tecnico")
def tecnico():
    return render_template("gestao.html")


# Criar
@tech_bp.route("/tecnico/", methods=["POST"])
def create_tecnico():
    data = request.json or {}

    erros = _validar_tecnico(data, novo=True)
    if erros:
        return jsonify({"erro": " | ".join(erros)}), 400

    email = data["email"].strip().lower()
    if Tecnico.query.filter_by(email=email).first():
        return jsonify({"erro": "Email ja cadastrado."}), 400

    t = Tecnico(
        nome  = data["nome"].strip(),
        email = email,
        nivel = data.get("nivel", "tecnico"),
    )
    t.set_password(data["senha"])

    try:
        db.session.add(t)
        db.session.commit()
    except Exception:
        db.session.rollback()
        return jsonify({"erro": "Erro ao guardar no banco de dados."}), 500

    return jsonify({"msg": "Tecnico criado com sucesso.", "id": t.id}), 201


# Listar
@tech_bp.route("/tecnico/", methods=["GET"])
def listar_tecnicos():
    tecnicos = Tecnico.query.all()
    return jsonify([
        {"id": t.id, "nome": t.nome, "email": t.email, "nivel": t.nivel}
        for t in tecnicos
    ])


# Atualizar
@tech_bp.route("/tecnico/<int:tid>", methods=["PUT"])
def update_tecnico(tid):
    t = db.session.get(Tecnico, tid)
    if not t:
        return jsonify({"erro": "Tecnico nao encontrado."}), 404

    data = request.json or {}

    erros = _validar_tecnico(data, novo=False)
    if erros:
        return jsonify({"erro": " | ".join(erros)}), 400

    novo_email = (data.get("email") or "").strip().lower()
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

    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        return jsonify({"erro": "Erro ao guardar no banco de dados."}), 500

    return jsonify({"msg": "Tecnico atualizado com sucesso."})


# Eliminar
@tech_bp.route("/tecnico/<int:tid>", methods=["DELETE"])
def delete_tecnico(tid):
    t = db.session.get(Tecnico, tid)
    if not t:
        return jsonify({"erro": "Tecnico nao encontrado."}), 404

    try:
        db.session.delete(t)
        db.session.commit()
    except Exception:
        db.session.rollback()
        return jsonify({"erro": "Nao foi possivel eliminar. Verifique dependencias."}), 500

    return jsonify({"msg": "Tecnico eliminado com sucesso."})


# Login
@tech_bp.route("/login", methods=["POST"])
def login_tecnico():
    data  = request.json or {}
    email = (data.get("email") or "").strip().lower()
    senha = data.get("senha") or ""

    if not email or not senha:
        return jsonify({"erro": "Email e senha sao obrigatorios."}), 400

    t = Tecnico.query.filter_by(email=email).first()
    if not t or not t.check_password(senha):
        return jsonify({"erro": "Credenciais invalidas."}), 401

    return jsonify({"id": t.id, "nome": t.nome, "email": t.email, "nivel": t.nivel})
