# Solutions Guide

## 1. Fix Indexes
`ALTER SYSTEM SET enable_indexscan = on; ALTER SYSTEM SET random_page_cost = 1.1; SELECT pg_reload_conf();`

## 2. Fix Sorting
`ALTER SYSTEM SET work_mem = '16MB'; SELECT pg_reload_conf();`

## 3. Fix Joins
`ALTER SYSTEM SET enable_hashjoin = on; SELECT pg_reload_conf();`

## 4. Fix Bloat
Diagnostic:
`SELECT n_live_tup, n_dead_tup FROM pg_stat_user_tables WHERE relname = 'products';`
(You will see n_dead_tup >> n_live_tup)

Fix:
1. Enable autovacuum: `ALTER TABLE products SET (autovacuum_enabled = true);`
2. Reclaim space: `VACUUM FULL products;`
