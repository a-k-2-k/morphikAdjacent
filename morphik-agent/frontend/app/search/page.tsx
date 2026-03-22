"use client";
import { useState } from "react";
import { Search } from "lucide-react";
import { search } from "@/lib/api";

export default function SearchPage() {
  const [query, setQuery] = useState("");
  const [k, setK] = useState(6);
  const [results, setResults] = useState<string>("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const doSearch = async () => {
    if (!query.trim()) return;
    setLoading(true);
    setError("");
    try {
      const data = await search(query, k);
      setResults(data.results);
    } catch (e: any) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  };

  const chunks = results
    ? results.split("\n\n---\n\n").filter(Boolean)
    : [];

  return (
    <div className="p-6 max-w-3xl mx-auto">
      <h1 className="text-2xl font-bold text-white mb-6">Semantic Search</h1>

      <div className="flex gap-3 mb-4">
        <input
          className="flex-1 bg-gray-900 border border-gray-700 rounded-lg px-4 py-2 text-white text-sm focus:outline-none focus:border-brand-500"
          placeholder="Search your documents..."
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && doSearch()}
        />
        <select
          className="bg-gray-900 border border-gray-700 rounded-lg px-3 py-2 text-gray-300 text-sm"
          value={k}
          onChange={(e) => setK(Number(e.target.value))}
        >
          {[3, 6, 10, 20].map((n) => (
            <option key={n} value={n}>Top {n}</option>
          ))}
        </select>
        <button
          onClick={doSearch}
          disabled={loading || !query.trim()}
          className="bg-brand-600 hover:bg-brand-700 disabled:opacity-40 text-white rounded-lg px-4 py-2 transition-colors flex items-center gap-2"
        >
          <Search size={16} />
          {loading ? "Searching..." : "Search"}
        </button>
      </div>

      {error && <p className="text-red-400 text-sm mb-4">{error}</p>}

      <div className="space-y-3">
        {chunks.map((chunk, i) => {
          const [header, ...rest] = chunk.split("\n");
          return (
            <div key={i} className="bg-gray-900 border border-gray-800 rounded-lg p-4">
              <p className="text-brand-400 text-xs font-mono mb-2">{header}</p>
              <p className="text-gray-300 text-sm whitespace-pre-wrap">{rest.join("\n")}</p>
            </div>
          );
        })}
        {!loading && query && chunks.length === 0 && results !== "" && (
          <p className="text-gray-500 text-center py-8">No results found.</p>
        )}
      </div>
    </div>
  );
}
