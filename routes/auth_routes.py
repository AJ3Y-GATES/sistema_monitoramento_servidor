from flask import Blueprint, render_template, request, redirect, url_for, session, flash, current_app
from itsdangerous import URLSafeTimedSerializer
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart


def disparar_email(destinatario, link):
    # DADOS DO SERVIDOR - Substitui pelos teus reais
    remetente = "antoniodejesus0006@gmail.com" 
    senha_app = "ekcaepeyepvhobie" 

    msg = MIMEMultipart()
    msg['From'] = remetente
    msg['To'] = destinatario
    msg['Subject'] = "[IPPLS Server] Recuperação de Senha"

    corpo = f"""
Olá,

Recebemos um pedido para redefinir a tua senha de acesso ao IPPLS Server.
Clica no link abaixo para criar uma nova senha com segurança:

{link}

Se não solicitaste esta recuperação, podes ignorar este email. O link expirará automaticamente em 1 hora.

Sistema de Segurança IPPLS
    """
    msg.attach(MIMEText(corpo, 'plain'))

    try:
        # Conexão cirúrgica ao servidor SMTP da Google
        server = smtplib.SMTP('smtp.gmail.com', 587)
        server.starttls() # Inicia a criptografia
        server.login(remetente, senha_app)
        server.send_message(msg)
        server.quit()
        return True
    except Exception as e:
        # Se falhar, regista no terminal mas não estoira o servidor
        print(f"ERRO CRÍTICO SMTP: {e}")
        return False
    
def gerar_token_recuperacao(email):
    # Gera um token usando a chave secreta do teu app.py
    serializer = URLSafeTimedSerializer(current_app.config['SECRET_KEY'])
    return serializer.dumps(email, salt='recuperacao-senha-salt')

def verificar_token_recuperacao(token, expiracao_segundos=3600): # Expira em 1 hora
    serializer = URLSafeTimedSerializer(current_app.config['SECRET_KEY'])
    try:
        # Tenta ler o email de dentro do token. Se o tempo passou, falha.
        email = serializer.loads(token, salt='recuperacao-senha-salt', max_age=expiracao_segundos)
        return email
    except:
        return None

auth_bp = Blueprint('auth', __name__)

@auth_bp.route('/')
@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email')
        senha = request.form.get('password')
        
        from models.models import Tecnico
        tecnico = Tecnico.query.filter_by(email=email).first()
        
        if tecnico and tecnico.check_password(senha):
            session["tecnico_id"] = tecnico.id
            session["tecnico_nome"] = tecnico.nome
            session["tecnico_nivel"] = tecnico.nivel
            print(session)
            return redirect(url_for('dashboard'))
        
        flash('Credenciais inválidas.')
        # A MÁGICA ESTÁ AQUI: Passamos a variável 'email_digitado' de volta para a página
        return render_template('login.html', email_digitado=email), 401
    
    return render_template('login.html')

@auth_bp.route("/logout")
def logout():

    session.clear()

    return redirect("/login")

@auth_bp.route('/recuperar-senha', methods=['GET', 'POST'])
def pedir_recuperacao():
    if request.method == 'POST':
        email = request.form.get('email')
        from models.models import Tecnico
        tecnico = Tecnico.query.filter_by(email=email).first()
        
        if tecnico:
            token = gerar_token_recuperacao(email)
            link_reset = url_for('auth.resetar_senha', token=token, _external=True)
            
            # 1. PLANO B: LOG NO TERMINAL (Fallback de Desenvolvimento)
            print("\n" + "="*50)
            print(f"[DEV] Link de recuperação para {email}:")
            print(link_reset)
            print("="*50 + "\n")
            
            # 2. PLANO A: MOTOR DE EMAIL SMTP
            sucesso = disparar_email(email, link_reset)
            if not sucesso:
                print(f"[ALERTA] Email não enviado. Usa o link impresso acima para testar.")
        
        # Resposta blindada
        flash('Se o email estiver registado, receberás instruções para redefinir a senha.')
        return redirect(url_for('auth.login'))
        
    return render_template('recuperar.html')

@auth_bp.route('/resetar-senha/<token>', methods=['GET', 'POST'])
def resetar_senha(token):
    email = verificar_token_recuperacao(token)
    
    if not email:
        flash('O link de recuperação é inválido ou expirou.')
        return redirect(url_for('auth.login'))
        
    if request.method == 'POST':
        nova_senha = request.form.get('password')
        
        from models.models import Tecnico, db
        tecnico = Tecnico.query.filter_by(email=email).first()
        
        if tecnico:
            tecnico.set_password(nova_senha)    
            db.session.commit()
            flash('Senha atualizada com sucesso! Podes fazer login.')
            return redirect(url_for('auth.login'))
            
    return render_template('resetar.html', token=token)