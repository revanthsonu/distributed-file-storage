"""Node management routes — list, kill, restart, ring visualization."""

from flask import Blueprint, jsonify
from db import get_db

nodes_bp = Blueprint('nodes', __name__)

# Will be set by app.py
replication_manager = None
consensus_manager = None


def set_managers(rm, cm):
    global replication_manager, consensus_manager
    replication_manager = rm
    consensus_manager = cm


# ── GET /api/nodes — All nodes with status and metrics ──
@nodes_bp.route('/', methods=['GET'])
def list_nodes():
    conn = get_db()
    nodes = conn.execute("""
        SELECT n.*,
            (SELECT COUNT(*) FROM replicas r WHERE r.node_id = n.id AND r.status = 'active') as active_replicas,
            (SELECT COUNT(DISTINCT c.file_id) FROM replicas r
             JOIN chunks c ON r.chunk_id = c.id
             WHERE r.node_id = n.id AND r.status = 'active') as files_stored
        FROM nodes n
        ORDER BY n.id
    """).fetchall()

    enriched = []
    for n in nodes:
        n_dict = dict(n)
        n_dict['capacityPercent'] = round((n['used_bytes'] / n['capacity_bytes']) * 100) if n['capacity_bytes'] > 0 else 0
        n_dict['capacityGB'] = f"{n['capacity_bytes'] / (1024 ** 3):.1f}"
        n_dict['usedGB'] = f"{n['used_bytes'] / (1024 ** 3):.2f}"
        enriched.append(n_dict)

    conn.close()
    return jsonify({'nodes': enriched})


# ── POST /api/nodes/<id>/kill — Simulate node failure ──
@nodes_bp.route('/<int:node_id>/kill', methods=['POST'])
def kill_node(node_id):
    conn = get_db()
    node = conn.execute('SELECT * FROM nodes WHERE id = ?', (node_id,)).fetchone()
    if not node:
        conn.close()
        return jsonify({'error': 'Node not found'}), 404
    if node['status'] == 'offline':
        conn.close()
        return jsonify({'error': 'Node already offline'}), 400

    # Mark node offline
    conn.execute("UPDATE nodes SET status = 'offline', role = 'follower' WHERE id = ?", (node_id,))
    conn.execute(
        "INSERT INTO operations_log (type, node_id, details, status) VALUES ('node_kill', ?, ?, 'success')",
        (node_id, f"{node['name']} taken offline (simulated failure)")
    )
    conn.commit()
    conn.close()

    # Handle replication failover
    failover_result = replication_manager.handle_node_failure(node_id) if replication_manager else {'lostReplicas': 0, 'reReplicated': 0}

    # Check if leader election needed
    election_result = None
    if node['role'] == 'leader' and consensus_manager:
        election_result = consensus_manager.elect_leader(node_id)

    return jsonify({
        'message': f"{node['name']} killed",
        'failover': failover_result,
        'election': f"New leader: {election_result['name']}" if election_result else None
    })


# ── POST /api/nodes/<id>/restart — Bring node back online ──
@nodes_bp.route('/<int:node_id>/restart', methods=['POST'])
def restart_node(node_id):
    conn = get_db()
    node = conn.execute('SELECT * FROM nodes WHERE id = ?', (node_id,)).fetchone()
    if not node:
        conn.close()
        return jsonify({'error': 'Node not found'}), 404
    if node['status'] == 'online':
        conn.close()
        return jsonify({'error': 'Node already online'}), 400

    # Bring node back online
    conn.execute("UPDATE nodes SET status = 'online', last_heartbeat = datetime('now') WHERE id = ?", (node_id,))
    conn.execute("DELETE FROM replicas WHERE node_id = ? AND status = 'lost'", (node_id,))
    conn.commit()
    conn.close()

    # Handle recovery
    if replication_manager:
        replication_manager.handle_node_recovery(node_id)

    # If no leader, trigger election
    if consensus_manager and consensus_manager.check_election_needed():
        consensus_manager.elect_leader()

    return jsonify({'message': f"{node['name']} restarted and back online"})


# ── GET /api/nodes/ring — Hash ring visualization data ──
@nodes_bp.route('/ring', methods=['GET'])
def get_ring():
    ring_data = replication_manager.get_ring_data() if replication_manager else []

    conn = get_db()
    files = conn.execute('SELECT id, name, hash FROM files').fetchall()
    file_positions = []
    for f in files:
        pos = replication_manager.get_key_position(f['hash']) if replication_manager else {'angle': 0, 'normalized': 0}
        file_positions.append({'fileId': f['id'], 'fileName': f['name'], **pos})

    nodes = conn.execute('SELECT id, name, status, role, region FROM nodes').fetchall()
    conn.close()

    return jsonify({
        'ring': ring_data,
        'filePositions': file_positions,
        'nodes': [dict(n) for n in nodes]
    })
