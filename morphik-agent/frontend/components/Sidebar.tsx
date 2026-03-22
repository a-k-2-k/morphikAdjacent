"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { FileText, MessageSquare, Search, GitBranch, Brain } from "lucide-react";

const links = [
  { href: "/documents", icon: FileText, label: "Documents" },
  { href: "/chat", icon: MessageSquare, label: "Chat" },
  { href: "/search", icon: Search, label: "Search" },
  { href: "/graph", icon: GitBranch, label: "Graph" },
];

export function Sidebar() {
  const pathname = usePathname();
  return (
    <aside className="w-56 bg-gray-900 border-r border-gray-800 flex flex-col">
      <div className="p-4 border-b border-gray-800 flex items-center gap-2">
        <Brain className="text-brand-500" size={20} />
        <span className="font-bold text-white">MorphikAgent</span>
      </div>
      <nav className="flex-1 p-3 space-y-1">
        {links.map(({ href, icon: Icon, label }) => (
          <Link
            key={href}
            href={href}
            className={`flex items-center gap-3 px-3 py-2 rounded-lg text-sm transition-colors ${
              pathname.startsWith(href)
                ? "bg-brand-600 text-white"
                : "text-gray-400 hover:text-white hover:bg-gray-800"
            }`}
          >
            <Icon size={16} />
            {label}
          </Link>
        ))}
      </nav>
    </aside>
  );
}
