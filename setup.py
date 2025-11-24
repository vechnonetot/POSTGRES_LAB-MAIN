# -*- coding: utf-8 -*-
import os

# ==============================================================================
# 1. start.py (С БЕЗОПАСНЫМИ ПУТЯМИ ДЛЯ WSL)
# ==============================================================================
FILE_START_PY = r'''import os
import subprocess
import sys
import time
import shutil

# FIX: Используем текущую директорию вместо __file__, 
# так как __file__ может ломаться в WSL на /mnt/c
BASE_DIR = os.getcwd()
SRC_DIR = os.path.join(BASE_DIR, "src")
DEPLOY_DIR = os.path.join(BASE_DIR, "deploy")

def ensure_dir_exists(path):
    """
    Надежное создание директории для WSL.
    """
    for i in range(5):
        try:
            os.makedirs(path, exist_ok=True)
            return
        except OSError:
            time.sleep(0.1)
    os.makedirs(path, exist_ok=True)

def clean_and_copy(src_rel_path, dest_rel_path):
    src_path = os.path.join(SRC_DIR, src_rel_path)
    dest_path = os.path.join(DEPLOY_DIR, dest_rel_path)

    try:
        if not os.path.exists(src_path):
            print(f"[ERROR] Source file missing: {src_path}")
            sys.exit(1)

        with open(src_path, 'r', encoding='utf-8') as f:
            content = f.read()
        
        content = content.replace('\r\n', '\n')
        
        ensure_dir_exists(os.path.dirname(dest_path))
        
        with open(dest_path, 'w', encoding='utf-8', newline='\n') as f:
            f.write(content)
        print(f"[OK] Processed: {src_rel_path}")

    except Exception as e:
        print(f"[ERROR] Failed to copy {src_rel_path}")
        print(f"Details: {e}")
        sys.exit(1)

def build_deploy_folder():
    print(f"--- 1. BUILDING ARTIFACTS ---")
    
    # Очистка с системным вызовом (надежнее для Windows)
    if os.path.exists(DEPLOY_DIR):
        subprocess.run(f"rm -rf {DEPLOY_DIR}", shell=True)
        time.sleep(0.5)

    ensure_dir_exists(DEPLOY_DIR)

    clean_and_copy("configs/slow.conf", "configs/slow.conf")
    clean_and_copy("configs/pg_hba.conf", "configs/pg_hba.conf")
    clean_and_copy("sql/01_schema.sql", "sql/01_schema.sql")
    clean_and_copy("sql/02_seed.sql", "sql/02_seed.sql")
    clean_and_copy("sql/03_bad_queries.sql", "sql/03_bad_queries.sql")

def run_cmd(cmd):
    subprocess.run(cmd, shell=True, stderr=subprocess.DEVNULL, stdout=subprocess.DEVNULL)

def inject_bloat():
    print("\n[BLOAT] Injecting Table Bloat into 'products'...")
    # Отключаем вакуум для таблицы
    subprocess.run('docker exec slow_pg psql -U postgres -d training -c "ALTER TABLE products SET (autovacuum_enabled = false, toast.autovacuum_enabled = false);"', shell=True, stdout=subprocess.DEVNULL)
    
    print("        Updating table to create dead tuples...")
    # Делаем несколько обновлений
    for i in range(3): 
        sys.stdout.write(f"\r        Pass {i+1}/3...")
        sys.stdout.flush()
        subprocess.run('docker exec slow_pg psql -U postgres -d training -c "UPDATE products SET price = price + 1;"', shell=True, stdout=subprocess.DEVNULL)
    print("\n[BLOAT] Done.")

def sabotage_database():
    print("\n[INFO] INJECTING SABOTAGE...")
    print("[WAIT] Waiting for database (slow_pg)...")
    
    while True:
        res = subprocess.run("docker exec slow_pg pg_isready -U postgres", shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if res.returncode == 0:
            check = subprocess.run("docker exec slow_pg psql -U postgres -d training -c 'SELECT 1 FROM users LIMIT 1'", shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if check.returncode == 0:
                break
        time.sleep(2)
        sys.stdout.write(".")
        sys.stdout.flush()
    
    print("\n[OK] Database ready.")
    
    inject_bloat()
    
    print("[INFO] Applying breakdown settings...")
    commands = [
        "ALTER SYSTEM SET enable_indexscan = off;",
        "ALTER SYSTEM SET random_page_cost = 100000;",
        "ALTER SYSTEM SET enable_hashjoin = off;",
        "ALTER SYSTEM SET work_mem = '64kB';",
        "SELECT pg_reload_conf();"
    ]
    for sql in commands:
        subprocess.run(f'docker exec slow_pg psql -U postgres -d training -c "{sql}"', shell=True, stdout=subprocess.DEVNULL)
    
    subprocess.run('docker exec slow_pg psql -U postgres -d training -c "CREATE INDEX idx_email ON users(email);"', shell=True, stdout=subprocess.DEVNULL)

if __name__ == "__main__":
    # 1. Clean up
    run_cmd("docker-compose down -v")
    
    # 2. Build files
    build_deploy_folder()
    
    # 3. Start Docker
    print("--- 2. STARTING DOCKER ---")
    subprocess.run("docker-compose up -d", shell=True)
    
    # 4. Sabotage
    sabotage_database()
    
    print("\n[SUCCESS] STAND IS READY!")
    print("   Slow DB: localhost:5433")
    print("   Normal DB: localhost:5434")
'''

# ==============================================================================
# 2. chaos.py
# ==============================================================================
FILE_CHAOS_PY = r'''import subprocess
import time
import random
import sys

def log(msg):
    timestamp = time.strftime("%H:%M:%S")
    print(f"[{timestamp}] [CHAOS] {msg}")

def run_row_lock():
    target_id = random.randint(1, 100)
    duration = random.randint(300, 600)
    sql = f"BEGIN; UPDATE products SET price = price WHERE id = {target_id}; SELECT pg_sleep({duration}); COMMIT;"
    log(f"Locking Row ID={target_id} for {duration}s...")
    subprocess.Popen(f'docker exec slow_pg psql -U postgres -d training -c "{sql}"', shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

def run_table_lock():
    table = random.choice(['orders', 'products'])
    duration = random.randint(300, 480)
    sql = f"BEGIN; LOCK TABLE {table} IN ACCESS EXCLUSIVE MODE; SELECT pg_sleep({duration}); COMMIT;"
    log(f"Locking Table {table.upper()} (ACCESS EXCLUSIVE) for {duration}s...")
    subprocess.Popen(f'docker exec slow_pg psql -U postgres -d training -c "{sql}"', shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

if __name__ == "__main__":
    print("--- CHAOS GENERATOR STARTED ---")
    print("Simulating bad transactions. Press Ctrl+C to stop.")
    try:
        while True:
            if random.random() < 0.5: run_table_lock()
            else: run_row_lock()
            time.sleep(random.randint(10, 20))
    except KeyboardInterrupt:
        print("\nStopped.")
'''

# ==============================================================================
# 3. docker-compose.yml
# ==============================================================================
FILE_DOCKER_COMPOSE = r'''services:
  pg_slow:
    image: postgres:17
    container_name: slow_pg
    environment:
      POSTGRES_USER: postgres
      POSTGRES_PASSWORD: postgres
      POSTGRES_DB: training
    ports:
      - "5433:5432"
    volumes:
      - pg_slow_data:/var/lib/postgresql/data
      - ./deploy/configs/slow.conf:/etc/postgresql/postgresql.conf
      - ./deploy/configs/pg_hba.conf:/etc/postgresql/pg_hba.conf
      - ./deploy/sql:/docker-entrypoint-initdb.d
    command: ["postgres", "-c", "config_file=/etc/postgresql/postgresql.conf", "-c", "hba_file=/etc/postgresql/pg_hba.conf"]

  pg_normal:
    image: postgres:17
    container_name: normal_pg
    environment:
      POSTGRES_USER: postgres
      POSTGRES_PASSWORD: postgres
      POSTGRES_DB: training
    ports:
      - "5434:5432"
    volumes:
      - pg_normal_data:/var/lib/postgresql/data
      - ./deploy/sql:/docker-entrypoint-initdb.d
    command: ["postgres", "-c", "shared_buffers=1GB", "-c", "work_mem=32MB", "-c", "random_page_cost=1.1", "-c", "enable_hashjoin=on", "-c", "enable_indexscan=on"]

volumes:
  pg_slow_data:
  pg_normal_data:
'''

# ==============================================================================
# 4. CONFIGS
# ==============================================================================
FILE_CONF_SLOW = r'''listen_addresses = '*'
port = 5432
max_connections = 100
unix_socket_directories = '/var/run/postgresql'
# --- TRAPS ---
shared_buffers = 128MB
work_mem = 4MB
maintenance_work_mem = 64MB
effective_cache_size = 4GB
enable_hashjoin = off 
random_page_cost = 4.0
# --- DEFAULTS ---
seq_page_cost = 1.0
wal_level = replica
max_wal_size = 1GB
min_wal_size = 80MB
logging_collector = on
log_directory = 'log'
log_filename = 'postgresql.log'
log_min_duration_statement = 1000
log_timezone = UTC
autovacuum = on
datestyle = 'iso, mdy'
timezone = UTC
lc_messages = 'C.UTF-8'
lc_monetary = 'C.UTF-8'
lc_numeric = 'C.UTF-8'
lc_time = 'C.UTF-8'
default_text_search_config = 'pg_catalog.english'
'''

FILE_CONF_HBA = r'''
local   all             all                                     trust
host    all             all             0.0.0.0/0               trust
'''

# ==============================================================================
# 5. SQL FILES
# ==============================================================================
FILE_SQL_SCHEMA = r'''
CREATE TABLE users (id BIGSERIAL PRIMARY KEY, email TEXT, full_name TEXT, created_at TIMESTAMP, is_active BOOLEAN);
CREATE TABLE products (id BIGSERIAL PRIMARY KEY, name TEXT, category TEXT, price NUMERIC, created_at TIMESTAMP);
CREATE TABLE orders (id BIGSERIAL PRIMARY KEY, user_id BIGINT, status TEXT, total_amount NUMERIC, created_at TIMESTAMP);
CREATE TABLE order_items (id BIGSERIAL PRIMARY KEY, order_id BIGINT, product_id BIGINT, quantity INT, price NUMERIC);
CREATE TABLE events_log (id BIGSERIAL PRIMARY KEY, user_id BIGINT, event_type TEXT, payload JSONB, created_at TIMESTAMP);
'''

FILE_SQL_SEED = r'''
\connect training;
INSERT INTO users (email, full_name, created_at, is_active) SELECT 'user'||i||'@example.com', 'User '||i, NOW(), true FROM generate_series(1, 100000) AS i;
INSERT INTO products (name, category, price, created_at) SELECT 'Product '||i, 'cat', (random()*100)::NUMERIC(10,2), NOW() FROM generate_series(1, 50000) AS i;
INSERT INTO orders (user_id, status, total_amount, created_at) SELECT (random()*99999+1)::BIGINT, 'new', (random()*500)::NUMERIC(10,2), NOW() FROM generate_series(1, 1000000) AS i;
INSERT INTO order_items (order_id, product_id, quantity, price) SELECT (random()*999999+1)::BIGINT, (random()*49999+1)::BIGINT, 1, 10 FROM generate_series(1, 3000000) AS i;
'''

FILE_SQL_VIEWS = r'''
CREATE VIEW bad_report_orders AS
SELECT u.email, o.id, p.name FROM orders o 
JOIN order_items oi ON oi.order_id=o.id JOIN products p ON p.id=oi.product_id JOIN users u ON u.id=o.user_id
WHERE o.created_at >= NOW() - INTERVAL '180 days';
'''

# 6. Docs
FILE_README = r'''# Postgres Training Lab
1. Run `python3 start.py` to build and launch.
2. Wait for "STAND IS READY".
3. Connect to localhost:5433 (slow) and 5434 (fast).
'''

FILE_TASK = r'''# Task: Fix the Database

## Scenario
The `pg_slow` database (port 5433) is performing poorly. Simple queries take seconds, and reports are crashing.
The `pg_normal` database (port 5434) contains the same data but works perfectly.

## Objectives

1. **Indexes are ignored**
   Query: `SELECT * FROM users WHERE email = 'user500@example.com';`
   Symptom: Slow execution, Seq Scan in EXPLAIN.
   Goal: Force the database to use the index.

2. **Sorting hits the disk**
   Query: `SELECT * FROM products ORDER BY price DESC LIMIT 5000;`
   Symptom: High disk usage, "Disk Merge" in EXPLAIN ANALYZE.
   Goal: Fix memory configuration.

3. **Joins are slow**
   Query: `SELECT count(*) FROM orders o JOIN order_items oi ON o.id = oi.order_id;`
   Symptom: Execution takes > 10 seconds.
   Goal: Enable efficient join algorithms.

4. **Table Bloat (Advanced)**
   Query: `SELECT count(*) FROM products;`
   Symptom: Slow for a small table (50k rows).
   Goal: Detect dead tuples and reclaim space.
'''

FILE_SOLUTIONS = r'''# Solutions Guide

The database is sabotaged using `ALTER SYSTEM` commands, which override `postgresql.conf`.

## 1. Fix Indexes
Problem: `random_page_cost` is set to 100000.
Solution:
```sql
ALTER SYSTEM SET enable_indexscan = on;
ALTER SYSTEM SET random_page_cost = 1.1;
SELECT pg_reload_conf();