"""
Consistent Hash Ring implementation for distributed file storage.
Uses virtual nodes for even distribution across physical nodes.
"""

import hashlib
from bisect import bisect_left


class ConsistentHashRing:
    def __init__(self, virtual_nodes_per_node=150):
        self.virtual_nodes_per_node = virtual_nodes_per_node
        self.ring = {}                # hash -> node_id
        self.sorted_keys = []         # sorted hash positions
        self.node_positions = {}      # node_id -> [hash positions]

    def _hash(self, key: str) -> int:
        """Hash a key to a position on the ring (0 - 2^32)."""
        md5 = hashlib.md5(key.encode()).hexdigest()
        return int(md5[:8], 16)

    def add_node(self, node_id):
        """Add a node to the ring with virtual nodes."""
        positions = []
        for i in range(self.virtual_nodes_per_node):
            virtual_key = f"{node_id}:vnode:{i}"
            h = self._hash(virtual_key)
            self.ring[h] = node_id
            positions.append(h)
        self.node_positions[node_id] = positions
        self._rebuild_sorted_keys()

    def remove_node(self, node_id):
        """Remove a node from the ring."""
        for pos in self.node_positions.get(node_id, []):
            self.ring.pop(pos, None)
        self.node_positions.pop(node_id, None)
        self._rebuild_sorted_keys()

    def get_node(self, key: str):
        """Get the primary node for a given key."""
        if not self.sorted_keys:
            return None
        h = self._hash(key)
        idx = bisect_left(self.sorted_keys, h)
        if idx >= len(self.sorted_keys):
            idx = 0
        return self.ring[self.sorted_keys[idx]]

    def get_replica_nodes(self, key: str, count: int):
        """Get N distinct nodes for replication (walk clockwise around ring)."""
        if not self.sorted_keys:
            return []

        unique_nodes = []
        seen = set()
        h = self._hash(key)
        idx = bisect_left(self.sorted_keys, h)

        for i in range(len(self.sorted_keys)):
            if len(unique_nodes) >= count:
                break
            pos = (idx + i) % len(self.sorted_keys)
            node_id = self.ring[self.sorted_keys[pos]]
            if node_id not in seen:
                seen.add(node_id)
                unique_nodes.append(node_id)

        return unique_nodes

    def get_ring_visualization(self):
        """Get ring visualization data — positions of physical nodes."""
        MAX_RING = 2 ** 32
        result = []

        for node_id, positions in self.node_positions.items():
            sample_positions = [
                {
                    "position": p,
                    "angle": (p / MAX_RING) * 360,
                    "normalized": p / MAX_RING
                }
                for p in positions[:3]
            ]
            result.append({
                "nodeId": node_id,
                "virtualNodeCount": len(positions),
                "samplePositions": sample_positions,
                "primaryAngle": sample_positions[0]["angle"] if sample_positions else 0
            })

        return sorted(result, key=lambda x: x["primaryAngle"])

    def get_key_position(self, key: str):
        """Get the hash position for a file key (for visualization)."""
        MAX_RING = 2 ** 32
        h = self._hash(key)
        return {
            "hash": h,
            "angle": (h / MAX_RING) * 360,
            "normalized": h / MAX_RING
        }

    def _rebuild_sorted_keys(self):
        """Rebuild sorted keys array after ring changes."""
        self.sorted_keys = sorted(self.ring.keys())
