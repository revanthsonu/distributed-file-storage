import { useState, useEffect } from 'react';
import { getClusterHealth } from '../utils/api';

const OP_ICONS = {
    upload: '↑', download: '↓', delete: '✕', replicate: '⇆',
    rebalance: '⟳', failover: '⚠', election: '★', node_kill: '✕', node_restart: '↻'
};

export default function Dashboard() {
    const [health, setHealth] = useState(null);
    const [loading, setLoading] = useState(true);

    useEffect(() => {
        loadHealth();
        const interval = setInterval(loadHealth, 5000);
        return () => clearInterval(interval);
    }, []);

    async function loadHealth() {
        const data = await getClusterHealth();
        if (!data.error) setHealth(data);
        setLoading(false);
    }

    if (loading) return <div className="card" style={{ textAlign: 'center', padding: '60px' }}>Loading cluster health...</div>;
    if (!health) return <div className="card" style={{ textAlign: 'center', padding: '60px' }}>Unable to connect to cluster</div>;

    const { nodes, files, replication, consensus } = health;

    return (
        <div>
            {/* KPIs */}
            <div className="kpi-grid">
                <div className="kpi-card">
                    <div className="kpi-label">Cluster Health</div>
                    <div className="kpi-value" style={{ color: health.health >= 80 ? 'var(--green)' : health.health >= 50 ? 'var(--yellow)' : 'var(--red)' }}>
                        {health.health}%
                    </div>
                    <div className="kpi-detail">{nodes.online}/{nodes.total} nodes online</div>
                </div>

                <div className="kpi-card">
                    <div className="kpi-label">Files Stored</div>
                    <div className="kpi-value">{files.total}</div>
                    <div className="kpi-detail">{files.totalSizeMB} MB total</div>
                </div>

                <div className="kpi-card">
                    <div className="kpi-label">Replication Health</div>
                    <div className="kpi-value" style={{ color: replication.replicationHealth >= 90 ? 'var(--green)' : 'var(--yellow)' }}>
                        {replication.replicationHealth}%
                    </div>
                    <div className="kpi-detail">{replication.activeReplicas}/{replication.totalReplicas} active</div>
                </div>

                <div className="kpi-card">
                    <div className="kpi-label">Storage Used</div>
                    <div className="kpi-value">{nodes.usedCapacityGB}<span style={{ fontSize: '0.9rem', color: 'var(--text-muted)' }}> GB</span></div>
                    <div className="kpi-detail">{nodes.utilizationPercent}% of {nodes.totalCapacityGB} GB</div>
                </div>
            </div>

            {/* Two-column layout */}
            <div className="content-grid">
                {/* Consensus Status */}
                <div className="card">
                    <div className="card-header">
                        <span className="card-title">⚡ Consensus Status</span>
                        {consensus && <span className="card-subtitle">Term {consensus.term}</span>}
                    </div>
                    {consensus && (
                        <div>
                            <div style={{ display: 'flex', gap: '16px', marginBottom: '12px' }}>
                                <div>
                                    <div className="kpi-label">Leader</div>
                                    <div style={{ fontFamily: 'var(--font-mono)', fontWeight: 600, color: 'var(--accent)' }}>
                                        {consensus.leader?.name || 'None'}
                                    </div>
                                </div>
                                <div>
                                    <div className="kpi-label">Region</div>
                                    <div style={{ fontFamily: 'var(--font-mono)' }}>{consensus.leader?.region || '—'}</div>
                                </div>
                                <div>
                                    <div className="kpi-label">Quorum</div>
                                    <span className={`status-badge ${consensus.hasQuorum ? 'status-active' : 'status-unavailable'}`}>
                                        {consensus.hasQuorum ? 'met' : 'lost'}
                                    </span>
                                </div>
                            </div>
                            <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>
                                Requires {consensus.quorum} of {consensus.totalNodes} nodes for quorum
                            </div>
                        </div>
                    )}
                </div>

                {/* File Status Breakdown */}
                <div className="card">
                    <div className="card-header">
                        <span className="card-title">📁 File Status</span>
                        <span className="card-subtitle">{replication.totalChunks} chunks</span>
                    </div>
                    <div style={{ display: 'flex', gap: '24px' }}>
                        <div>
                            <div className="kpi-label">Active</div>
                            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '1.4rem', fontWeight: 700, color: 'var(--green)' }}>
                                {files.active}
                            </div>
                        </div>
                        <div>
                            <div className="kpi-label">Degraded</div>
                            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '1.4rem', fontWeight: 700, color: 'var(--yellow)' }}>
                                {files.degraded}
                            </div>
                        </div>
                        <div>
                            <div className="kpi-label">Unavailable</div>
                            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '1.4rem', fontWeight: 700, color: 'var(--red)' }}>
                                {files.unavailable}
                            </div>
                        </div>
                        <div>
                            <div className="kpi-label">Lost Replicas</div>
                            <div style={{ fontFamily: 'var(--font-mono)', fontSize: '1.4rem', fontWeight: 700, color: replication.lostReplicas > 0 ? 'var(--red)' : 'var(--text-muted)' }}>
                                {replication.lostReplicas}
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        </div>
    );
}
