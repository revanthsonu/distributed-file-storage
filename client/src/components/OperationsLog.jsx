import { useState, useEffect } from 'react';
import { getOperations } from '../utils/api';

const OP_ICONS = {
    upload: '↑', download: '↓', delete: '✕', replicate: '⇆',
    rebalance: '⟳', failover: '⚠', election: '★', node_kill: '⚡', node_restart: '↻'
};

const OP_LABELS = {
    upload: 'Upload', download: 'Download', delete: 'Delete', replicate: 'Replicate',
    rebalance: 'Rebalance', failover: 'Failover', election: 'Election',
    node_kill: 'Node Kill', node_restart: 'Node Restart'
};

export default function OperationsLog() {
    const [operations, setOperations] = useState([]);
    const [filter, setFilter] = useState('all');
    const [loading, setLoading] = useState(true);

    useEffect(() => { loadOps(); }, []);

    async function loadOps() {
        const data = await getOperations(100);
        if (data.operations) setOperations(data.operations);
        setLoading(false);
    }

    const filtered = filter === 'all'
        ? operations
        : operations.filter(o => o.type === filter);

    const opTypes = ['all', ...new Set(operations.map(o => o.type))];

    function formatTime(ts) {
        if (!ts) return '—';
        const d = new Date(ts + 'Z');
        const now = new Date();
        const diff = Math.floor((now - d) / 1000);
        if (diff < 60) return `${diff}s ago`;
        if (diff < 3600) return `${Math.floor(diff / 60)}m ago`;
        if (diff < 86400) return `${Math.floor(diff / 3600)}h ago`;
        return `${Math.floor(diff / 86400)}d ago`;
    }

    if (loading) return <div className="card" style={{ textAlign: 'center', padding: '60px' }}>Loading operations...</div>;

    return (
        <div className="card">
            <div className="card-header">
                <span className="card-title">📋 Operations Log</span>
                <span className="card-subtitle">{filtered.length} entries</span>
            </div>

            {/* Filter Tabs */}
            <div style={{ display: 'flex', gap: '6px', marginBottom: '16px', flexWrap: 'wrap' }}>
                {opTypes.map(type => (
                    <button key={type}
                        className={`btn btn-sm ${filter === type ? 'btn-primary' : ''}`}
                        onClick={() => setFilter(type)}>
                        {type === 'all' ? 'All' : (OP_LABELS[type] || type)}
                    </button>
                ))}
            </div>

            {/* Operations List */}
            <div>
                {filtered.length === 0 && (
                    <div style={{ textAlign: 'center', padding: '30px', color: 'var(--text-muted)' }}>No operations found</div>
                )}
                {filtered.map(op => (
                    <div className="op-entry" key={op.id}>
                        <div className={`op-icon ${op.type}`}>
                            {OP_ICONS[op.type] || '?'}
                        </div>
                        <div className="op-details">
                            <div className="op-text">{op.details}</div>
                            <div className="op-meta">
                                {OP_LABELS[op.type] || op.type}
                                {op.node_name && <> • {op.node_name}</>}
                                {op.file_name && <> • {op.file_name}</>}
                                <> • {formatTime(op.timestamp)}</>
                                <> • <span style={{ color: op.status === 'success' ? 'var(--green)' : 'var(--red)' }}>{op.status}</span></>
                            </div>
                        </div>
                    </div>
                ))}
            </div>
        </div>
    );
}
