"""MySQL 边表持久化知识图谱，替代「算完即弃」的内存 networkx。"""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.models.governance import GraphEdge, GraphNode


class GraphStore:
    def replace_snapshot(
        self,
        db: Session,
        notebook_id: int,
        nodes: list[dict[str, Any]],
        edges: list[dict[str, Any]],
    ) -> dict[str, int]:
        db.query(GraphEdge).filter(GraphEdge.notebook_id == notebook_id).delete()
        db.query(GraphNode).filter(GraphNode.notebook_id == notebook_id).delete()
        for node in nodes:
            db.add(GraphNode(
                notebook_id=notebook_id,
                node_key=str(node["key"]),
                node_type=str(node.get("type") or "unknown"),
                title=node.get("title"),
                properties=node.get("properties") or {},
            ))
        for edge in edges:
            src, dst = str(edge["source"]), str(edge["target"])
            if src > dst:
                src, dst = dst, src
            db.add(GraphEdge(
                notebook_id=notebook_id,
                source_key=src,
                target_key=dst,
                relation=str(edge.get("relation") or "related"),
                weight=float(edge.get("weight") or 1.0),
                properties=edge.get("properties") or {},
            ))
        db.commit()
        return {"nodes": len(nodes), "edges": len(edges)}

    def load_snapshot(self, db: Session, notebook_id: int) -> dict[str, Any]:
        nodes = db.query(GraphNode).filter(GraphNode.notebook_id == notebook_id).all()
        edges = db.query(GraphEdge).filter(GraphEdge.notebook_id == notebook_id).all()
        return {
            "notebook_id": notebook_id,
            "node_count": len(nodes),
            "edge_count": len(edges),
            "nodes": [
                {
                    "key": n.node_key,
                    "type": n.node_type,
                    "title": n.title,
                    "properties": n.properties,
                    "updated_at": n.updated_at,
                }
                for n in nodes
            ],
            "edges": [
                {
                    "source": e.source_key,
                    "target": e.target_key,
                    "relation": e.relation,
                    "weight": e.weight,
                }
                for e in edges
            ],
        }


graph_store = GraphStore()
