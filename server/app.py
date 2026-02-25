"""Flask application entry point for Distributed File Storage API."""

from flask import Flask, jsonify
from flask_cors import CORS
from datetime import datetime

from engine.replication import ReplicationManager
from engine.consensus import ConsensusManager
from routes.files import files_bp, set_replication_manager
from routes.nodes import nodes_bp, set_managers as set_node_managers
from routes.cluster import cluster_bp, set_managers as set_cluster_managers

app = Flask(__name__)
app.url_map.strict_slashes = False
CORS(app)

# Initialize engines
replication_manager = ReplicationManager()
consensus_manager = ConsensusManager()

# Wire managers into route modules
set_replication_manager(replication_manager)
set_node_managers(replication_manager, consensus_manager)
set_cluster_managers(replication_manager, consensus_manager)

# Register blueprints
app.register_blueprint(files_bp, url_prefix='/api/files')
app.register_blueprint(nodes_bp, url_prefix='/api/nodes')
app.register_blueprint(cluster_bp, url_prefix='/api/cluster')


@app.route('/api/health')
def health_check():
    return jsonify({
        'status': 'ok',
        'service': 'distributed-file-storage',
        'timestamp': datetime.utcnow().isoformat()
    })


if __name__ == '__main__':
    print("\n🗄️  Distributed File Storage API running on http://localhost:3002")
    print("   ├── Files:   http://localhost:3002/api/files")
    print("   ├── Nodes:   http://localhost:3002/api/nodes")
    print("   ├── Cluster: http://localhost:3002/api/cluster/health")
    print("   └── Ring:    http://localhost:3002/api/nodes/ring\n")
    app.run(host='0.0.0.0', port=3002, debug=True)
