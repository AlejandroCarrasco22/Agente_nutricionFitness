#!/usr/bin/env python3
"""
Script para consultar la base de datos de usuarios y sesiones
"""
import sqlite3
from datetime import datetime
import sys

def connect_db(db_path="nutribot_users.db"):
    """Conecta a la base de datos"""
    try:
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row  # Para acceder por nombre de columna
        return conn
    except sqlite3.Error as e:
        print(f"Error conectando a la base de datos: {e}")
        return None

def show_users():
    """Muestra todos los usuarios registrados"""
    conn = connect_db()
    if not conn:
        return
    
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id, username, email, created_at, last_login, is_active 
        FROM users 
        ORDER BY created_at DESC
    """)
    
    users = cursor.fetchall()
    
    print("\n" + "="*80)
    print("USUARIOS REGISTRADOS")
    print("="*80)
    print(f"{'ID':<5} {'Usuario':<20} {'Email':<30} {'Creado':<20} {'Último Login':<20}")
    print("-"*80)
    
    for user in users:
        last_login = user['last_login'] if user['last_login'] else 'Nunca'
        active_status = "✓" if user['is_active'] else "✗"
        print(f"{user['id']:<5} {user['username']:<20} {user['email']:<30} {user['created_at']:<20} {last_login:<20} {active_status}")
    
    conn.close()

def show_sessions():
    """Muestra las sesiones activas"""
    conn = connect_db()
    if not conn:
        return
    
    cursor = conn.cursor()
    cursor.execute("""
        SELECT s.id, u.username, s.session_token, s.created_at, s.expires_at, s.is_active
        FROM user_sessions s
        JOIN users u ON s.user_id = u.id
        ORDER BY s.created_at DESC
        LIMIT 20
    """)
    
    sessions = cursor.fetchall()
    
    print("\n" + "="*100)
    print("SESIONES RECIENTES (Últimas 20)")
    print("="*100)
    print(f"{'ID':<5} {'Usuario':<20} {'Token (primeros 8)':<20} {'Creada':<20} {'Expira':<20} {'Activa':<10}")
    print("-"*100)
    
    for session in sessions:
        token_short = session['session_token'][:8] + "..."
        active_status = "✓" if session['is_active'] else "✗"
        print(f"{session['id']:<5} {session['username']:<20} {token_short:<20} {session['created_at']:<20} {session['expires_at']:<20} {active_status:<10}")
    
    conn.close()

def show_login_stats():
    """Muestra estadísticas de login"""
    conn = connect_db()
    if not conn:
        return
    
    cursor = conn.cursor()
    
    # Total de usuarios
    cursor.execute("SELECT COUNT(*) as total FROM users")
    total_users = cursor.fetchone()['total']
    
    # Usuarios activos
    cursor.execute("SELECT COUNT(*) as active FROM users WHERE is_active = 1")
    active_users = cursor.fetchone()['active']
    
    # Usuarios que han hecho login
    cursor.execute("SELECT COUNT(*) as logged FROM users WHERE last_login IS NOT NULL")
    logged_users = cursor.fetchone()['logged']
    
    # Sesiones activas
    cursor.execute("SELECT COUNT(*) as active_sessions FROM user_sessions WHERE is_active = 1 AND expires_at > datetime('now')")
    active_sessions = cursor.fetchone()['active_sessions']
    
    print("\n" + "="*50)
    print("ESTADÍSTICAS DE USUARIOS Y SESIONES")
    print("="*50)
    print(f"Total de usuarios registrados: {total_users}")
    print(f"Usuarios activos: {active_users}")
    print(f"Usuarios que han iniciado sesión: {logged_users}")
    print(f"Sesiones activas actualmente: {active_sessions}")
    
    conn.close()

def show_conversations():
    """Muestra las conversaciones"""
    conn = connect_db()
    if not conn:
        return
    
    cursor = conn.cursor()
    cursor.execute("""
        SELECT c.id, u.username, c.title, c.created_at, c.updated_at,
               (SELECT COUNT(*) FROM messages m WHERE m.conversation_id = c.id) as message_count
        FROM conversations c
        JOIN users u ON c.user_id = u.id
        WHERE c.is_active = 1
        ORDER BY c.updated_at DESC
        LIMIT 10
    """)
    
    conversations = cursor.fetchall()
    
    print("\n" + "="*100)
    print("CONVERSACIONES RECIENTES (Últimas 10)")
    print("="*100)
    print(f"{'ID':<5} {'Usuario':<20} {'Título':<30} {'Creada':<20} {'Actualizada':<20} {'Mensajes':<10}")
    print("-"*100)
    
    for conv in conversations:
        title = conv['title'][:27] + "..." if len(conv['title']) > 30 else conv['title']
        print(f"{conv['id']:<5} {conv['username']:<20} {title:<30} {conv['created_at']:<20} {conv['updated_at']:<20} {conv['message_count']:<10}")
    
    conn.close()

def main():
    """Función principal"""
    if len(sys.argv) > 1:
        command = sys.argv[1].lower()
        if command == "users":
            show_users()
        elif command == "sessions":
            show_sessions()
        elif command == "stats":
            show_login_stats()
        elif command == "conversations":
            show_conversations()
        elif command == "all":
            show_login_stats()
            show_users()
            show_sessions()
            show_conversations()
        else:
            print("Comandos disponibles:")
            print("  python db_query.py users        - Mostrar usuarios")
            print("  python db_query.py sessions     - Mostrar sesiones")
            print("  python db_query.py stats        - Mostrar estadísticas")
            print("  python db_query.py conversations - Mostrar conversaciones")
            print("  python db_query.py all          - Mostrar todo")
    else:
        # Mostrar todo por defecto
        show_login_stats()
        show_users()
        show_sessions()

if __name__ == "__main__":
    main()
