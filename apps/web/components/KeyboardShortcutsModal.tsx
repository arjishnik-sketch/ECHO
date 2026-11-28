"use client";

import React from "react";
import { Keyboard, X } from "lucide-react";

interface KeyboardShortcutsModalProps {
  isOpen: boolean;
  onClose: () => void;
}

export const KeyboardShortcutsModal: React.FC<KeyboardShortcutsModalProps> = ({ isOpen, onClose }) => {
  if (!isOpen) return null;

  const shortcuts = [
    { key: "Ctrl + K", desc: "Open global command palette & symbol search" },
    { key: "1", desc: "Jump to Terminal (Main Workstation)" },
    { key: "2", desc: "Jump to Markets" },
    { key: "3", desc: "Jump to Market Scanner" },
    { key: "4", desc: "Jump to Deep Stock Intelligence" },
    { key: "5", desc: "Jump to Prediction Lab" },
    { key: "6", desc: "Jump to Performance & Backtesting" },
    { key: "7", desc: "Jump to Portfolio Intelligence" },
    { key: "8", desc: "Jump to Analogue Explorer" },
    { key: "?", desc: "Show / hide keyboard shortcuts cheatsheet" },
    { key: "ESC", desc: "Close dialogs and palettes" },
  ];

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 backdrop-blur-sm p-4 animate-in fade-in duration-100"
      onClick={onClose}
    >
      <div
        className="w-full max-w-md rounded-xl border border-border bg-[#0a0f1d] p-5 shadow-2xl font-mono text-xs text-slate-300 space-y-4"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between border-b border-border pb-3">
          <div className="flex items-center space-x-2 text-white font-bold">
            <Keyboard className="h-4 w-4 text-primary" />
            <span>Workstation Keyboard Shortcuts</span>
          </div>
          <button onClick={onClose} className="text-slate-500 hover:text-white transition-colors">
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="space-y-2 divide-y divide-[#162032]">
          {shortcuts.map((s, idx) => (
            <div key={idx} className="flex items-center justify-between pt-2">
              <span className="text-slate-400">{s.desc}</span>
              <kbd className="rounded border border-border bg-surface-elevated px-2 py-0.5 text-primary font-bold shadow-sm">
                {s.key}
              </kbd>
            </div>
          ))}
        </div>

        <div className="pt-2 text-center text-[10px] text-slate-500 border-t border-border">
          Press <kbd className="text-slate-300">ESC</kbd> to dismiss this dialog
        </div>
      </div>
    </div>
  );
};
