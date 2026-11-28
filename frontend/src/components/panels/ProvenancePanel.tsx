import React from "react";
import { Download, FileCheck2, Lock, ShieldAlert, ShieldCheck } from "lucide-react";
import { api } from "../../api/client";
import { useAppStore } from "../../store/useAppStore";

export const ProvenancePanel: React.FC = () => {
  const { activeRun, ledger, ledgerVerify, refreshLedger, showToast } = useAppStore();

  const handleVerify = async () => {
    await refreshLedger();
    const latest = await api.verifyLedger();
    showToast(latest.detail, latest.valid ? "success" : "error");
  };

  return (
    <div className="space-y-3.5 text-xs">
      {/* Integrity Verification Card */}
      <div className="rounded-2xl bg-slate-950/80 border border-slate-800 p-3 space-y-2">
        <div className="flex items-center justify-between">
          <span className="font-semibold text-white flex items-center gap-1.5">
            <Lock className="w-4 h-4 text-teal-400" /> Hash-Chained Provenance Ledger
          </span>
          {ledgerVerify?.valid ? (
            <span className="inline-flex items-center gap-1 rounded-full bg-emerald-500/20 border border-emerald-500/40 px-2 py-0.5 text-[10px] font-mono text-emerald-300">
              <ShieldCheck className="w-3 h-3" /> VERIFIED
            </span>
          ) : (
            <span className="inline-flex items-center gap-1 rounded-full bg-rose-500/20 border border-rose-500/40 px-2 py-0.5 text-[10px] font-mono text-rose-300">
              <ShieldAlert className="w-3 h-3" /> BROKEN
            </span>
          )}
        </div>

        <div className="text-[11px] font-mono text-slate-400 break-all">
          Head SHA-256: <span className="text-slate-200">{ledgerVerify?.head_hash?.slice(0, 32) ?? "—"}...</span>
        </div>
        <div className="text-[11px] text-slate-300">{ledgerVerify?.detail}</div>

        <button
          onClick={handleVerify}
          className="w-full rounded-xl bg-teal-500/20 hover:bg-teal-500/35 border border-teal-500/40 py-2 text-teal-200 font-semibold flex items-center justify-center gap-2"
        >
          <FileCheck2 className="w-4 h-4" /> Verify Cryptographic Chain Integrity
        </button>
      </div>

      {/* Exports Center */}
      {activeRun && (
        <div className="rounded-2xl bg-slate-950/75 border border-slate-800 p-3">
          <div className="font-semibold text-slate-100 mb-2 flex items-center gap-1.5">
            <Download className="w-4 h-4 text-sky-400" /> Export Run With Provenance &amp; Status
          </div>
          <div className="grid grid-cols-2 gap-2">
            {[
              { fmt: "geojson", label: "GeoJSON" },
              { fmt: "shapefile", label: "Shapefile (.zip)" },
              { fmt: "csv", label: "CSV Table" },
              { fmt: "pdf", label: "Executive PDF" },
            ].map((ex) => (
              <a
                key={ex.fmt}
                href={`/api/exports/${activeRun.id}/${ex.fmt}`}
                target="_blank"
                rel="noreferrer"
                className="rounded-xl bg-slate-900 hover:bg-slate-800 border border-slate-700 py-2 text-center font-medium text-slate-200 transition"
              >
                {ex.label}
              </a>
            ))}
          </div>
        </div>
      )}

      {/* Chronological Hash-Chained Events */}
      <div className="space-y-1.5">
        <div className="text-[11px] font-semibold text-slate-300">Audit Events ({ledger.length})</div>
        <div className="space-y-1.5 max-h-64 overflow-y-auto pr-1">
          {ledger.slice(0, 25).map((entry) => (
            <div key={entry.entry_id} className="rounded-xl bg-slate-950/65 border border-slate-800 p-2.5">
              <div className="flex items-center justify-between font-mono text-[10px]">
                <span className="text-teal-300 font-bold">
                  #{entry.seq_index} • {entry.action}
                </span>
                <span className="text-slate-500">{entry.actor_role}</span>
              </div>
              <div className="text-[11px] text-slate-200 mt-0.5">{entry.actor_name}</div>
              {entry.notes && <div className="text-[10px] text-slate-400 mt-0.5">{entry.notes}</div>}
              <div className="text-[9px] font-mono text-slate-500 mt-1 truncate">
                hash: {entry.entry_hash}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
