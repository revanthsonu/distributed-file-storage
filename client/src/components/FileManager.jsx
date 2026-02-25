import { useState, useEffect } from 'react';
import { getFiles, uploadFile, deleteFile, downloadFile, getFileDetail } from '../utils/api';

function formatSize(bytes) {
    if (bytes < 1024) return bytes + ' B';
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
    if (bytes < 1024 * 1024 * 1024) return (bytes / (1024 * 1024)).toFixed(1) + ' MB';
    return (bytes / (1024 * 1024 * 1024)).toFixed(2) + ' GB';
}

export default function FileManager() {
    const [files, setFiles] = useState([]);
    const [selectedFile, setSelectedFile] = useState(null);
    const [fileDetail, setFileDetail] = useState(null);
    const [uploadForm, setUploadForm] = useState({ name: '', size: '', rf: '2' });
    const [loading, setLoading] = useState(true);

    useEffect(() => { loadFiles(); }, []);

    async function loadFiles() {
        const data = await getFiles();
        if (data.files) setFiles(data.files);
        setLoading(false);
    }

    async function handleUpload(e) {
        e.preventDefault();
        if (!uploadForm.name || !uploadForm.size) return;

        const sizeBytes = parseSizeInput(uploadForm.size);
        await uploadFile({
            name: uploadForm.name,
            size: sizeBytes,
            replicationFactor: parseInt(uploadForm.rf)
        });
        setUploadForm({ name: '', size: '', rf: '2' });
        loadFiles();
    }

    function parseSizeInput(input) {
        const num = parseFloat(input);
        const upper = input.toUpperCase();
        if (upper.includes('GB')) return Math.floor(num * 1024 * 1024 * 1024);
        if (upper.includes('MB')) return Math.floor(num * 1024 * 1024);
        if (upper.includes('KB')) return Math.floor(num * 1024);
        return Math.floor(num);
    }

    async function handleDelete(id) {
        await deleteFile(id);
        setSelectedFile(null);
        setFileDetail(null);
        loadFiles();
    }

    async function handleDownload(id) {
        await downloadFile(id);
        loadFiles();
    }

    async function openDetail(id) {
        setSelectedFile(id);
        const data = await getFileDetail(id);
        setFileDetail(data);
    }

    return (
        <div>
            {/* Upload Form */}
            <div className="card" style={{ marginBottom: '20px' }}>
                <div className="card-header">
                    <span className="card-title">↑ Upload File</span>
                </div>
                <form className="upload-form" onSubmit={handleUpload}>
                    <div className="form-group">
                        <label>Filename</label>
                        <input className="form-input" placeholder="e.g. backup-2024.tar.gz"
                            value={uploadForm.name} onChange={e => setUploadForm(p => ({ ...p, name: e.target.value }))} />
                    </div>
                    <div className="form-group">
                        <label>Size</label>
                        <input className="form-input" placeholder="e.g. 50MB"
                            value={uploadForm.size} onChange={e => setUploadForm(p => ({ ...p, size: e.target.value }))} />
                    </div>
                    <div className="form-group">
                        <label>RF</label>
                        <select className="form-input" value={uploadForm.rf}
                            onChange={e => setUploadForm(p => ({ ...p, rf: e.target.value }))}>
                            <option value="1">1</option>
                            <option value="2">2</option>
                            <option value="3">3</option>
                        </select>
                    </div>
                    <button type="submit" className="btn btn-primary">Upload</button>
                </form>
            </div>

            {/* File Table */}
            <div className="card">
                <div className="card-header">
                    <span className="card-title">📁 Stored Files</span>
                    <span className="card-subtitle">{files.length} files</span>
                </div>
                {loading ? <div>Loading...</div> : (
                    <table className="data-table">
                        <thead>
                            <tr>
                                <th>Name</th>
                                <th>Size</th>
                                <th>Chunks</th>
                                <th>RF</th>
                                <th>Availability</th>
                                <th>Status</th>
                                <th>Actions</th>
                            </tr>
                        </thead>
                        <tbody>
                            {files.map(f => (
                                <tr key={f.id}>
                                    <td>
                                        <span className="mono" style={{ cursor: 'pointer', color: 'var(--accent)' }}
                                            onClick={() => openDetail(f.id)}>{f.name}</span>
                                    </td>
                                    <td className="mono">{formatSize(f.size)}</td>
                                    <td className="mono">{f.chunk_count}</td>
                                    <td className="mono">{f.replication_factor}</td>
                                    <td>
                                        <span className="avail-bar">
                                            <span className={`avail-fill ${f.availability < 100 ? (f.availability > 0 ? 'degraded' : 'unavailable') : ''}`}
                                                style={{ width: `${f.availability}%` }} />
                                        </span>
                                        <span className="mono">{f.availability}%</span>
                                    </td>
                                    <td><span className={`status-badge status-${f.status}`}>{f.status}</span></td>
                                    <td>
                                        <div style={{ display: 'flex', gap: '6px' }}>
                                            <button className="btn btn-sm" onClick={() => handleDownload(f.id)}>↓</button>
                                            <button className="btn btn-sm btn-danger" onClick={() => handleDelete(f.id)}>✕</button>
                                        </div>
                                    </td>
                                </tr>
                            ))}
                        </tbody>
                    </table>
                )}
            </div>

            {/* File Detail Modal */}
            {selectedFile && fileDetail && (
                <div className="modal-overlay" onClick={() => { setSelectedFile(null); setFileDetail(null); }}>
                    <div className="modal" onClick={e => e.stopPropagation()}>
                        <div className="modal-header">
                            <div>
                                <h3 style={{ fontFamily: 'var(--font-mono)' }}>{fileDetail.file.name}</h3>
                                <div style={{ fontSize: '0.8rem', color: 'var(--text-muted)', marginTop: '4px' }}>
                                    {formatSize(fileDetail.file.size)} • {fileDetail.file.chunk_count} chunks • RF={fileDetail.file.replication_factor}
                                </div>
                            </div>
                            <button className="modal-close" onClick={() => { setSelectedFile(null); setFileDetail(null); }}>✕ Close</button>
                        </div>

                        {/* Availability */}
                        <div style={{ marginBottom: '20px' }}>
                            <div className="kpi-label">Availability</div>
                            <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
                                <div className="capacity-bar" style={{ flex: 1 }}>
                                    <div className={`capacity-fill ${fileDetail.availability.availability < 50 ? 'critical' : fileDetail.availability.availability < 100 ? 'high' : ''}`}
                                        style={{ width: `${fileDetail.availability.availability}%` }} />
                                </div>
                                <span className="mono">{fileDetail.availability.availability}%</span>
                            </div>
                        </div>

                        {/* Chunk Map */}
                        <div className="kpi-label" style={{ marginBottom: '10px' }}>Chunk → Node Mapping</div>
                        <div className="chunk-grid">
                            {(fileDetail.chunks || []).map(chunk => (
                                <div className="chunk-card" key={chunk.chunkId}>
                                    <div className="chunk-title">Chunk {chunk.chunkIndex} <span style={{ color: 'var(--text-muted)', fontWeight: 400 }}>({formatSize(chunk.size)})</span></div>
                                    {chunk.replicas.map((r, i) => (
                                        <span key={i} className={`replica-tag ${r.replicaStatus}`}>
                                            {r.nodeName} <span className="region-tag">{r.region}</span>
                                        </span>
                                    ))}
                                </div>
                            ))}
                        </div>
                    </div>
                </div>
            )}
        </div>
    );
}
