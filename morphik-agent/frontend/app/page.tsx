import Link from "next/link";

export default function Home() {
  return (
    <div className="flex flex-col items-center justify-center h-full gap-6 p-8">
      <div className="text-center">
        <h1 className="text-4xl font-bold text-white mb-2">MorphikAgent</h1>
        <p className="text-gray-400 text-lg">Agentic RAG with multimodal document understanding</p>
      </div>
      <div className="grid grid-cols-2 gap-4 mt-4">
        {[
          { href: "/documents", label: "Documents", desc: "Upload and manage files" },
          { href: "/chat", label: "Chat", desc: "Query your knowledge base" },
          { href: "/search", label: "Search", desc: "Semantic search" },
          { href: "/graph", label: "Graph", desc: "Knowledge graph explorer" },
        ].map((item) => (
          <Link
            key={item.href}
            href={item.href}
            className="p-6 rounded-xl border border-gray-800 hover:border-brand-500 bg-gray-900 hover:bg-gray-800 transition-all"
          >
            <div className="font-semibold text-white text-lg">{item.label}</div>
            <div className="text-gray-400 text-sm mt-1">{item.desc}</div>
          </Link>
        ))}
      </div>
    </div>
  );
}
