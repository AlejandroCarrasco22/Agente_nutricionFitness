import sqlite3
import hashlib
import uuid
import bcrypt
from datetime import datetime
from typing import List, Dict, Optional, Tuple
import json
import re

class DatabaseManager:
    def __init__(self, db_path: str = "nutribot_users.db"):
        self.db_path = db_path
        self.init_database()
    
    def init_database(self):
        """Inicializa las tablas de la base de datos"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.cursor()
            
            # Tabla de usuarios
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    username VARCHAR(50) UNIQUE NOT NULL,
                    email VARCHAR(100) UNIQUE NOT NULL,
                    password_hash VARCHAR(255) NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    last_login TIMESTAMP,
                    is_active BOOLEAN DEFAULT 1
                )
            ''')
            
            # Tabla de conversaciones/chats
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS conversations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    title VARCHAR(200) DEFAULT 'Nueva conversación',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    is_active BOOLEAN DEFAULT 1,
                    FOREIGN KEY (user_id) REFERENCES users (id)
                )
            ''')
            
            # Tabla de mensajes
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    conversation_id INTEGER NOT NULL,
                    role VARCHAR(20) NOT NULL, -- 'user' o 'assistant'
                    content TEXT NOT NULL,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    metadata TEXT, -- JSON con información adicional
                    FOREIGN KEY (conversation_id) REFERENCES conversations (id)
                )
            ''')
            
            # Tabla de memoria a largo plazo por usuario
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS user_memory (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    memory_type VARCHAR(50) NOT NULL, -- 'preference', 'fact', 'context'
                    key_topic VARCHAR(100) NOT NULL,
                    content TEXT NOT NULL,
                    importance_score FLOAT DEFAULT 1.0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    access_count INTEGER DEFAULT 0,
                    FOREIGN KEY (user_id) REFERENCES users (id)
                )
            ''')
            
            # Tabla de sesiones activas
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS user_sessions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    session_token VARCHAR(255) UNIQUE NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    expires_at TIMESTAMP NOT NULL,
                    is_active BOOLEAN DEFAULT 1,
                    FOREIGN KEY (user_id) REFERENCES users (id)
                )
            ''')
            
            conn.commit()

class UserManager:
    def __init__(self, db_manager: DatabaseManager):
        self.db = db_manager
    
    def hash_password(self, password: str) -> str:
        """Hashea la contraseña usando bcrypt con salt"""
        # Generar salt y hashear la contraseña
        salt = bcrypt.gensalt()
        hashed = bcrypt.hashpw(password.encode('utf-8'), salt)
        return hashed.decode('utf-8')
    
    def verify_password(self, password: str, hashed: str) -> bool:
        """Verifica una contraseña contra su hash"""
        return bcrypt.checkpw(password.encode('utf-8'), hashed.encode('utf-8'))
    
    def validate_password_strength(self, password: str) -> Tuple[bool, List[str]]:
        """Valida la fortaleza de la contraseña"""
        errors = []
        
        if len(password) < 8:
            errors.append("La contraseña debe tener al menos 8 caracteres")
        
        if not re.search(r"[A-Z]", password):
            errors.append("La contraseña debe contener al menos una letra mayúscula")
        
        if not re.search(r"[a-z]", password):
            errors.append("La contraseña debe contener al menos una letra minúscula")
        
        if not re.search(r"\d", password):
            errors.append("La contraseña debe contener al menos un número")
        
        if not re.search(r"[!@#$%^&*(),.?\":{}|<>]", password):
            errors.append("La contraseña debe contener al menos un carácter especial")
        
        return len(errors) == 0, errors
    
    def create_user(self, username: str, email: str, password: str) -> Tuple[bool, str]:
        """Crea un nuevo usuario"""
        try:
            password_hash = self.hash_password(password)
            
            with sqlite3.connect(self.db.db_path) as conn:
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO users (username, email, password_hash)
                    VALUES (?, ?, ?)
                ''', (username, email, password_hash))
                conn.commit()
                return True, "Usuario creado exitosamente"
        
        except sqlite3.IntegrityError as e:
            if "username" in str(e):
                return False, "El nombre de usuario ya existe"
            elif "email" in str(e):
                return False, "El email ya está registrado"
            else:
                return False, "Error al crear usuario"
        except Exception as e:
            return False, f"Error inesperado: {str(e)}"
    
    def authenticate_user(self, username: str, password: str) -> Tuple[bool, Optional[int]]:
        """Autentica un usuario y devuelve su ID si es válido"""
        with sqlite3.connect(self.db.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT id, password_hash FROM users 
                WHERE username = ? AND is_active = 1
            ''', (username,))
            
            result = cursor.fetchone()
            if result and self.verify_password(password, result[1]):
                # Actualizar último login
                cursor.execute('''
                    UPDATE users SET last_login = CURRENT_TIMESTAMP 
                    WHERE id = ?
                ''', (result[0],))
                conn.commit()
                return True, result[0]
            
            return False, None
    
    def create_session(self, user_id: int) -> str:
        """Crea una sesión para el usuario"""
        session_token = str(uuid.uuid4())
        expires_at = datetime.now().timestamp() + (24 * 60 * 60)  # 24 horas
        
        with sqlite3.connect(self.db.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO user_sessions (user_id, session_token, expires_at)
                VALUES (?, ?, datetime(?, 'unixepoch'))
            ''', (user_id, session_token, expires_at))
            conn.commit()
        
        return session_token
    
    def validate_session(self, session_token: str) -> Optional[int]:
        """Valida una sesión y devuelve el user_id si es válida"""
        with sqlite3.connect(self.db.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT user_id FROM user_sessions 
                WHERE session_token = ? 
                AND expires_at > CURRENT_TIMESTAMP 
                AND is_active = 1
            ''', (session_token,))
            
            result = cursor.fetchone()
            return result[0] if result else None

class ConversationManager:
    def __init__(self, db_manager: DatabaseManager):
        self.db = db_manager
    
    def create_conversation(self, user_id: int, title: str = "Nueva conversación") -> int:
        """Crea una nueva conversación para el usuario"""
        with sqlite3.connect(self.db.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO conversations (user_id, title)
                VALUES (?, ?)
            ''', (user_id, title))
            conn.commit()
            return cursor.lastrowid
    
    def get_user_conversations(self, user_id: int) -> List[Dict]:
        """Obtiene todas las conversaciones del usuario"""
        with sqlite3.connect(self.db.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT id, title, created_at, updated_at
                FROM conversations 
                WHERE user_id = ? AND is_active = 1
                ORDER BY updated_at DESC
            ''', (user_id,))
            
            conversations = []
            for row in cursor.fetchall():
                conversations.append({
                    'id': row[0],
                    'title': row[1],
                    'created_at': row[2],
                    'updated_at': row[3]
                })
            
            return conversations
    
    def add_message(self, conversation_id: int, role: str, content: str, metadata: Dict = None) -> int:
        """Añade un mensaje a la conversación"""
        metadata_json = json.dumps(metadata) if metadata else None
        
        with sqlite3.connect(self.db.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO messages (conversation_id, role, content, metadata)
                VALUES (?, ?, ?, ?)
            ''', (conversation_id, role, content, metadata_json))
            
            # Actualizar timestamp de la conversación
            cursor.execute('''
                UPDATE conversations 
                SET updated_at = CURRENT_TIMESTAMP 
                WHERE id = ?
            ''', (conversation_id,))
            
            conn.commit()
            return cursor.lastrowid
    
    def get_conversation_messages(self, conversation_id: int, limit: int = 50) -> List[Dict]:
        """Obtiene los mensajes de una conversación"""
        with sqlite3.connect(self.db.db_path) as conn:
            cursor = conn.cursor()
            cursor.execute('''
                SELECT role, content, timestamp, metadata
                FROM messages 
                WHERE conversation_id = ?
                ORDER BY timestamp ASC
                LIMIT ?
            ''', (conversation_id, limit))
            
            messages = []
            for row in cursor.fetchall():
                metadata = json.loads(row[3]) if row[3] else {}
                messages.append({
                    'role': row[0],
                    'content': row[1],
                    'timestamp': row[2],
                    'metadata': metadata
                })
            
            return messages

class LongTermMemoryManager:
    def __init__(self, db_manager: DatabaseManager):
        self.db = db_manager
    
    def add_memory(self, user_id: int, memory_type: str, key_topic: str, 
                   content: str, importance_score: float = 1.0) -> int:
        """Añade un recuerdo a la memoria a largo plazo del usuario"""
        with sqlite3.connect(self.db.db_path) as conn:
            cursor = conn.cursor()
            
            # Verificar si ya existe un recuerdo similar
            cursor.execute('''
                SELECT id FROM user_memory 
                WHERE user_id = ? AND key_topic = ? AND memory_type = ?
            ''', (user_id, key_topic, memory_type))
            
            existing = cursor.fetchone()
            
            if existing:
                # Actualizar recuerdo existente
                cursor.execute('''
                    UPDATE user_memory 
                    SET content = ?, importance_score = ?, updated_at = CURRENT_TIMESTAMP
                    WHERE id = ?
                ''', (content, importance_score, existing[0]))
                return existing[0]
            else:
                # Crear nuevo recuerdo
                cursor.execute('''
                    INSERT INTO user_memory (user_id, memory_type, key_topic, content, importance_score)
                    VALUES (?, ?, ?, ?, ?)
                ''', (user_id, memory_type, key_topic, content, importance_score))
                conn.commit()
                return cursor.lastrowid
    
    def get_relevant_memories(self, user_id: int, query_topics: List[str], 
                            limit: int = 10) -> List[Dict]:
        """Obtiene recuerdos relevantes basados en temas de consulta"""
        with sqlite3.connect(self.db.db_path) as conn:
            cursor = conn.cursor()
            
            # Construir consulta para buscar recuerdos relevantes
            topic_conditions = " OR ".join(["key_topic LIKE ?" for _ in query_topics])
            query_params = [user_id] + [f"%{topic}%" for topic in query_topics] + [limit]
            
            cursor.execute(f'''
                SELECT memory_type, key_topic, content, importance_score, access_count
                FROM user_memory 
                WHERE user_id = ? AND ({topic_conditions})
                ORDER BY importance_score DESC, access_count DESC
                LIMIT ?
            ''', query_params)
            
            memories = []
            for row in cursor.fetchall():
                memories.append({
                    'memory_type': row[0],
                    'key_topic': row[1],
                    'content': row[2],
                    'importance_score': row[3],
                    'access_count': row[4]
                })
            
            # Incrementar contador de acceso
            if memories:
                memory_ids = [m['key_topic'] for m in memories]
                placeholders = ",".join(["?" for _ in memory_ids])
                cursor.execute(f'''
                    UPDATE user_memory 
                    SET access_count = access_count + 1 
                    WHERE user_id = ? AND key_topic IN ({placeholders})
                ''', [user_id] + memory_ids)
                conn.commit()
            
            return memories
    
    def get_user_memories(self, user_id: int, memory_type: str = None) -> List[Dict]:
        """Obtiene todos los recuerdos de un usuario"""
        with sqlite3.connect(self.db.db_path) as conn:
            cursor = conn.cursor()
            
            if memory_type:
                cursor.execute('''
                    SELECT memory_type, key_topic, content, importance_score, created_at
                    FROM user_memory 
                    WHERE user_id = ? AND memory_type = ?
                    ORDER BY importance_score DESC, created_at DESC
                ''', (user_id, memory_type))
            else:
                cursor.execute('''
                    SELECT memory_type, key_topic, content, importance_score, created_at
                    FROM user_memory 
                    WHERE user_id = ?
                    ORDER BY importance_score DESC, created_at DESC
                ''', (user_id,))
            
            memories = []
            for row in cursor.fetchall():
                memories.append({
                    'memory_type': row[0],
                    'key_topic': row[1],
                    'content': row[2],
                    'importance_score': row[3],
                    'created_at': row[4]
                })
            
            return memories
