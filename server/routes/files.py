"""File management routes — upload, list, detail, download, delete."""

import hashlib
from flask import Blueprint, request, jsonify
from db import get_db

files_bp = Blueprint('files', __name__)

# Will be set by app.py
replication_manager = None


def set_replication_manager(rm):
    global replication_manager
    replication_manager = rm


# ── GET /api/files — List all files with availability ──
@files_bp.route('/', methods=['GET'])
def list_files():
    conn = get_db()
    files = conn.execute("""
        SELECT f.*,
            (SELECT COUNT(*) FROM chunks WHERE file_id = f.id) as chunk_count_actual,
            (SELECT COUNT(DISTINCT r.node_id) FROM replicas r
             JOIN chunks c ON r.chunk_id = c.id
             WHERE c.file_id = f.id AND r.status = 'active') as active_nodes
        FROM files f
        ORDER BY f.uploaded_at DESC
    """).fetchall()

    enriched = []
    for f in files:
        f_dict = dict(f)
        avail = replication_manager.get_file_availability(f['id']) if replication_manager else {'availability': 100}
        f_dict['availability'] = avail['availability']
        enriched.append(f_dict)

    conn.close()
    return jsonify({'files': enriched})


# ── GET /api/files/<id> — File detail with chunk mapping ──
@files_bp.route('/<int:file_id>', methods=['GET'])
def get_file(file_id):
    conn = get_db()
    file = conn.execute('SELECT * FROM files WHERE id = ?', (file_id,)).fetchone()
    if not file:
        conn.close()
        return jsonify({'error': 'File not found'}), 404

    file_dict = dict(file)
    chunk_mapping = replication_manager.get_chunk_mapping(file['id']) if replication_manager else []
    availability = replication_manager.get_file_availability(file['id']) if replication_manager else {'availability': 100, 'totalChunks': 0, 'availableChunks': 0}
    ring_position = replication_manager.get_key_position(file['hash']) if replication_manager else None

    # Group chunks with their replicas
    chunk_map = {}
    for row in chunk_mapping:
        cid = row['chunk_id']
        if cid not in chunk_map:
            chunk_map[cid] = {
                'chunkId': cid,
                'chunkIndex': row['chunk_index'],
                'size': row['size'],
                'hash': row['hash'],
                'replicas': []
            }
        chunk_map[cid]['replicas'].append({
            'nodeId': row['node_id'],
            'nodeName': row['node_name'],
            'nodeStatus': row['node_status'],
            'replicaStatus': row['replica_status'],
            'region': row['region']
        })

    conn.close()
    return jsonify({
        'file': file_dict,
        'availability': availability,
        'ringPosition': ring_position,
        'chunks': list(chunk_map.values())
    })


# ── POST /api/files/upload — Upload a new file ──
@files_bp.route('/upload', methods=['POST'])
def upload_file():
    data = request.get_json()
    name = data.get('name')
    size = data.get('size')
    mime_type = data.get('mimeType', 'application/octet-stream')
    replication_factor = data.get('replicationFactor', 2)

    if not name or not size:
        return jsonify({'error': 'Name and size are required'}), 400

    CHUNK_SIZE = 4 * 1024 * 1024  # 4 MB
    import time
    file_hash = hashlib.md5(f"{name}{size}{time.time()}".encode()).hexdigest()
    chunk_count = max(1, -(-size // CHUNK_SIZE))  # ceiling division

    conn = get_db()

    # Create file record
    cursor = conn.execute(
        "INSERT INTO files (name, size, hash, mime_type, chunk_count, replication_factor, status) VALUES (?, ?, ?, ?, ?, ?, 'active')",
        (name, size, file_hash, mime_type, chunk_count, replication_factor)
    )
    file_id = cursor.lastrowid

    # Create chunks
    for i in range(chunk_count):
        chunk_size = (size % CHUNK_SIZE or CHUNK_SIZE) if i == chunk_count - 1 else CHUNK_SIZE
        chunk_hash = hashlib.md5(f"{file_hash}-{i}".encode()).hexdigest()
        conn.execute(
            'INSERT INTO chunks (file_id, chunk_index, size, hash) VALUES (?, ?, ?, ?)',
            (file_id, i, chunk_size, chunk_hash)
        )

    conn.commit()

    # Distribute via hash ring
    distribution = replication_manager.distribute_file(file_id, replication_factor) if replication_manager else []

    # Log operation
    conn2 = get_db()
    conn2.execute(
        "INSERT INTO operations_log (type, file_id, details, status) VALUES ('upload', ?, ?, 'success')",
        (file_id, f'File "{name}" uploaded ({chunk_count} chunks, RF={replication_factor})')
    )
    conn2.commit()
    conn2.close()
    conn.close()

    return jsonify({
        'message': 'File uploaded successfully',
        'fileId': file_id,
        'chunks': chunk_count,
        'replicas': len(distribution)
    })


# ── DELETE /api/files/<id> — Delete a file ──
@files_bp.route('/<int:file_id>', methods=['DELETE'])
def delete_file(file_id):
    conn = get_db()
    file = conn.execute('SELECT * FROM files WHERE id = ?', (file_id,)).fetchone()
    if not file:
        conn.close()
        return jsonify({'error': 'File not found'}), 404

    conn.execute('DELETE FROM files WHERE id = ?', (file_id,))
    conn.execute(
        "INSERT INTO operations_log (type, file_id, details, status) VALUES ('delete', ?, ?, 'success')",
        (file['id'], f'File "{file["name"]}" deleted')
    )
    conn.commit()

    if replication_manager:
        replication_manager._update_node_usage()

    conn.close()
    return jsonify({'message': 'File deleted', 'fileName': file['name']})


# ── GET /api/files/<id>/download — Simulate download ──
@files_bp.route('/<int:file_id>/download', methods=['GET'])
def download_file(file_id):
    conn = get_db()
    file = conn.execute('SELECT * FROM files WHERE id = ?', (file_id,)).fetchone()
    if not file:
        conn.close()
        return jsonify({'error': 'File not found'}), 404

    availability = replication_manager.get_file_availability(file['id']) if replication_manager else {'availability': 100}

    if availability['availability'] == 0:
        conn.close()
        return jsonify({'error': 'File unavailable — no active replicas'}), 503

    conn.execute(
        "INSERT INTO operations_log (type, file_id, details, status) VALUES ('download', ?, ?, 'success')",
        (file['id'], f'File "{file["name"]}" downloaded ({availability["availability"]}% available)')
    )
    conn.commit()
    conn.close()

    return jsonify({
        'message': 'Download simulated successfully',
        'file': file['name'],
        'size': file['size'],
        'availability': availability['availability'],
        'note': 'Warning: Some chunks served from degraded replicas' if availability['availability'] < 100 else 'All chunks served from healthy replicas'
    })
