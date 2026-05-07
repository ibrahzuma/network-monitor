"""Script to create the PostgreSQL database for NetMonitor."""
import os
import psycopg2
from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT
from dotenv import load_dotenv

load_dotenv()

def create_database():
    try:
        conn = psycopg2.connect(
            host=os.getenv('DB_HOST', '127.0.0.1'),
            port=os.getenv('DB_PORT', '5432'),
            user=os.getenv('DB_USER', 'postgres'),
            password=os.getenv('DB_PASSWORD', 'postgres'),
        )
        conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
        cursor = conn.cursor()
        
        db_name = os.getenv('DB_NAME', 'netmonitor')
        cursor.execute("SELECT 1 FROM pg_catalog.pg_database WHERE datname = %s", (db_name,))
        exists = cursor.fetchone()

        if not exists:
            cursor.execute(f'CREATE DATABASE "{db_name}"')
            print(f'Database "{db_name}" created successfully!')
        else:
            print(f'Database "{db_name}" already exists.')
        
        cursor.close()
        conn.close()
    except Exception as e:
        print(f'Error: {e}')
        print('\nMake sure PostgreSQL is running and credentials in .env are correct.')
        print('Default: user=postgres, password=postgres, host=127.0.0.1, port=5432')

if __name__ == '__main__':
    create_database()
