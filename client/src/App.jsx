import { useState } from 'react';
import Dashboard from './components/Dashboard';
import FileManager from './components/FileManager';
import ClusterTopology from './components/ClusterTopology';
import OperationsLog from './components/OperationsLog';
import './index.css';

const TABS = [
    { id: 'dashboard', label: '◎ Dashboard' },
    { id: 'files', label: '📁 Files' },
    { id: 'cluster', label: '⬡ Cluster' },
    { id: 'operations', label: '📋 Operations' },
];

export default function App() {
    const [activeTab, setActiveTab] = useState('dashboard');

    return (
        <div className="app">
            <header className="app-header">
                <div className="app-title">
                    <h1>Distributed File Storage</h1>
                    <span className="subtitle">6 nodes • 3 regions • Raft consensus</span>
                </div>
            </header>

            <nav className="tab-nav">
                {TABS.map(tab => (
                    <button key={tab.id}
                        className={`tab-btn ${activeTab === tab.id ? 'active' : ''}`}
                        onClick={() => setActiveTab(tab.id)}>
                        {tab.label}
                    </button>
                ))}
            </nav>

            <main>
                {activeTab === 'dashboard' && <Dashboard />}
                {activeTab === 'files' && <FileManager />}
                {activeTab === 'cluster' && <ClusterTopology />}
                {activeTab === 'operations' && <OperationsLog />}
            </main>
        </div>
    );
}
