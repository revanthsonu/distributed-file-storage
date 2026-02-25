"""Seed the database with initial cluster data."""

import hashlib
import sqlite3
import os

from db import get_db, init_db


def seed():
    print('🌱 Seeding distributed file storage database...\n')

    conn = get_db()

    # Clear existing data
    conn.execute('DELETE FROM operations_log')
    conn.execute('DELETE FROM replicas')
    conn.execute('DELETE FROM chunks')
    conn.execute('DELETE FROM files')
    conn.execute('DELETE FROM nodes')
    conn.commit()

    # ── Seed 6 nodes across 3 regions ──
    nodes = [
        ('node-alpha', '10.0.1.1', 9001, 'us-east', 'leader'),
        ('node-beta', '10.0.1.2', 9002, 'us-east', 'follower'),
        ('node-gamma', '10.0.2.1', 9003, 'us-west', 'follower'),
        ('node-delta', '10.0.2.2', 9004, 'us-west', 'follower'),
        ('node-epsilon', '10.0.3.1', 9005, 'eu-west', 'follower'),
        ('node-zeta', '10.0.3.2', 9006, 'eu-west', 'follower'),
    ]

    capacity = 10 * 1024 * 1024 * 1024  # 10 GB
    node_ids = []
    for name, host, port, region, role in nodes:
        cursor = conn.execute(
            'INSERT INTO nodes (name, host, port, region, role, capacity_bytes, used_bytes) VALUES (?, ?, ?, ?, ?, ?, ?)',
            (name, host, port, region, role, capacity, 0)
        )
        node_ids.append(cursor.lastrowid)

    print(f'  ✅ Created {len(nodes)} storage nodes across 3 regions')

    # ── Seed sample files ──
    sample_files = [
        ('quarterly-report-2024.pdf', 2_450_000, 'application/pdf'),
        ('user-database-backup.sql', 15_800_000, 'application/sql'),
        ('product-images.tar.gz', 85_200_000, 'application/gzip'),
        ('server-logs-january.txt', 5_600_000, 'text/plain'),
        ('ml-training-data.csv', 120_000_000, 'text/csv'),
        ('docker-compose.yml', 4_200, 'text/yaml'),
        ('frontend-bundle.js', 1_850_000, 'application/javascript'),
        ('customer-analytics.parquet', 45_000_000, 'application/octet-stream'),
    ]

    CHUNK_SIZE = 4 * 1024 * 1024  # 4 MB

    for i, (name, size, mime) in enumerate(sample_files):
        file_hash = hashlib.md5(f"{name}{size}".encode()).hexdigest()
        chunk_count = max(1, -(-size // CHUNK_SIZE))
        replication_factor = 2

        cursor = conn.execute(
            "INSERT INTO files (name, size, hash, mime_type, chunk_count, replication_factor, status) VALUES (?, ?, ?, ?, ?, ?, 'active')",
            (name, size, file_hash, mime, chunk_count, replication_factor)
        )
        file_id = cursor.lastrowid

        for ci in range(chunk_count):
            chunk_size = (size % CHUNK_SIZE or CHUNK_SIZE) if ci == chunk_count - 1 else CHUNK_SIZE
            chunk_hash = hashlib.md5(f"{file_hash}-{ci}".encode()).hexdigest()
            chunk_cursor = conn.execute(
                'INSERT INTO chunks (file_id, chunk_index, size, hash) VALUES (?, ?, ?, ?)',
                (file_id, ci, chunk_size, chunk_hash)
            )
            chunk_id = chunk_cursor.lastrowid

            # Place replicas on different nodes
            primary_idx = (i + ci) % len(node_ids)
            replica_idx = (primary_idx + 1) % len(node_ids)
            conn.execute(
                "INSERT INTO replicas (chunk_id, node_id, status) VALUES (?, ?, 'active')",
                (chunk_id, node_ids[primary_idx])
            )
            conn.execute(
                "INSERT INTO replicas (chunk_id, node_id, status) VALUES (?, ?, 'active')",
                (chunk_id, node_ids[replica_idx])
            )

        # Log upload with staggered timestamps
        offset_hours = (len(sample_files) - i) * 2
        conn.execute(
            "INSERT INTO operations_log (type, file_id, details, status, timestamp) VALUES ('upload', ?, ?, 'success', datetime('now', ?))",
            (file_id, f'File "{name}" uploaded ({chunk_count} chunks, RF=2)', f'-{offset_hours} hours')
        )

    # Add historical operations
    conn.execute(
        "INSERT INTO operations_log (type, node_id, details, status, timestamp) VALUES ('election', ?, 'node-alpha elected as leader (term 1)', 'success', datetime('now', '-24 hours'))",
        (node_ids[0],)
    )
    conn.execute(
        "INSERT INTO operations_log (type, details, status, timestamp) VALUES ('rebalance', 'Cluster rebalance completed — 0 chunks moved', 'success', datetime('now', '-12 hours'))"
    )

    conn.commit()
    print(f'  ✅ Created {len(sample_files)} files with chunks and replicas')
    print('  ✅ Created operation history\n')

    # Update node used_bytes
    conn.execute("""
        UPDATE nodes SET used_bytes = (
            SELECT COALESCE(SUM(c.size), 0)
            FROM replicas r JOIN chunks c ON r.chunk_id = c.id
            WHERE r.node_id = nodes.id AND r.status = 'active'
        )
    """)
    conn.commit()
    print('  ✅ Updated node storage usage\n')

    # Summary
    file_count = conn.execute('SELECT COUNT(*) as c FROM files').fetchone()['c']
    chunk_count = conn.execute('SELECT COUNT(*) as c FROM chunks').fetchone()['c']
    replica_count = conn.execute('SELECT COUNT(*) as c FROM replicas').fetchone()['c']
    print(f'📊 Summary: {len(nodes)} nodes, {file_count} files, {chunk_count} chunks, {replica_count} replicas')
    print('✨ Seed complete!\n')

    conn.close()


if __name__ == '__main__':
    seed()
