"use client";
import { useCallback, useEffect, useState } from "react";
import { useDropzone } from "react-dropzone";
import { Trash2, Upload, FileText, CheckCircle, Clock, XCircle } from "lucide-react";
import { listDocuments, uploadDocument, deleteDocument } from "@/lib/api";

type Doc = {
  id: string;
  filename: string;
  status: "processing" | "completed" | "failed";
  chunk_count: number;
  created_at: string;
  error?: string;
};

const StatusIcon = ({ status }: { status: string }) => {
  if (status === "completed") return <CheckCircle className="text-green-400" size={16} />;
  if (status === "failed") return <XCircle className="text-red-400" size={16} />;
  return <Clock className="text-yellow-400 animate-spin" size={16} />;
};

export default function DocumentsPage() {
  const [docs, setDocs] = useState<Doc[]>([]);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState("");

  const load = async () => {
    try {
      const data = await listDocuments();
      setDocs(data as Doc[]);
    } catch (e: any) {
      setError(e.message);
    }
  };

  useEffect(() => {
    load();
    const interval = setInterval(load, 5000); // poll for status
    return () => clearInterval(interval);
  }, []);

  const onDrop = useCallback(async (files: File[]) => {
    setUploading(true);
    setError("");
    for (const file of files) {
      try {
        await uploadDocument(file);
      } catch (e: any) {
        setError(e.message);
      }
    }
    setUploading(false);
    await load();
  }, []);

  const { getRootProps, getInputProps, isDragActive } = useDropzone({ onDrop });

  const handleDelete = async (id: string) => {
    try {
      await deleteDocument(id);
      setDocs((d) => d.filter((doc) => doc.id !== id));
    } catch (e: any) {
      setError(e.message);
    }
  };

  return (
    <div className="p-6 max-w-4xl mx-auto">
      <h1 className="text-2xl font-bold text-white mb-6">Documents</h1>

      {/* Upload zone */}
      <div
        {...getRootProps()}
        className={`border-2 border-dashed rounded-xl p-10 text-center cursor-pointer transition-colors mb-6 ${
          isDragActive ? "border-brand-500 bg-brand-50/5" : "border-gray-700 hover:border-gray-500"
        }`}
      >
        <input {...getInputProps()} />
        <Upload className="mx-auto mb-3 text-gray-500" size={32} />
        {uploading ? (
          <p className="text-gray-400">Uploading...</p>
        ) : isDragActive ? (
          <p className="text-brand-400">Drop files here</p>
        ) : (
          <p className="text-gray-400">Drag & drop files here, or click to select</p>
        )}
        <p className="text-gray-600 text-sm mt-2">PDF, DOCX, PPTX, images, CSV, TXT and more</p>
      </div>

      {error && <p className="text-red-400 mb-4 text-sm">{error}</p>}

      {/* Document list */}
      <div className="space-y-2">
        {docs.length === 0 && (
          <p className="text-gray-500 text-center py-8">No documents yet. Upload some files to get started.</p>
        )}
        {docs.map((doc) => (
          <div
            key={doc.id}
            className="flex items-center gap-3 p-4 bg-gray-900 rounded-lg border border-gray-800 hover:border-gray-700 transition-colors"
          >
            <FileText className="text-gray-500 shrink-0" size={20} />
            <div className="flex-1 min-w-0">
              <p className="text-white font-medium truncate">{doc.filename}</p>
              <p className="text-gray-500 text-xs mt-0.5">
                {doc.chunk_count} chunks · {new Date(doc.created_at).toLocaleDateString()}
                {doc.error && <span className="text-red-400 ml-2">{doc.error}</span>}
              </p>
            </div>
            <StatusIcon status={doc.status} />
            <button
              onClick={() => handleDelete(doc.id)}
              className="text-gray-600 hover:text-red-400 transition-colors ml-2"
            >
              <Trash2 size={16} />
            </button>
          </div>
        ))}
      </div>
    </div>
  );
}
