import sqlite3
import os

# Verificar si existe la base de datos
db_path = "nutribot_users.db"
print(f"Verificando base de datos: {db_path}")
print(f"Archivo existe: {os.path.exists(db_path)}")

if os.path.exists(db_path):
    print(f"Tamaño del archivo: {os.path.getsize(db_path)} bytes")

try:
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # Obtener lista de tablas
    cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
    tables = cursor.fetchall()
    
    print(f"\nTablas encontradas: {len(tables)}")
    for table in tables:
        print(f"- {table[0]}")
    
    # Si hay tablas, mostrar estructura
    if tables:
        for table in tables:
            table_name = table[0]
            print(f"\nEstructura de '{table_name}':")
            cursor.execute(f"PRAGMA table_info({table_name})")
            columns = cursor.fetchall()
            for col in columns:
                print(f"  {col[1]} ({col[2]})")
            
            # Contar registros
            cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
            count = cursor.fetchone()[0]
            print(f"  Registros: {count}")
    
    conn.close()
    print("\nConexión cerrada exitosamente")
    
except Exception as e:
    print(f"Error: {e}")
