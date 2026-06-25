from flask import Blueprint, render_template, request, redirect, url_for, session, flash

auth_bp = Blueprint('auth', __name__)

@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':

        email = request.form.get('email')
        senha = request.form.get('password')
        
        # Validação básica
        from models.models import Tecnico
        tecnico = Tecnico.query.filter_by(email=email).first()
        
        if tecnico and tecnico.check_password(senha):
            session['tecnico_id'] = tecnico.id
            session['tecnico_nome'] = tecnico.nome
            # Redireciona para a função 'dashboard' definida no app.py
            return redirect(url_for('dashboard')) 
        
        flash('Credenciais inválidas.')
        return render_template('login.html'), 401
    
    return render_template('login.html')