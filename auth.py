from flask import Blueprint, request, jsonify, session, render_template, redirect, url_for
from functools import wraps
from models import DatabaseManager, UserManager, ConversationManager, LongTermMemoryManager
import re

# Crear blueprint para autenticación
auth_bp = Blueprint('auth', __name__)

# Inicializar managers
db_manager = DatabaseManager()
user_manager = UserManager(db_manager)
conversation_manager = ConversationManager(db_manager)
memory_manager = LongTermMemoryManager(db_manager)

def login_required(f):
    """Decorador para requerir autenticación"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            if request.is_json:
                return jsonify({'error': 'Autenticación requerida'}), 401
            return redirect(url_for('auth.login'))
        return f(*args, **kwargs)
    return decorated_function

def validate_email(email):
    """Valida formato de email"""
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return re.match(pattern, email) is not None

def validate_password(password):
    """Valida que la contraseña tenga al menos 8 caracteres (básico)"""
    return len(password) >= 8

@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    """Registro de usuarios"""
    if request.method == 'GET':
        return render_template('register.html')
    
    data = request.get_json() if request.is_json else request.form
    username = data.get('username', '').strip()
    email = data.get('email', '').strip()
    password = data.get('password', '')
    confirm_password = data.get('confirm_password', '')
    
    # Validaciones
    errors = []
    
    if not username or len(username) < 3:
        errors.append('El nombre de usuario debe tener al menos 3 caracteres')
    
    if not email or not validate_email(email):
        errors.append('Email inválido')
    
    if not password:
        errors.append('La contraseña es requerida')
    elif not validate_password(password):
        errors.append('La contraseña debe tener al menos 8 caracteres')
    else:
        # Validar fortaleza de contraseña
        is_strong, strength_errors = user_manager.validate_password_strength(password)
        if not is_strong:
            errors.extend(strength_errors)
    
    if password != confirm_password:
        errors.append('Las contraseñas no coinciden')
    
    if errors:
        if request.is_json:
            return jsonify({'error': '; '.join(errors)}), 400
        return render_template('register.html', errors=errors)
    
    # Crear usuario
    success, message = user_manager.create_user(username, email, password)
    
    if success:
        if request.is_json:
            return jsonify({'message': message}), 201
        return render_template('login.html', success_message=message)
    else:
        if request.is_json:
            return jsonify({'error': message}), 400
        return render_template('register.html', errors=[message])

@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    """Inicio de sesión"""
    if request.method == 'GET':
        return render_template('login.html')
    
    data = request.get_json() if request.is_json else request.form
    username = data.get('username', '').strip()
    password = data.get('password', '')
    
    if not username or not password:
        error = 'Usuario y contraseña son requeridos'
        if request.is_json:
            return jsonify({'error': error}), 400
        return render_template('login.html', error=error)
    
    # Autenticar usuario
    success, user_id = user_manager.authenticate_user(username, password)
    
    if success:
        session['user_id'] = user_id
        session['username'] = username
        
        # Crear conversación por defecto si no existe
        conversations = conversation_manager.get_user_conversations(user_id)
        if not conversations:
            conversation_manager.create_conversation(user_id, "Conversación Principal")
        
        if request.is_json:
            return jsonify({'message': 'Inicio de sesión exitoso', 'user_id': user_id}), 200
        return redirect(url_for('index'))
    else:
        error = 'Usuario o contraseña incorrectos'
        if request.is_json:
            return jsonify({'error': error}), 401
        return render_template('login.html', error=error)

@auth_bp.route('/logout', methods=['POST'])
def logout():
    """Cerrar sesión"""
    session.clear()
    if request.is_json:
        return jsonify({'message': 'Sesión cerrada'}), 200
    return redirect(url_for('auth.login'))

@auth_bp.route('/profile')
@login_required
def profile():
    """Perfil del usuario"""
    user_id = session['user_id']
    
    # Obtener estadísticas del usuario
    conversations = conversation_manager.get_user_conversations(user_id)
    memories = memory_manager.get_user_memories(user_id)
    
    stats = {
        'conversations_count': len(conversations),
        'memories_count': len(memories),
        'recent_conversations': conversations[:5]
    }
    
    if request.is_json:
        return jsonify(stats)
    
    return render_template('profile.html', stats=stats, username=session['username'])

# API endpoints para gestión de conversaciones
@auth_bp.route('/api/conversations', methods=['GET'])
@login_required
def get_conversations():
    """Obtener conversaciones del usuario"""
    user_id = session['user_id']
    conversations = conversation_manager.get_user_conversations(user_id)
    return jsonify({'conversations': conversations})

@auth_bp.route('/api/conversations', methods=['POST'])
@login_required
def create_conversation():
    """Crear nueva conversación"""
    user_id = session['user_id']
    data = request.get_json()
    title = data.get('title', 'Nueva conversación')
    
    conversation_id = conversation_manager.create_conversation(user_id, title)
    return jsonify({'conversation_id': conversation_id, 'title': title}), 201

@auth_bp.route('/api/conversations/<int:conversation_id>/messages', methods=['GET'])
@login_required
def get_conversation_messages(conversation_id):
    """Obtener mensajes de una conversación"""
    # Verificar que la conversación pertenece al usuario
    user_id = session['user_id']
    conversations = conversation_manager.get_user_conversations(user_id)
    conversation_ids = [c['id'] for c in conversations]
    
    if conversation_id not in conversation_ids:
        return jsonify({'error': 'Conversación no encontrada'}), 404
    
    messages = conversation_manager.get_conversation_messages(conversation_id)
    return jsonify({'messages': messages})

@auth_bp.route('/api/memory', methods=['GET'])
@login_required
def get_user_memory():
    """Obtener memoria del usuario"""
    user_id = session['user_id']
    memory_type = request.args.get('type')
    memories = memory_manager.get_user_memories(user_id, memory_type)
    return jsonify({'memories': memories})

@auth_bp.route('/api/memory', methods=['POST'])
@login_required
def add_user_memory():
    """Añadir recuerdo a la memoria del usuario"""
    user_id = session['user_id']
    data = request.get_json()
    
    memory_type = data.get('memory_type', 'context')
    key_topic = data.get('key_topic', '')
    content = data.get('content', '')
    importance_score = data.get('importance_score', 1.0)
    
    if not key_topic or not content:
        return jsonify({'error': 'key_topic y content son requeridos'}), 400
    
    memory_id = memory_manager.add_memory(user_id, memory_type, key_topic, content, importance_score)
    return jsonify({'memory_id': memory_id}), 201

def get_current_user_id():
    """Función auxiliar para obtener el ID del usuario actual"""
    return session.get('user_id')

def get_current_username():
    """Función auxiliar para obtener el username del usuario actual"""
    return session.get('username')

# Funciones para usar en otros módulos
def get_user_managers():
    """Devuelve los managers para usar en otros módulos"""
    return {
        'db_manager': db_manager,
        'user_manager': user_manager,
        'conversation_manager': conversation_manager,
        'memory_manager': memory_manager
    }
