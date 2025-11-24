# Task: Fix the Database

## Objectives
1. **Indexes are ignored**: `SELECT * FROM users WHERE email = '...';`
2. **Sorting hits the disk**: `SELECT * FROM products ORDER BY price DESC;`
3. **Joins are slow**: `SELECT count(*) FROM orders o JOIN order_items ...;`
4. **Table Bloat**: Table `products` is small (50k rows) but scanning it takes too long.
   - Find out why `SELECT count(*) FROM products` is slower than it should be.
   - Check dead tuples and physical size.
   - Fix it.
