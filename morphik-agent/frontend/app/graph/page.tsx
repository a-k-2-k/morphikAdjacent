"use client";
import { useEffect, useState, useCallback, useRef } from "react";
import { graphAll, graphQuery } from "@/lib/api";
import { Search } from "lucide-react";

type Triple = { id: string; subject: string; predicate: string; object: string };
type GraphData = { nodes: { id: string; label: string }[]; links: { source: string; target: string; label: string }[] };

function buildGraph(triples: Triple[]): GraphData {
  const nodeSet = new Map<string, { id: string; label: string }>();
  const links: GraphData["links"] = [];

  for (const t of triples) {
    if (!nodeSet.has(t.subject)) nodeSet.set(t.subject, { id: t.subject, label: t.subject });
    if (!nodeSet.has(t.object)) nodeSet.set(t.object, { id: t.object, label: t.object });
    links.push({ source: t.subject, target: t.object, label: t.predicate });
  }
  return { nodes: Array.from(nodeSet.values()), links };
}

export default function GraphPage() {
  const [triples, setTriples] = useState<Triple[]>([]);
  const [graphData, setGraphData] = useState<GraphData>({ nodes: [], links: [] });
  const [entitySearch, setEntitySearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [selected, setSelected] = useState<any>(null);
  const graphRef = useRef<any>(null);
  const [ForceGraph, setForceGraph] = useState<any>(null);

  // Dynamically import react-force-graph-2d (no SSR)
  useEffect(() => {
    import("react-force-graph-2d").then((mod) => setForceGraph(() => mod.default));
  }, []);

  useEffect(() => {
    graphAll()
      .then((data) => {
        setTriples(data.triples);
        setGraphData(buildGraph(data.triples));
      })
      .catch(console.error)
      .finally(() => setLoading(false));
  }, []);

  const doSearch = async () => {
    if (!entitySearch.trim()) {
      const data = await graphAll();
      setTriples(data.triples);
      setGraphData(buildGraph(data.triples));
      return;
    }
    const data = await graphQuery(entitySearch);
    setTriples(data.triples);
    setGraphData(buildGraph(data.triples));
  };

  const handleNodeClick = useCallback((node: any) => {
    const related = triples.filter((t) => t.subject === node.id || t.object === node.id);
    setSelected({ node, triples: related });
  }, [triples]);

  return (
    <div className="flex h-full">
      {/* Graph */}
      <div className="flex-1 relative">
        {/* Search bar */}
        <div className="absolute top-4 left-4 z-10 flex gap-2">
          <input
            className="bg-gray-900 border border-gray-700 rounded-lg px-3 py-1.5 text-white text-sm focus:outline-none focus:border-brand-500 w-56"
            placeholder="Search entity..."
            value={entitySearch}
            onChange={(e) => setEntitySearch(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && doSearch()}
          />
          <button
            onClick={doSearch}
            className="bg-brand-600 hover:bg-brand-700 text-white rounded-lg px-3 py-1.5 text-sm flex items-center gap-1"
          >
            <Search size={14} />
          </button>
        </div>

        {loading && (
          <div className="absolute inset-0 flex items-center justify-center text-gray-500">
            Loading graph...
          </div>
        )}

        {!loading && graphData.nodes.length === 0 && (
          <div className="absolute inset-0 flex items-center justify-center text-gray-500">
            No graph data yet. Ingest some documents first.
          </div>
        )}

        {ForceGraph && graphData.nodes.length > 0 && (
          <ForceGraph
            ref={graphRef}
            graphData={graphData}
            nodeLabel="label"
            linkLabel="label"
            nodeColor={() => "#6366f1"}
            linkColor={() => "#374151"}
            nodeRelSize={6}
            linkDirectionalArrowLength={4}
            linkDirectionalArrowRelPos={1}
            onNodeClick={handleNodeClick}
            backgroundColor="#030712"
          />
        )}
      </div>

      {/* Detail panel */}
      {selected && (
        <div className="w-80 bg-gray-900 border-l border-gray-800 p-4 overflow-y-auto">
          <div className="flex justify-between items-center mb-4">
            <h2 className="font-semibold text-white truncate">{selected.node.id}</h2>
            <button onClick={() => setSelected(null)} className="text-gray-500 hover:text-white text-sm">✕</button>
          </div>
          <p className="text-gray-400 text-xs mb-3">{selected.triples.length} relationships</p>
          <div className="space-y-2">
            {selected.triples.map((t: Triple) => (
              <div key={t.id} className="bg-gray-800 rounded-lg p-3 text-xs">
                <span className="text-brand-400">{t.subject}</span>
                <span className="text-gray-500 mx-2">—[{t.predicate}]→</span>
                <span className="text-green-400">{t.object}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
