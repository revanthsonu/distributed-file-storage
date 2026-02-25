"""Cluster management routes — health, operations log, rebalance, leader."""

from flask import Blueprint, request, jsonify
from db import get_db

cluster_bp = Blueprint('cluster', __name__)

# Will be set by app.py
consensus_manager = None
replication_manager = None


def set_managers(rm, cm):
    global replication_manager, consensus_manager
    replication_manager = rm
    consensus_manager = cm


# ── GET /api/cluster/health — Overall cluster health dashboard ──
@cluster_bp.route('/health', methods=['GET'])
def cluster_health():
    conn = get_db()

    node_stats = conn.execute("""
        SELECT
            COUNT(*) as total_nodes,
            SUM(CASE WHEN status = 'online' THEN 1 ELSE 0 END) as online_nodes,
            SUM(CASE WHEN status = 'offline' THEN 1 ELSE 0 END) as offline_nodes,
            SUM(capacity_bytes) as total_capacity,
            SUM(used_bytes) as total_used
        FROM nodes
    """).fetchone()

    file_stats = conn.execute("""
        SELECT
            COUNT(*) as total_files,
            COALESCE(SUM(size), 0) as total_size,
            SUM(CASE WHEN status = 'active' THEN 1 ELSE 0 END) as active_files,
            SUM(CASE WHEN status = 'degraded' THEN 1 ELSE 0 END) as degraded_files,
            SUM(CASE WHEN status = 'unavailable' THEN 1 ELSE 0 END) as unavailable_files
        FROM files
    """).fetchone()

    replica_stats = conn.execute("""
        SELECT
            COUNT(*) as total_replicas,
            SUM(CASE WHEN status = 'active' THEN 1 ELSE 0 END) as active_replicas,
            SUM(CASE WHEN status = 'lost' THEN 1 ELSE 0 END) as lost_replicas,
            SUM(CASE WHEN status = 'syncing' THEN 1 ELSE 0 END) as syncing_replicas
        FROM replicas
    """).fetchone()

    chunk_count = conn.execute('SELECT COUNT(*) as c FROM chunks').fetchone()['c']
    conn.close()

    consensus = consensus_manager.get_status() if consensus_manager else None

    total_nodes = node_stats['total_nodes'] or 1
    total_replicas = replica_stats['total_replicas'] or 1
    total_files = file_stats['total_files'] or 1

    health_score = round(
        (node_stats['online_nodes'] / total_nodes) * 40 +
        (replica_stats['active_replicas'] / total_replicas) * 40 +
        (file_stats['active_files'] / total_files) * 20
    )

    return jsonify({
        'health': health_score,
        'nodes': {
            'total': node_stats['total_nodes'],
            'online': node_stats['online_nodes'],
            'offline': node_stats['offline_nodes'],
            'totalCapacityGB': f"{(node_stats['total_capacity'] or 0) / (1024 ** 3):.1f}",
            'usedCapacityGB': f"{(node_stats['total_used'] or 0) / (1024 ** 3):.2f}",
            'utilizationPercent': round(((node_stats['total_used'] or 0) / max(node_stats['total_capacity'] or 1, 1)) * 100)
        },
        'files': {
            'total': file_stats['total_files'],
            'totalSizeMB': f"{(file_stats['total_size'] or 0) / (1024 ** 2):.1f}",
            'active': file_stats['active_files'],
            'degraded': file_stats['degraded_files'],
            'unavailable': file_stats['unavailable_files']
        },
        'replication': {
            'totalChunks': chunk_count,
            'totalReplicas': replica_stats['total_replicas'],
            'activeReplicas': replica_stats['active_replicas'],
            'lostReplicas': replica_stats['lost_replicas'],
            'syncingReplicas': replica_stats['syncing_replicas'],
            'replicationHealth': round(
                (replica_stats['active_replicas'] / max(replica_stats['total_replicas'] or 1, 1)) * 100
            )
        },
        'consensus': consensus
    })


# ── GET /api/cluster/operations — Recent operations log ──
@cluster_bp.route('/operations', methods=['GET'])
def get_operations():
    limit = request.args.get('limit', 50, type=int)
    op_type = request.args.get('type')

    conn = get_db()
    query = """
        SELECT o.*,
            f.name as file_name,
            n.name as node_name
        FROM operations_log o
        LEFT JOIN files f ON o.file_id = f.id
        LEFT JOIN nodes n ON o.node_id = n.id
    """
    params = []
    if op_type:
        query += ' WHERE o.type = ?'
        params.append(op_type)

    query += ' ORDER BY o.timestamp DESC LIMIT ?'
    params.append(limit)

    operations = conn.execute(query, params).fetchall()
    conn.close()

    return jsonify({'operations': [dict(o) for o in operations]})


# ── POST /api/cluster/rebalance — Trigger manual rebalance ──
@cluster_bp.route('/rebalance', methods=['POST'])
def rebalance():
    if not replication_manager:
        return jsonify({'error': 'Replication manager not initialized'}), 500

    result = replication_manager.rebalance()
    return jsonify({
        'message': 'Rebalance complete',
        'chunksChecked': result['checked'],
        'replicasMoved': result['moved']
    })


# ── GET /api/cluster/leader — Current leader info ──
@cluster_bp.route('/leader', methods=['GET'])
def get_leader():
    consensus = consensus_manager.get_status() if consensus_manager else None
    return jsonify({'consensus': consensus})
