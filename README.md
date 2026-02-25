# 🗄️ Distributed File Storage System

A production-grade **distributed file storage system** demonstrating consistent hashing, replication, fault tolerance, and Raft-inspired consensus — built as a single deployable application with simulated cluster behavior.

### 🔗 [Live Demo →](https://distributed-file-storage.vercel.app)

![Status](https://img.shields.io/badge/status-live-brightgreen) ![Build](https://img.shields.io/badge/build-passing-brightgreen) ![Nodes](https://img.shields.io/badge/nodes-6%20across%203%20regions-blue)

---

## 🎯 What This Demonstrates

| Distributed Systems Concept | Implementation |
|---|---|
| **Consistent Hashing** | Hash ring with 150 virtual nodes per physical node, MD5-based partitioning |
| **Replication** | Configurable replication factor (1-3), automatic chunk distribution |
| **Fault Tolerance** | Node kill/restart simulation with automatic re-replication |
| **Consensus** | Raft-inspired leader election with term tracking and quorum detection |
| **Data Partitioning** | Files split into 4MB chunks, distributed across nodes via hash ring |
| **Cluster Management** | Real-time health monitoring, manual rebalance, operations logging |

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────┐
│                 React Frontend (Vite)                    │
│  ┌───────────┐ ┌───────────┐ ┌───────────┐ ┌─────────┐ │
│  │ Dashboard │ │   Files   │ │  Cluster  │ │   Ops   │ │
│  │  KPIs &   │ │  Upload & │ │ Hash Ring │ │  Log &  │ │
│  │ Consensus │ │  Browse   │ │  & Nodes  │ │ Filter  │ │
│  └───────────┘ └───────────┘ └───────────┘ └─────────┘ │
└─────────────────────┬───────────────────────────────────┘
                      │ REST API
┌─────────────────────┴───────────────────────────────────┐
│                  Express.js Backend                      │
│  ┌──────────────────────────────────────────────────┐   │
│  │  Consistent Hash Ring (150 vnodes/node)           │   │
│  │  Replication Manager (distribute, failover)       │   │
│  │  Consensus Manager (leader election, quorum)      │   │
│  └───────────────────────┬──────────────────────────┘   │
│  ┌───────────────────────┴──────────────────────────┐   │
│  │  SQLite (WAL mode) — 5 tables, indexed            │   │
│  │  nodes, files, chunks, replicas, operations_log   │   │
│  └──────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────┘
```

---

## 🚀 Quick Start

```bash
# Clone
git clone https://github.com/revanthsonu/distributed-file-storage.git
cd distributed-file-storage

# Backend
cd server
pip install -r requirements.txt
python seed.py    # Seeds 6 nodes, 8 files, 70 chunks, 140 replicas
python app.py     # Starts API on http://localhost:3002

# Frontend (new terminal)
cd client
npm install
npm run dev       # Starts UI on http://localhost:5173
```

Open **http://localhost:5173** in your browser.

---

## 📡 API Reference

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/files` | List all files with availability info |
| `GET` | `/api/files/:id` | File detail with chunk-to-node mapping |
| `POST` | `/api/files/upload` | Upload file (chunks + distributes via hash ring) |
| `DELETE` | `/api/files/:id` | Delete file and all replicas |
| `GET` | `/api/nodes` | All nodes with status and metrics |
| `POST` | `/api/nodes/:id/kill` | Simulate node failure (triggers failover) |
| `POST` | `/api/nodes/:id/restart` | Bring node back online (triggers rebalance) |
| `GET` | `/api/nodes/ring` | Hash ring visualization data |
| `GET` | `/api/cluster/health` | Overall cluster health dashboard |
| `GET` | `/api/cluster/operations` | Operations log with filtering |
| `POST` | `/api/cluster/rebalance` | Trigger manual rebalance |

---

## 🧰 Tech Stack

- **Frontend**: React 18, Vite, vanilla CSS (light GitHub-inspired theme)
- **Backend**: Python, Flask, sqlite3 (WAL mode)
- **Algorithms**: Consistent hashing (MD5), Raft-inspired leader election
- **Design**: Inter (sans-serif), JetBrains Mono (monospace), SVG hash ring visualization

---

## 🎨 Design Decisions

1. **Simulated cluster** — 6 virtual nodes behave like a real distributed system within a single deployable app
2. **Consistent hashing** — 150 virtual nodes per physical node ensures even distribution; binary search for O(log n) lookups
3. **4MB chunk size** — realistic partitioning; large files split across multiple nodes
4. **Automatic re-replication** — killing a node triggers immediate failover with chunk redistribution
5. **Operations log** — every distributed event (upload, failover, election, rebalance) is logged and filterable

---

## 📄 License

MIT
