from flask import Flask, render_template, request, jsonify, url_for, session, redirect
from langchain_chroma import Chroma
import pandas as pd
import time
import chromadb
from langchain.chains import create_retrieval_chain
from langchain.chains.combine_documents import create_stuff_documents_chain
from langchain_core.prompts import ChatPromptTemplate
from keys import CHROMA_DB_DIR, CHROMA_ABSTRACTS_DB_DIR
from keys import LLM, EMBBEDING
from create_new_files import create_new_files
from routing import RouterRagSql
from resolvers.rag_resolver import RAGResolver
from resolvers.sql_resolver import SQLResolver
from resolvers.end_to_end_resolver import EndToEndResolver
from langchain.memory import ConversationBufferMemory
from auth import auth_bp, login_required, get_user_managers, get_current_user_id
import os
import secrets

app = Flask(__name__, static_folder='static')
app.secret_key = os.environ.get('SECRET_KEY', secrets.token_hex(16))

# Registrar blueprint de autenticación
app.register_blueprint(auth_bp)

# Inicializar componentes del chatbot
new_files = create_new_files()
router = RouterRagSql()

# Diccionario para memorias por usuario
user_memories = {}
user_resolvers = {}

def get_or_create_user_resolver(user_id):
    """Obtiene o crea un resolver específico para el usuario"""
    if user_id not in user_resolvers:
        # Crear memoria específica para el usuario
        user_memory = ConversationBufferMemory()
        user_memories[user_id] = user_memory
        
        # Crear resolvers específicos para el usuario
        sql_resolver = SQLResolver(memory=user_memory)
        rag_resolver = RAGResolver(memory=user_memory)
        end_to_end_resolver = EndToEndResolver(
            router=router,
            sql_resolver=sql_resolver,
            rag_resolver=rag_resolver,
            memory=user_memory
        )
        
        user_resolvers[user_id] = {
            'sql_resolver': sql_resolver,
            'rag_resolver': rag_resolver,
            'end_to_end_resolver': end_to_end_resolver,
            'memory': user_memory
        }
    
    return user_resolvers[user_id]

# Conectarse a la base Chroma local con embeddings correctos
chroma_local = Chroma(persist_directory=CHROMA_DB_DIR, embedding_function=EMBBEDING)
chorma_abstracts_db = Chroma(persist_directory=CHROMA_ABSTRACTS_DB_DIR, embedding_function=EMBBEDING)

@app.route('/')
@login_required
def index():
    user_id = get_current_user_id()
    managers = get_user_managers()
    
    # Obtener conversaciones del usuario
    conversations = managers['conversation_manager'].get_user_conversations(user_id)
    
    # Si no hay conversaciones, crear una por defecto
    if not conversations:
        conversation_id = managers['conversation_manager'].create_conversation(user_id, "Conversación Principal")
        conversations = [{'id': conversation_id, 'title': 'Conversación Principal'}]
    
    # Usar la primera conversación como activa
    active_conversation = conversations[0]
    
    return render_template('index.html', 
                         conversations=conversations, 
                         active_conversation=active_conversation)

@app.route('/chat', methods=['POST'])
@login_required
def chat():
    try:
        data = request.get_json()
        pregunta = data.get('message', '')
        conversation_id = data.get('conversation_id')
        
        if not pregunta.strip():
            return jsonify({'error': 'Por favor, ingresa una pregunta válida'})
        
        user_id = get_current_user_id()
        managers = get_user_managers()
        
        # Validar que la conversación pertenece al usuario
        if conversation_id:
            conversations = managers['conversation_manager'].get_user_conversations(user_id)
            conversation_ids = [c['id'] for c in conversations]
            if conversation_id not in conversation_ids:
                return jsonify({'error': 'Conversación no válida'}), 403
        else:
            # Crear nueva conversación si no se especifica
            conversation_id = managers['conversation_manager'].create_conversation(user_id)
        
        # Obtener resolver específico del usuario
        user_resolver_data = get_or_create_user_resolver(user_id)
        end_to_end_resolver = user_resolver_data['end_to_end_resolver']
        
        # Cargar memoria a largo plazo del usuario
        query_topics = pregunta.split()[:5]  # Usar las primeras 5 palabras como temas
        long_term_memories = managers['memory_manager'].get_relevant_memories(user_id, query_topics, limit=5)
        
        # Añadir contexto de memoria a largo plazo si existe
        context_prompt = ""
        if long_term_memories:
            context_items = []
            for memory in long_term_memories:
                context_items.append(f"- {memory['key_topic']}: {memory['content']}")
            context_prompt = f"\n\nContexto personal del usuario:\n" + "\n".join(context_items) + "\n\n"
        
        # Procesar la pregunta con contexto
        pregunta_con_contexto = context_prompt + pregunta if context_prompt else pregunta
        respuesta = end_to_end_resolver.resolver(pregunta_con_contexto)
        
        # Formatear la respuesta
        if isinstance(respuesta, str):
            resultado = respuesta
        elif isinstance(respuesta, dict):
            resultado = respuesta.get("resultado", "No disponible")
        else:
            resultado = "Formato de respuesta no reconocido."
        
        # Guardar mensaje del usuario en la base de datos
        managers['conversation_manager'].add_message(conversation_id, 'user', pregunta)
        
        # Guardar respuesta del asistente
        managers['conversation_manager'].add_message(conversation_id, 'assistant', resultado)
        
        # Extraer información importante para memoria a largo plazo
        if any(keyword in pregunta.lower() for keyword in ['prefiero', 'me gusta', 'no me gusta', 'soy', 'tengo']):
            # Detectar preferencias o información personal
            managers['memory_manager'].add_memory(
                user_id, 
                'preference', 
                f"Preferencia: {pregunta[:50]}...", 
                pregunta, 
                importance_score=1.5
            )
        
        return jsonify({
            'response': resultado,
            'timestamp': time.strftime('%H:%M'),
            'conversation_id': conversation_id
        })
        
    except Exception as e:
        return jsonify({'error': f'Error inesperado: {str(e)}'})

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000) 