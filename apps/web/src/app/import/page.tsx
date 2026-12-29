"use client";

import React, { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { FileUp, Lock, Play, ShieldCheck, Upload } from "lucide-react";
import { fetchWorkspaces, runCuratedDemo, uploadSarifRun } from "@/lib/api";
import type { WorkspacesCatalog } from "@/lib/types";
import {
  Button,
  Card,
  ErrorBanner,
  Skeleton,
} from "@/components/ui-primitives";

const MAX_CLIENT_BYTES = 10 * 1024 * 1024;

export default function ImportPage() {
  const router = useRouter();
  const [catalog, setCatalog] = useState<WorkspacesCatalog | null>(null);
  const [workspaceKey, setWorkspaceKey] = useState("benchmarks");
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [dragActive, setDragActive] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [demoSubmitting, setDemoSubmitting] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchWorkspaces()
      .then((res) => {
        setCatalog(res);
        if (res.workspaces.length > 0) {
          setWorkspaceKey(res.workspaces[0].key);
        }
      })
      .catch((err) => {
        setError(err instanceof Error ? err.message : "Failed to load workspaces.");
      });
  }, []);

  const acceptFile = (file: File | null) => {
    setError(null);
    if (!file) {
      setSelectedFile(null);
      return;
    }
    if (file.size > MAX_CLIENT_BYTES) {
      setError("File is larger than the 10 MiB limit.");
      setSelectedFile(null);
      return;
    }
    setSelectedFile(file);
  };

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedFile) {
      setError("Choose a SARIF file first.");
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      const run = await uploadSarifRun(selectedFile, workspaceKey);
      router.push(`/studio?runId=${encodeURIComponent(run.id)}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Upload failed.");
      setSubmitting(false);
    }
  };

  const handleDemo = async (demoId: "semgrep_demo" | "codeql_demo") => {
    setDemoSubmitting(demoId);
    setError(null);
    try {
      const run = await runCuratedDemo(demoId);
      router.push(`/studio?runId=${encodeURIComponent(run.id)}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Demo run failed.");
      setDemoSubmitting(null);
    }
  };

  return (
    <div className="space-y-5 max-w-4xl mx-auto">
      <div>
        <h1 className="text-xl font-semibold tracking-tight">Upload Scan</h1>
        <p className="text-sm text-[#354B60] dark:text-[#B8D0DE]/85 mt-1">
          Upload a SARIF scan file or try one of the sample scans below.
        </p>
      </div>

      {error && <ErrorBanner message={error} />}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <Card className="p-5 space-y-4">
          <div className="flex items-center gap-2">
            <Upload className="h-4 w-4 text-[#7394AC]" />
            <h2 className="text-sm font-semibold">Upload Your File</h2>
          </div>

          <form onSubmit={handleUpload} className="space-y-4">
            <div
              onDragOver={(e) => {
                e.preventDefault();
                setDragActive(true);
              }}
              onDragLeave={() => setDragActive(false)}
              onDrop={(e) => {
                e.preventDefault();
                setDragActive(false);
                acceptFile(e.dataTransfer.files?.[0] ?? null);
              }}
              className={`rounded-xl border-2 border-dashed p-6 text-center transition-colors ${
                dragActive
                  ? "border-[#7394AC] bg-[#7394AC]/10"
                  : "border-[#354B60]/30 dark:border-[#B8D0DE]/25"
              }`}
            >
              <FileUp className="h-7 w-7 mx-auto text-[#7394AC] mb-2" />
              <div className="text-sm font-medium">
                {selectedFile ? selectedFile.name : "Drop a .sarif or .json file here"}
              </div>
              {selectedFile && (
                <div className="text-xs font-mono text-[#7394AC] mt-1">
                  {(selectedFile.size / 1024).toFixed(1)} KiB
                </div>
              )}
              <label className="mt-3 inline-block cursor-pointer">
                <input
                  type="file"
                  accept=".sarif,.json,application/json"
                  className="sr-only"
                  onChange={(e) => acceptFile(e.target.files?.[0] ?? null)}
                />
                <span className="inline-flex items-center rounded-lg border border-[#354B60]/30 dark:border-[#B8D0DE]/25 px-3 py-1.5 text-xs font-medium hover:bg-[#354B60]/10 dark:hover:bg-[#354B60]/40">
                  Choose File
                </span>
              </label>
            </div>

            <div className="space-y-1.5">
              <label
                htmlFor="workspace-select"
                className="text-xs font-medium text-[#354B60] dark:text-[#B8D0DE] flex items-center gap-1.5"
              >
                <Lock className="h-3.5 w-3.5 text-[#7394AC]" />
                <span>Code Folder to Check Against</span>
              </label>
              {catalog ? (
                <select
                  id="workspace-select"
                  value={workspaceKey}
                  onChange={(e) => setWorkspaceKey(e.target.value)}
                  className="w-full rounded-lg border border-[#354B60]/30 dark:border-[#B8D0DE]/25 bg-white dark:bg-[#101820] px-3 py-2 text-sm"
                >
                  {catalog.workspaces.map((ws) => (
                    <option key={ws.key} value={ws.key}>
                      {ws.label}
                    </option>
                  ))}
                </select>
              ) : (
                <Skeleton className="h-9 w-full" />
              )}
            </div>

            <Button type="submit" disabled={submitting || !selectedFile} className="w-full">
              <ShieldCheck className="h-4 w-4" />
              <span>{submitting ? "Checking..." : "Check Scan"}</span>
            </Button>
          </form>
        </Card>

        <Card className="p-5 space-y-4">
          <div className="flex items-center gap-2">
            <Play className="h-4 w-4 text-[#7394AC]" />
            <h2 className="text-sm font-semibold">Try a Sample Scan</h2>
          </div>

          <div className="space-y-3">
            {!catalog ? (
              <>
                <Skeleton className="h-20 w-full" />
                <Skeleton className="h-20 w-full" />
              </>
            ) : (
              catalog.demos.map((demo) => (
                <div
                  key={demo.demo_id}
                  className="rounded-xl border border-[#354B60]/20 dark:border-[#B8D0DE]/20 bg-[#F0F5F7]/60 dark:bg-[#101820]/60 p-4 flex flex-col gap-3"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-medium text-sm">{demo.label}</span>
                    <span className="font-mono text-[11px] rounded-full border border-[#B8D0DE]/30 px-2 py-0.5 text-[#354B60] dark:text-[#B8D0DE]">
                      {demo.tool}
                    </span>
                  </div>
                  <Button
                    variant="secondary"
                    onClick={() => void handleDemo(demo.demo_id)}
                    disabled={demoSubmitting !== null}
                    data-testid={`demo-btn-${demo.demo_id}`}
                    className="w-full text-xs"
                  >
                    <Play className="h-3.5 w-3.5" />
                    <span>
                      {demoSubmitting === demo.demo_id ? "Running..." : "Run Sample"}
                    </span>
                  </Button>
                </div>
              ))
            )}
          </div>
        </Card>
      </div>
    </div>
  );
}
