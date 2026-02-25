"""
Simplified Raft-inspired consensus module.
Manages leader election and operation logging across the cluster.
"""

import re
from db import get_db


class ConsensusManager:
    def __init__(self):
        self.current_term = self._get_latest_term()

    def _get_latest_term(self):
        """Get the latest election term from the log."""
        conn = get_db()
        row = conn.execute(
            "SELECT details FROM operations_log WHERE type = 'election' ORDER BY timestamp DESC LIMIT 1"
        ).fetchone()
        conn.close()

        if row and row['details']:
            match = re.search(r'term (\d+)', row['details'])
            return int(match.group(1)) if match else 1
        return 1

    def get_leader(self):
        """Get current leader."""
        conn = get_db()
        leader = conn.execute("SELECT * FROM nodes WHERE role = 'leader' LIMIT 1").fetchone()
        conn.close()
        return dict(leader) if leader else None

    def elect_leader(self, exclude_node_id=None):
        """Trigger a new leader election."""
        self.current_term += 1
        conn = get_db()

        # All nodes become followers first
        conn.execute("UPDATE nodes SET role = 'follower'")

        # Find eligible candidates
        if exclude_node_id:
            candidates = conn.execute(
                "SELECT * FROM nodes WHERE status = 'online' AND id != ? ORDER BY id ASC",
                (exclude_node_id,)
            ).fetchall()
        else:
            candidates = conn.execute(
                "SELECT * FROM nodes WHERE status = 'online' ORDER BY id ASC"
            ).fetchall()

        if not candidates:
            conn.execute(
                "INSERT INTO operations_log (type, details, status) VALUES ('election', ?, 'failed')",
                (f"Election failed (term {self.current_term}) — no eligible candidates",)
            )
            conn.commit()
            conn.close()
            return None

        # Elect first candidate (lowest ID, simulating longest log)
        new_leader = dict(candidates[0])
        conn.execute("UPDATE nodes SET role = 'leader' WHERE id = ?", (new_leader['id'],))
        conn.execute(
            "INSERT INTO operations_log (type, node_id, details, status) VALUES ('election', ?, ?, 'success')",
            (new_leader['id'], f"{new_leader['name']} elected as leader (term {self.current_term})")
        )

        conn.commit()
        conn.close()
        new_leader['role'] = 'leader'
        return new_leader

    def check_election_needed(self):
        """Check if an election is needed."""
        leader = self.get_leader()
        return leader is None or leader.get('status') == 'offline'

    def get_status(self):
        """Get cluster consensus status."""
        conn = get_db()
        leader = self.get_leader()
        online_nodes = conn.execute("SELECT COUNT(*) as c FROM nodes WHERE status = 'online'").fetchone()['c']
        total_nodes = conn.execute("SELECT COUNT(*) as c FROM nodes").fetchone()['c']
        conn.close()

        quorum = (total_nodes // 2) + 1
        return {
            'term': self.current_term,
            'leader': {'id': leader['id'], 'name': leader['name'], 'region': leader['region']} if leader else None,
            'quorum': quorum,
            'onlineNodes': online_nodes,
            'totalNodes': total_nodes,
            'hasQuorum': online_nodes >= quorum,
            'electionNeeded': self.check_election_needed()
        }
