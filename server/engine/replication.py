"""
Replication Manager — handles file distribution, re-replication,
and rebalancing across the storage cluster.
"""

from db import get_db
from engine.hash_ring import ConsistentHashRing


class ReplicationManager:
    def __init__(self):
        self.ring = ConsistentHashRing(150)
        self._initialize_ring()

    def _initialize_ring(self):
        """Load online nodes into the hash ring."""
        conn = get_db()
        nodes = conn.execute("SELECT id FROM nodes WHERE status = 'online'").fetchall()
        for n in nodes:
            self.ring.add_node(n['id'])
        conn.close()

    def refresh_ring(self):
        """Refresh the hash ring with current online nodes."""
        conn = get_db()
        all_nodes = conn.execute('SELECT id FROM nodes').fetchall()
        for n in all_nodes:
            self.ring.remove_node(n['id'])
        online_nodes = conn.execute("SELECT id FROM nodes WHERE status = 'online'").fetchall()
        for n in online_nodes:
            self.ring.add_node(n['id'])
        conn.close()

    def distribute_file(self, file_id, replication_factor=2):
        """Distribute chunks for a new file upload."""
        conn = get_db()
        chunks = conn.execute('SELECT * FROM chunks WHERE file_id = ?', (file_id,)).fetchall()
        file = conn.execute('SELECT * FROM files WHERE id = ?', (file_id,)).fetchone()

        results = []
        for chunk in chunks:
            chunk_key = f"{file['hash']}-chunk-{chunk['chunk_index']}"
            target_nodes = self.ring.get_replica_nodes(chunk_key, replication_factor)
            for node_id in target_nodes:
                conn.execute(
                    "INSERT OR IGNORE INTO replicas (chunk_id, node_id, status) VALUES (?, ?, 'active')",
                    (chunk['id'], node_id)
                )
                results.append({
                    'chunkId': chunk['id'],
                    'nodeId': node_id,
                    'chunkIndex': chunk['chunk_index']
                })

        conn.commit()
        self._update_node_usage(conn)
        conn.close()
        return results

    def handle_node_failure(self, node_id):
        """Handle node failure — mark replicas as lost, re-replicate."""
        conn = get_db()
        results = {'lostReplicas': 0, 'reReplicated': 0}

        # Mark all replicas on this node as lost
        cursor = conn.execute(
            "UPDATE replicas SET status = 'lost' WHERE node_id = ? AND status = 'active'",
            (node_id,)
        )
        results['lostReplicas'] = cursor.rowcount

        # Find under-replicated chunks
        under_replicated = conn.execute("""
            SELECT c.id as chunk_id, c.file_id, c.chunk_index, f.hash as file_hash,
                   f.replication_factor,
                   COUNT(CASE WHEN r.status = 'active' THEN 1 END) as active_replicas
            FROM chunks c
            JOIN files f ON c.file_id = f.id
            JOIN replicas r ON r.chunk_id = c.id
            WHERE c.id IN (SELECT chunk_id FROM replicas WHERE node_id = ? AND status = 'lost')
            GROUP BY c.id
            HAVING active_replicas < f.replication_factor
        """, (node_id,)).fetchall()

        for chunk in under_replicated:
            chunk_key = f"{chunk['file_hash']}-chunk-{chunk['chunk_index']}"
            existing_nodes = [
                r['node_id'] for r in conn.execute(
                    "SELECT node_id FROM replicas WHERE chunk_id = ? AND status = 'active'",
                    (chunk['chunk_id'],)
                ).fetchall()
            ]

            candidates = self.ring.get_replica_nodes(chunk_key, chunk['replication_factor'] + 2)
            new_node = next(
                (n for n in candidates if n != node_id and n not in existing_nodes),
                None
            )

            if new_node:
                conn.execute(
                    "INSERT OR IGNORE INTO replicas (chunk_id, node_id, status) VALUES (?, ?, 'active')",
                    (chunk['chunk_id'], new_node)
                )
                results['reReplicated'] += 1

        # Log the operation
        conn.execute(
            "INSERT INTO operations_log (type, node_id, details, status) VALUES ('failover', ?, ?, 'success')",
            (node_id, f"Node failure handled: {results['lostReplicas']} replicas lost, {results['reReplicated']} re-replicated")
        )

        conn.commit()
        self._update_file_statuses(conn)
        self._update_node_usage(conn)
        conn.close()
        return results

    def handle_node_recovery(self, node_id):
        """Handle node recovery — refresh ring."""
        self.refresh_ring()
        conn = get_db()
        conn.execute(
            "INSERT INTO operations_log (type, node_id, details, status) VALUES ('node_restart', ?, 'Node back online, ring updated', 'success')",
            (node_id,)
        )
        conn.commit()
        self._update_file_statuses(conn)
        self._update_node_usage(conn)
        conn.close()
        return {'rebalanced': 0}

    def rebalance(self):
        """Full cluster rebalance — redistribute chunks evenly."""
        self.refresh_ring()
        conn = get_db()
        results = {'moved': 0, 'checked': 0}

        chunks = conn.execute("""
            SELECT c.id as chunk_id, c.file_id, c.chunk_index, f.hash as file_hash, f.replication_factor
            FROM chunks c JOIN files f ON c.file_id = f.id
        """).fetchall()

        for chunk in chunks:
            results['checked'] += 1
            chunk_key = f"{chunk['file_hash']}-chunk-{chunk['chunk_index']}"
            ideal_nodes = self.ring.get_replica_nodes(chunk_key, chunk['replication_factor'])

            current_nodes = [
                r['node_id'] for r in conn.execute(
                    "SELECT node_id FROM replicas WHERE chunk_id = ? AND status = 'active'",
                    (chunk['chunk_id'],)
                ).fetchall()
            ]

            for nid in ideal_nodes:
                if nid not in current_nodes:
                    conn.execute(
                        "INSERT OR IGNORE INTO replicas (chunk_id, node_id, status) VALUES (?, ?, 'active')",
                        (chunk['chunk_id'], nid)
                    )
                    results['moved'] += 1

        conn.execute(
            "INSERT INTO operations_log (type, details, status) VALUES ('rebalance', ?, 'success')",
            (f"Rebalance complete: {results['checked']} chunks checked, {results['moved']} replicas added",)
        )
        conn.commit()
        self._update_file_statuses(conn)
        self._update_node_usage(conn)
        conn.close()
        return results

    def get_file_availability(self, file_id):
        """Get file availability — what percentage of chunks are accessible."""
        conn = get_db()
        result = conn.execute("""
            SELECT
                COUNT(DISTINCT c.id) as total_chunks,
                COUNT(DISTINCT CASE WHEN r.status = 'active' THEN c.id END) as available_chunks
            FROM chunks c
            LEFT JOIN replicas r ON r.chunk_id = c.id
            LEFT JOIN nodes n ON r.node_id = n.id AND n.status = 'online'
            WHERE c.file_id = ?
        """, (file_id,)).fetchone()
        conn.close()

        total = result['total_chunks']
        available = result['available_chunks']
        return {
            'totalChunks': total,
            'availableChunks': available,
            'availability': round((available / total) * 100) if total > 0 else 0
        }

    def get_chunk_mapping(self, file_id):
        """Get chunk-to-node mapping for a file."""
        conn = get_db()
        rows = conn.execute("""
            SELECT c.id as chunk_id, c.chunk_index, c.size, c.hash,
                   r.node_id, r.status as replica_status,
                   n.name as node_name, n.status as node_status, n.region
            FROM chunks c
            JOIN replicas r ON r.chunk_id = c.id
            JOIN nodes n ON r.node_id = n.id
            WHERE c.file_id = ?
            ORDER BY c.chunk_index, n.name
        """, (file_id,)).fetchall()
        conn.close()
        return [dict(r) for r in rows]

    def get_ring_data(self):
        """Get ring visualization data."""
        return self.ring.get_ring_visualization()

    def get_key_position(self, key):
        """Get key position on ring."""
        return self.ring.get_key_position(key)

    def _update_file_statuses(self, conn):
        """Update file statuses based on chunk availability."""
        files = conn.execute('SELECT id FROM files').fetchall()
        for file in files:
            avail = self.get_file_availability(file['id'])
            if avail['availability'] == 0:
                status = 'unavailable'
            elif avail['availability'] < 100:
                status = 'degraded'
            else:
                status = 'active'
            conn.execute('UPDATE files SET status = ? WHERE id = ?', (status, file['id']))
        conn.commit()

    def _update_node_usage(self, conn=None):
        """Update used_bytes on all nodes."""
        should_close = conn is None
        if conn is None:
            conn = get_db()
        conn.execute("""
            UPDATE nodes SET used_bytes = (
                SELECT COALESCE(SUM(c.size), 0)
                FROM replicas r JOIN chunks c ON r.chunk_id = c.id
                WHERE r.node_id = nodes.id AND r.status = 'active'
            )
        """)
        conn.commit()
        if should_close:
            conn.close()
