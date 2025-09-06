// Variables globales
let currentConversationId = null;

// Elementos del DOM
const chatMessages = document.getElementById('chatMessages');
const chatInput = document.getElementById('chatInput');
const sendButton = document.getElementById('sendButton');
const typingIndicator = document.getElementById('typingIndicator');

// Inicializar cuando el DOM esté listo
document.addEventListener('DOMContentLoaded', function() {
    // Obtener conversación activa del HTML
    const activeConversation = document.querySelector('.conversation-item.active');
    if (activeConversation) {
        currentConversationId = parseInt(activeConversation.dataset.conversationId);
        loadConversationMessages(currentConversationId);
    }
    
    // Event listeners
    document.getElementById('newChatBtn').addEventListener('click', createNewConversation);
    chatInput.focus();
});

function handleKeyPress(event) {
    if (event.key === 'Enter') {
        sendMessage();
    }
}

function sendSuggestion(text) {
    chatInput.value = text;
    sendMessage();
}

// Función para convertir markdown básico a HTML
function markdownToHtml(text) {
    if (!text) return '';
    
    let html = text;
    
    // Convertir títulos (### a h3)
    html = html.replace(/### (.*?)(?=\n|$)/g, '<h3>$1</h3>');
    html = html.replace(/## (.*?)(?=\n|$)/g, '<h2>$1</h2>');
    html = html.replace(/# (.*?)(?=\n|$)/g, '<h1>$1</h1>');
    
    // Convertir negritas (**texto** a <strong>texto</strong>)
    html = html.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');
    
    // Convertir listas numeradas (1. texto a <li>texto</li>)
    html = html.replace(/^\d+\.\s+(.*?)(?=\n\d+\.|$)/gm, '<li>$1</li>');
    
    // Convertir listas con guiones (- texto a <li>texto</li>)
    html = html.replace(/^-\s+(.*?)(?=\n-|$)/gm, '<li>$1</li>');
    
    // Envolver listas en <ul> o <ol>
    html = html.replace(/(<li>.*?<\/li>)/gs, function(match) {
        // Si hay números al inicio, usar <ol>
        if (match.match(/^\d+\./)) {
            return '<ol>' + match + '</ol>';
        } else {
            return '<ul>' + match + '</ul>';
        }
    });
    
    // Convertir saltos de línea simples a <br>
    html = html.replace(/\n/g, '<br>');
    
    // Limpiar múltiples <br> consecutivos
    html = html.replace(/(<br>){3,}/g, '<br><br>');
    
    // Convertir enlaces [texto](url) a <a href="url">texto</a>
    html = html.replace(/\[([^\]]+)\]\(([^)]+)\)/g, '<a href="$2" target="_blank">$1</a>');
    
    return html;
}

function addMessage(content, isUser = false, timestamp = null) {
    const messageDiv = document.createElement('div');
    messageDiv.className = `message ${isUser ? 'user' : 'bot'}`;
    
    const time = timestamp || new Date().toLocaleTimeString('es-ES', { 
        hour: '2-digit', 
        minute: '2-digit' 
    });
    
    // Convertir markdown a HTML solo para mensajes del bot
    const formattedContent = isUser ? content : markdownToHtml(content);
    
    messageDiv.innerHTML = `
        <div class="message-content">
            ${formattedContent}
            <div class="message-time">${time}</div>
        </div>
    `;
    
    chatMessages.appendChild(messageDiv);
    chatMessages.scrollTop = chatMessages.scrollHeight;
}

function showTyping() {
    typingIndicator.style.display = 'block';
    chatMessages.scrollTop = chatMessages.scrollHeight;
}

function hideTyping() {
    typingIndicator.style.display = 'none';
}

function showError(message) {
    const errorDiv = document.createElement('div');
    errorDiv.className = 'error-message';
    errorDiv.textContent = message;
    chatMessages.appendChild(errorDiv);
    chatMessages.scrollTop = chatMessages.scrollHeight;
}

async function sendMessage() {
    const message = chatInput.value.trim();
    if (!message) return;

    // Deshabilitar input y botón
    chatInput.disabled = true;
    sendButton.disabled = true;

    // Agregar mensaje del usuario
    addMessage(message, true);
    chatInput.value = '';

    // Mostrar indicador de escritura
    showTyping();

    try {
        const response = await fetch('/chat', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({ 
                message: message,
                conversation_id: currentConversationId
            })
        });

        const data = await response.json();

        hideTyping();

        if (data.error) {
            showError(data.error);
        } else {
            addMessage(data.response, false, data.timestamp);
            // Actualizar conversation_id si es nueva
            if (data.conversation_id) {
                currentConversationId = data.conversation_id;
            }
        }

    } catch (error) {
        hideTyping();
        showError('Error de conexión. Por favor, intenta de nuevo.');
        console.error('Error:', error);
    } finally {
        // Habilitar input y botón
        chatInput.disabled = false;
        sendButton.disabled = false;
        chatInput.focus();
    }
}

// Funciones para gestión de conversaciones
function switchConversation(conversationId) {
    currentConversationId = conversationId;
    
    // Actualizar UI
    document.querySelectorAll('.conversation-item').forEach(item => {
        item.classList.remove('active');
    });
    document.querySelector(`[data-conversation-id="${conversationId}"]`).classList.add('active');
    
    // Limpiar mensajes y cargar conversación
    loadConversationMessages(conversationId);
}

async function loadConversationMessages(conversationId) {
    try {
        const response = await fetch(`/api/conversations/${conversationId}/messages`);
        const data = await response.json();
        
        // Limpiar chat
        chatMessages.innerHTML = '';
        
        // Agregar mensaje de bienvenida si no hay mensajes
        if (data.messages.length === 0) {
            addWelcomeMessage();
        } else {
            // Cargar mensajes existentes
            data.messages.forEach(msg => {
                addMessage(msg.content, msg.role === 'user', msg.timestamp);
            });
        }
    } catch (error) {
        console.error('Error cargando mensajes:', error);
        addWelcomeMessage();
    }
}

function addWelcomeMessage() {
    const welcomeDiv = document.createElement('div');
    welcomeDiv.className = 'message bot';
    welcomeDiv.innerHTML = `
        <div class="message-content">
            ¡Hola! Soy NutriBot, tu asistente especializado en nutrición, suplementación y fitness. 
            Puedo ayudarte con:
            <br><br>
            🍎 Composición nutricional de alimentos<br>
            💪 Información sobre suplementación deportiva<br>
            🏃‍♂️ Recomendaciones de nutrición deportiva<br>
            <br>
            ¿En qué puedo ayudarte hoy?
            <div class="message-time">Ahora</div>
        </div>
    `;
    chatMessages.appendChild(welcomeDiv);
}

async function createNewConversation() {
    try {
        const response = await fetch('/api/conversations', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({ title: 'Nueva conversación' })
        });
        
        const data = await response.json();
        
        if (data.conversation_id) {
            // Recargar página para mostrar nueva conversación
            location.reload();
        }
    } catch (error) {
        console.error('Error creando conversación:', error);
    }
}
