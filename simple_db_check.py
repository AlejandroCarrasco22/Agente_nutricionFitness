#!/usr/bin/env python3
import sqlite3
import sys

def main():
    try:
        conn = sqlite3.connect('nutribot_users.db')
        cursor = conn.cursor()
        
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
        tables = cursor.fetchall()
        
        if not tables:
            print("No hay tablas en la base de datos")
            # Inicializar base de datos
            from models import DatabaseManager
            db = DatabaseManager()
            print("Base de datos inicializada")
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
            tables = cursor.fetchall()
        
        print("TABLAS:")
        for table in tables:
            print(f"- {table[0]}")
            cursor.execute(f"SELECT COUNT(*) FROM {table[0]}")
            count = cursor.fetchone()[0]
            print(f"  Registros: {count}")
        
        conn.close()
        
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    main()
