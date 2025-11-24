import subprocess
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
    try:
        while True:
            if random.random() < 0.5: run_table_lock()
            else: run_row_lock()
            time.sleep(random.randint(10, 20))
    except KeyboardInterrupt:
        print("\nStopped.")
