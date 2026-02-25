import { useState, useEffect } from 'react';
import { getNodes, killNode, restartNode, getRingData, triggerRebalance } from '../utils/api';

const NODE_COLORS = ['#6366f1', '#8b5cf6', '#06b6d4', '#10b981', '#f59e0b', '#ef4444'];
const REGIONS = { 'us-east': '🇺🇸 US-East', 'us-west': '🇺🇸 US-West', 'eu-west': '🇪🇺 EU-West' };

export default function ClusterTopology() {
    const [nodes, setNodes] = useState([]);
    const [ringData, setRingData] = useState(null);
    const [loading, setLoading] = useState(true);

    useEffect(() => { loadData(); }, []);

    async function loadData() {
        const [nodesRes, ringRes] = await Promise.all([getNodes(), getRingData()]);
        if (nodesRes.nodes) setNodes(nodesRes.nodes);
        if (!ringRes.error) setRingData(ringRes);
        setLoading(false);
    }

    async function handleKill(id) {
        await killNode(id);
        loadData();
    }

    async function handleRestart(id) {
        await restartNode(id);
        loadData();
    }

    async function handleRebalance() {
        await triggerRebalance();
        loadData();
    }

    if (loading) return <div className="card" style={{ textAlign: 'center', padding: '60px' }}>Loading cluster...</div>;

    const cx = 250, cy = 250, radius = 190;

    return (
        <div>
            {/* Actions Bar */}
            <div style={{ display: 'flex', justifyContent: 'flex-end', marginBottom: '16px', gap: '10px' }}>
                <button className="btn btn-primary" onClick={handleRebalance}>⟳ Rebalance Cluster</button>
            </div>

            <div className="content-grid">
                {/* Hash Ring Visualization */}
                <div className="card">
                    <div className="card-header">
                        <span className="card-title">◎ Hash Ring</span>
                        <span className="card-subtitle">Consistent Hashing</span>
                    </div>
                    <div className="ring-container">
                        <svg className="ring-svg" viewBox="0 0 500 500">
                            {/* Ring circle */}
                            <circle cx={cx} cy={cy} r={radius} fill="none" stroke="#d1d9e0" strokeWidth="2" />
                            <circle cx={cx} cy={cy} r={radius} fill="none" stroke="#f0f2f5" strokeWidth="30" />

                            {/* Nodes on ring */}
                            {ringData?.ring?.map((item, i) => {
                                const angle = (item.primaryAngle - 90) * (Math.PI / 180);
                                const x = cx + radius * Math.cos(angle);
                                const y = cy + radius * Math.sin(angle);
                                const node = nodes.find(n => n.id === item.nodeId);
                                const isOnline = node?.status === 'online';
                                const color = isOnline ? NODE_COLORS[i % NODE_COLORS.length] : '#6b7280';

                                return (
                                    <g key={item.nodeId}>
                                        {/* Virtual node markers (faded) */}
                                        {item.samplePositions?.slice(1).map((pos, j) => {
                                            const a = (pos.angle - 90) * (Math.PI / 180);
                                            return (
                                                <circle key={j}
                                                    cx={cx + radius * Math.cos(a)} cy={cy + radius * Math.sin(a)}
                                                    r="3" fill={color} opacity="0.2" />
                                            );
                                        })}
                                        {/* Main node */}
                                        <circle cx={x} cy={y} r={isOnline ? 14 : 12} fill={color}
                                            opacity={isOnline ? 1 : 0.4}
                                            stroke={isOnline ? 'white' : 'var(--red)'} strokeWidth={isOnline ? 0 : 2} />
                                        {/* Node label */}
                                        <text x={cx + (radius + 30) * Math.cos(angle)} y={cy + (radius + 30) * Math.sin(angle)}
                                            textAnchor="middle" dominantBaseline="middle"
                                            fill={isOnline ? 'var(--text-primary)' : 'var(--text-muted)'}
                                            fontSize="11" fontFamily="var(--font-mono)" fontWeight="600">
                                            {node?.name?.replace('node-', '') || '?'}
                                        </text>
                                    </g>
                                );
                            })}

                            {/* File positions on ring */}
                            {ringData?.filePositions?.map((f, i) => {
                                const angle = (f.angle - 90) * (Math.PI / 180);
                                const x = cx + (radius - 25) * Math.cos(angle);
                                const y = cy + (radius - 25) * Math.sin(angle);
                                return (
                                    <g key={f.fileId}>
                                        <circle cx={x} cy={y} r="4" fill="var(--cyan)" opacity="0.7" />
                                        <line x1={cx + (radius - 6) * Math.cos(angle)} y1={cy + (radius - 6) * Math.sin(angle)}
                                            x2={x} y2={y} stroke="var(--cyan)" strokeWidth="1" opacity="0.3" />
                                    </g>
                                );
                            })}

                            {/* Center text */}
                            <text x={cx} y={cy - 10} textAnchor="middle" fill="var(--text-primary)"
                                fontSize="14" fontFamily="var(--font-mono)" fontWeight="700">
                                {nodes.filter(n => n.status === 'online').length}/{nodes.length}
                            </text>
                            <text x={cx} y={cy + 10} textAnchor="middle" fill="var(--text-muted)"
                                fontSize="10" fontFamily="var(--font-mono)">
                                NODES ONLINE
                            </text>
                        </svg>
                    </div>
                    <div style={{ textAlign: 'center', fontSize: '0.72rem', color: 'var(--text-muted)' }}>
                        <span style={{ color: 'var(--cyan)', marginRight: '12px' }}>● Files</span>
                        <span>● Nodes (150 virtual nodes each)</span>
                    </div>
                </div>

                {/* Node Cards */}
                <div>
                    <div className="card-title" style={{ marginBottom: '12px' }}>🖥 Storage Nodes</div>
                    <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
                        {nodes.map((node, i) => (
                            <div key={node.id} className={`node-card ${node.status === 'offline' ? 'offline' : ''}`}>
                                <div className="node-header">
                                    <div>
                                        <div className="node-name" style={{ color: NODE_COLORS[i % NODE_COLORS.length] }}>
                                            {node.name}
                                        </div>
                                        <div className="node-meta">
                                            {REGIONS[node.region] || node.region} • {node.host}:{node.port}
                                        </div>
                                    </div>
                                    <div style={{ display: 'flex', gap: '6px', alignItems: 'center' }}>
                                        {node.role === 'leader' && <span className="status-badge status-leader">leader</span>}
                                        <span className={`status-badge status-${node.status}`}>{node.status}</span>
                                    </div>
                                </div>

                                <div className="node-stats">
                                    <div>
                                        <div className="node-stat-label">Replicas</div>
                                        <div className="node-stat-value">{node.active_replicas}</div>
                                    </div>
                                    <div>
                                        <div className="node-stat-label">Files</div>
                                        <div className="node-stat-value">{node.files_stored}</div>
                                    </div>
                                    <div>
                                        <div className="node-stat-label">Used</div>
                                        <div className="node-stat-value">{node.usedGB} GB</div>
                                    </div>
                                </div>

                                <div className="capacity-bar">
                                    <div className={`capacity-fill ${node.capacityPercent > 80 ? 'critical' : node.capacityPercent > 60 ? 'high' : ''}`}
                                        style={{ width: `${node.capacityPercent}%` }} />
                                </div>
                                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                                    <span style={{ fontSize: '0.7rem', color: 'var(--text-muted)', fontFamily: 'var(--font-mono)' }}>
                                        {node.capacityPercent}% of {node.capacityGB} GB
                                    </span>
                                    {node.status === 'online' ? (
                                        <button className="btn btn-sm btn-danger" onClick={() => handleKill(node.id)}>⚡ Kill</button>
                                    ) : (
                                        <button className="btn btn-sm btn-success" onClick={() => handleRestart(node.id)}>↻ Restart</button>
                                    )}
                                </div>
                            </div>
                        ))}
                    </div>
                </div>
            </div>
        </div>
    );
}
