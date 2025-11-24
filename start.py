import os
import subprocess
import sys
import time
import shutil

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SRC_DIR = os.path.join(BASE_DIR, "src")
DEPLOY_DIR = os.path.join(BASE_DIR, "deploy")

def ensure_dir_exists(path):
    for i in range(5):
        try:
            os.makedirs(path, exist_ok=True)
            return
        except OSError:
            time.sleep(0.2)
    os.makedirs(path, exist_ok=True)

def clean_and_copy(src_rel_path, dest_rel_path):
    src_path = os.path.join(SRC_DIR, src_rel_path)
    dest_path = os.path.join(DEPLOY_DIR, dest_rel_path)
    try:
        with open(src_path, 'r', encoding='utf-8') as f:
            content = f.read()
        content = content.replace('\r\n', '\n')
        ensure_dir_exists(os.path.dirname(dest_path))
        with open(dest_path, 'w', encoding='utf-8', newline='\n') as f:
            f.write(content)
        print(f"[OK] Processed: {src_rel_path}")
    except Exception as e:
        print(f"[ERROR] Failed to copy {src_rel_path}: {e}")
        sys.exit(1)

def build_deploy_folder():
    print(f"--- 1. BUILDING ARTIFACTS ---")
    if os.path.exists(DEPLOY_DIR):
        try:
            shutil.rmtree(DEPLOY_DIR)
            time.sleep(1) 
        except OSError:
            subprocess.run(f"rm -rf {DEPLOY_DIR}", shell=True)
            time.sleep(1)

    clean_and_copy("configs/slow.conf", "configs/slow.conf")
    clean_and_copy("configs/pg_hba.conf", "configs/pg_hba.conf")
    clean_and_copy("sql/01_schema.sql", "sql/01_schema.sql")
    clean_and_copy("sql/02_seed.sql", "sql/02_seed.sql")
    clean_and_copy("sql/03_bad_queries.sql", "sql/03_bad_queries.sql")

def run_cmd(cmd):
    subprocess.run(cmd, shell=True, stderr=subprocess.DEVNULL, stdout=subprocess.DEVNULL)

def inject_bloat():
    """Создает 'мертвые души' в таблице products"""
    print("\n[BLOAT] Injecting Table Bloat into 'products'...")
    
    # 1. Отключаем уборщика мусора для этой таблицы
    subprocess.run('docker exec slow_pg psql -U postgres -d training -c "ALTER TABLE products SET (autovacuum_enabled = false, toast.autovacuum_enabled = false);"', shell=True, stdout=subprocess.DEVNULL)
    
    # 2. Делаем много обновлений, чтобы создать мертвые версии строк
    print("        Updating table multiple times (this creates dead tuples)...")
    for i in range(1, 6): # 5 проходов обновления всей таблицы
        sys.stdout.write(f"\r        Pass {i}/5...")
        sys.stdout.flush()
        # Обновляем цену туда-сюда (+1, -1)
        subprocess.run('docker exec slow_pg psql -U postgres -d training -c "UPDATE products SET price = price + 1;"', shell=True, stdout=subprocess.DEVNULL)
        subprocess.run('docker exec slow_pg psql -U postgres -d training -c "UPDATE products SET price = price - 1;"', shell=True, stdout=subprocess.DEVNULL)
    
    print("\n[BLOAT] Done. Table size increased significantly.")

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
    
    # Сначала раздуваем таблицу (это занимает время)
    inject_bloat()
    
    print("[INFO] Applying configuration sabotage...")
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
    run_cmd("docker-compose down -v")
    build_deploy_folder()
    print("--- 2. STARTING DOCKER ---")
    subprocess.run("docker-compose up -d", shell=True)
    sabotage_database()
    print("\n[SUCCESS] STAND IS READY!")
    print("   Slow DB: localhost:5433")
    print("   Normal DB: localhost:5434")
