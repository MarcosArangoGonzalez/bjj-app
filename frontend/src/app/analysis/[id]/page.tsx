"use client";

import React, { use, useEffect, useState, useCallback, useRef, useMemo } from "react";
import { useRouter } from "next/navigation";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { useAuthStore } from "@/store/authStore";
import { getPublication, startAnalysis, deletePublication, getCombatStory, getAnnotations, updatePublication, publishPublication, getMyPublications } from "@/lib/publicationService";
import type { PublicationDto, CombatBlock, AnnotationDto, PracticeType } from "@/lib/types";
import { buildPublicationTags, normalizeTag, splitMetadataTags } from "@/lib/tagTaxonomy";
import { extractYouTubeVideoId } from "@/lib/videoSources";

// ── Helpers ────────────────────────────────────────────────────────────────

function fmtTime(s: number): string {
  const m = Math.floor(s / 60);
  const sec = Math.floor(s % 60);
  return `${m}:${sec.toString().padStart(2, "0")}`;
}

const CLASS_LABELS: Record<string, string> = {
  armbar:            "Armbar",
  rear_naked_choke:  "Rear Naked Choke",
  triangle:          "Triangle Choke",
  kimura:            "Kimura",
  guillotine:        "Guillotine",
  heel_hook:         "Heel Hook",
  straight_foot_lock:"Straight Foot Lock",
  ankle_lock:        "Ankle Lock",
  leg_lock:          "Leg Lock",
  omoplata:          "Omoplata",
  guard_bottom:      "Guard (Bottom)",
  guard_top:         "Guard (Top)",
  side_control_bottom: "Side Control (Bottom)",
  side_control_top:  "Side Control (Top)",
  mount_bottom:      "Mount (Bottom)",
  mount_top:         "Mount (Top)",
  back_control:      "Back Control",
  standing:          "Standing",
  takedown:          "Takedown",
};

const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8080";
const PRACTICE_TYPE_OPTIONS: PracticeType[] = ["gi", "nogi"];
const SUBMISSION_TAGS = new Set([
  "armbar",
  "kimura",
  "triangle",
  "triangle_choke",
  "rear_naked_choke",
  "guillotine",
  "guillotine_choke",
  "heel_hook",
  "straight_foot_lock",
  "ankle_lock",
  "straight_ankle_lock",
  "leg_lock",
  "toe_hold",
  "americana",
  "omoplata",
  "kneebar",
  "inside_heel_hook",
  "outside_heel_hook",
]);
const CHOKE_TAGS = new Set([
  "choke",
  "strangle",
  "triangle",
  "triangle_choke",
  "rear_naked_choke",
  "rnc",
  "guillotine",
  "guillotine_choke",
  "brabo_lapel_choke",
  "lapel_triangle_choke",
  "cross_collar_choke",
  "baseball_bat_choke",
  "bow_and_arrow",
  "bow_and_arrow_choke",
  "bow_arrow",
  "bow_arrow_choke",
  "clock_choke",
  "loop_choke",
  "ezekiel",
]);
const LEG_LOCK_TAGS = new Set([
  "leg_lock",
  "heel_hook",
  "inside_heel_hook",
  "outside_heel_hook",
  "straight_foot_lock",
  "ankle_lock",
  "straight_ankle_lock",
  "toe_hold",
  "kneebar",
]);
const JOINT_LOCK_TAGS = new Set([
  "armbar",
  "kimura",
  "americana",
  "omoplata",
  "shoulder_lock",
  "wrist_lock",
]);
const TRANSITION_TAGS = new Set([
  "pass",
  "guard_pass",
  "back_take",
  "crab_ride",
  "back_take_crab_ride",
  "berimbolo",
  "back_take_berimbolo",
  "back_take_berimbolo_gi",
  "sweep",
  "reversal",
  "takedown",
  "transition",
  "entry",
  "escape",
  "roll",
  "triangle_choke_setup",
]);
const PASS_TAGS = new Set(["pass", "guard_pass", "knee_cut", "toreando", "leg_drag", "stack_pass", "body_lock_pass"]);
const SWEEP_TAGS = new Set(["sweep", "reversal", "tripod_sweep", "scissor_sweep", "lasso_sweep"]);
const ESCAPE_TAGS = new Set(["escape", "defense", "grip_break", "unwrap", "clear"]);
const THROW_TAGS = new Set([
  "throw",
  "harai_goshi",
  "osoto_gari",
  "ouchi_gari",
  "uchi_mata",
  "sumi_gaeshi",
  "tomoe_nage",
]);
const FEINT_TAGS = new Set([
  "fake",
  "feint",
  "fake_high_crotch",
  "fake_high_crotch_to_single_leg",
  "high_crotch_fake",
  "single_leg_fake",
]);
const TAKEDOWN_TAGS = new Set([
  "takedown",
  "single_leg",
  "double_leg",
  "sweep_single_leg",
  "sweep_single",
  "sweep_single_takedown",
  "ankle_pick",
  "knee_pick",
  "snap_down",
  "collar_drag",
  "inside_trip",
  "outside_trip",
  "body_lock_takedown",
]);
const GUARD_PULL_TAGS = new Set(["guard_pull", "pull_guard"]);
const POSITION_TAGS = new Set([
  "mount",
  "side_control",
  "back_control",
  "5050_guard",
  "closed_guard",
  "open_guard",
  "half_guard",
  "leg_entanglement",
  "ashi_garami",
  "single_leg_x",
  "single_leg_x_guard",
  "standing",
]);
const GRIP_TAGS = new Set([
  "arm_drag",
  "collar_tie",
  "control_collar_tie",
  "collar_grip",
  "sleeve_grip",
  "pant_grip",
  "lapel_grip",
  "underhook",
  "overhook",
  "wrist_control",
  "gift_wrap",
]);

function normalizeTechniqueTag(value?: string): string | null {
  const normalized = normalizeTag(value ?? "");
  if (!normalized || normalized === "gi" || normalized === "nogi") {
    return null;
  }
  return normalized;
}

function inferTagsFromStory(story: CombatBlock[]): string[] {
  const inferred: string[] = [];

  const pushTag = (value?: string) => {
    const normalized = normalizeTechniqueTag(value);
    if (normalized && !inferred.includes(normalized)) {
      inferred.push(normalized);
    }
  };

  for (const block of story) {
    pushTag(block.technique);
    pushTag(block.label);
    pushTag(block.category);
    if (block.status) {
      pushTag(block.status);
    }
  }

  return inferred.filter(tag => !["position", "submission", "transition", "completed", "secured", "attempted"].includes(tag));
}

function formatTimestamp(seconds?: number): string {
  if (seconds == null) {
    return "";
  }
  const mins = Math.floor(seconds / 60);
  const secs = Math.floor(seconds % 60);
  return `${mins}:${secs.toString().padStart(2, "0")}`;
}

function buildDescriptionFromStory(story: CombatBlock[]): string {
  const blocks = story.filter(block => (block.description && block.description.trim()) || (block.label && block.label.trim()));
  if (!blocks.length) {
    return "";
  }

  return blocks.slice(0, 6).map((block, index) => {
    const category = (block.category ?? "Phase").toLowerCase();
    const label = block.label || block.technique || "Sequence";
    const status = block.status ? ` (${block.status.toLowerCase()})` : "";
    const time = formatTimestamp(block.start_timestamp ?? block.start);
    const detail = block.description?.trim();
    const visuals = block.visuals && block.visuals.length > 0
      ? ` Visual cues: ${block.visuals.join(", ")}.`
      : "";
    const lead = index === 0
      ? `At ${time || "the start"}, the ${category} is ${label}${status}.`
      : `At ${time || "the next phase"}, the sequence moves into ${label}${status}.`;

    if (!detail) {
      return `${lead}${visuals}`.trim();
    }

    return `${lead} ${detail}${visuals}`.trim();
  }).join(" ");
}

function inferPrimaryTechnique(story: CombatBlock[], fallback?: string): string {
  const ranked = story
    .filter(block => block.category === "SUBMISSION" || block.category === "TRANSITION")
    .sort((a, b) => (b.confidence ?? 0) - (a.confidence ?? 0));
  return ranked[0]?.technique ?? ranked[0]?.label ?? fallback ?? "";
}

function inferPrimaryPosition(story: CombatBlock[]): string {
  const ranked = story
    .filter(block => block.category === "POSITION")
    .sort((a, b) => (b.confidence ?? 0) - (a.confidence ?? 0));
  return ranked[0]?.technique ?? ranked[0]?.label ?? "";
}

function shouldAutofillDescription(description: string): boolean {
  const value = description.trim();
  if (!value) {
    return true;
  }
  if (value === "BJJ training session" || value === "Training Session") {
    return true;
  }
  return /^(POSITION|TRANSITION|SUBMISSION)\s*:/.test(value);
}

function labelToCategory(label?: string): string {
  const normalized = normalizeTag(label ?? "");
  if (POSITION_TAGS.has(normalized)) {
    return "POSITION";
  }
  if (FEINT_TAGS.has(normalized) || /(^|_)(fake|feint|bait|fakeout)(_|$)/.test(normalized)) {
    return "FEINT";
  }
  if (TAKEDOWN_TAGS.has(normalized) || /(^|_)(single_leg|double_leg|ankle_pick|knee_pick|snap_down|collar_drag|inside_trip|outside_trip|body_lock_takedown)(_|$)/.test(normalized)) {
    return "TAKEDOWN";
  }
  if (SWEEP_TAGS.has(normalized) || normalized.includes("sweep")) {
    return "SWEEP";
  }
  if (GRIP_TAGS.has(normalized)) {
    return "GRIP";
  }
  if (CHOKE_TAGS.has(normalized)) {
    return "CHOKE";
  }
  if (LEG_LOCK_TAGS.has(normalized)) {
    return "LEG_LOCK";
  }
  if (JOINT_LOCK_TAGS.has(normalized)) {
    return "JOINT_LOCK";
  }
  if (SUBMISSION_TAGS.has(normalized)) return "SUBMISSION";
  if (PASS_TAGS.has(normalized)) return "PASS";
  if (SWEEP_TAGS.has(normalized)) return "SWEEP";
  if (ESCAPE_TAGS.has(normalized)) return "ESCAPE";
  if (THROW_TAGS.has(normalized)) return "THROW";
  if (GUARD_PULL_TAGS.has(normalized)) return "GUARD_PULL";
  if (TRANSITION_TAGS.has(normalized)) {
    return "TRANSITION";
  }
  const lowered = normalized.toLowerCase();
  if (/(grip|tie|arm_drag|underhook|overhook|wrist_control|gift_wrap)/.test(lowered)) {
    return "GRIP";
  }
  if (/(single_leg_x|single_leg_x_guard)/.test(lowered)) return "POSITION";
  if (/sweep/.test(lowered)) return "SWEEP";
  if (/(choke|strangle|triangle|guillotine|rnc|rear_naked|bow_and_arrow|bow_arrow)/.test(lowered)) return "CHOKE";
  if (/(leg_lock|heel_hook|ankle_lock|foot_lock|toe_hold|kneebar)/.test(lowered)) return "LEG_LOCK";
  if (/(armbar|kimura|americana|omoplata|shoulder_lock|wrist_lock)/.test(lowered)) return "JOINT_LOCK";
  if (/(harai_goshi|osoto_gari|ouchi_gari|uchi_mata|sumi_gaeshi|tomoe_nage|throw)/.test(lowered)) return "THROW";
  if (/(fake|feint|bait|fakeout)/.test(lowered)) return "FEINT";
  if (/(single_leg|double_leg|ankle_pick|knee_pick|snap_down|collar_drag|inside_trip|outside_trip|body_lock_takedown)/.test(lowered)) return "TAKEDOWN";
  if (/(guard_pull|pull_guard)/.test(lowered)) return "GUARD_PULL";
  if (/(pass|knee_cut|toreando|leg_drag|stack|body_lock)/.test(lowered)) return "PASS";
  if (/(sweep|reversal|tripod|scissor)/.test(lowered)) return "SWEEP";
  if (/(escape|defense|grip_break|unwrap|clear)/.test(lowered)) return "ESCAPE";
  if (/(pass|sweep|reversal|takedown|transition|entry|escape|roll|setup|back_take|crab_ride|berimbolo)/.test(lowered)) {
    return "TRANSITION";
  }
  return "POSITION";
}

const VERDICT_CATEGORY_ORDER = [
  "GRIP",
  "POSITION",
  "TRANSITION",
  "PASS",
  "SWEEP",
  "FEINT",
  "THROW",
  "TAKEDOWN",
  "GUARD_PULL",
  "ESCAPE",
  "CHOKE",
  "JOINT_LOCK",
  "LEG_LOCK",
  "SUBMISSION",
];

const ATTACK_CATEGORIES = new Set(["SUBMISSION", "CHOKE", "JOINT_LOCK", "LEG_LOCK"]);

function humanizeTechnique(label?: string): string {
  return (label ?? "").replace(/_/g, " ").replace(/\b\w/g, c => c.toUpperCase());
}

function annotationsToBlocks(annotations: AnnotationDto[]): CombatBlock[] {
  return annotations.map((annotation) => ({
    label: humanizeTechnique(annotation.detectedClass),
    technique: annotation.detectedClass,
    category: labelToCategory(annotation.detectedClass),
    status: labelToCategory(annotation.detectedClass) === "TRANSITION"
      ? "Completed"
      : labelToCategory(annotation.detectedClass) === "SUBMISSION"
        ? ((annotation.confidence ?? 0) >= 0.85 ? "Secured" : "Attempted")
        : "Secured",
    description: annotation.feedback,
    start_timestamp: annotation.timestampSeconds,
    duration: 1,
    confidence: annotation.confidence != null ? Math.round(annotation.confidence * 100) : undefined,
  }));
}

function buildVerdictBlocksFromAnnotations(annotations: AnnotationDto[]): CombatBlock[] {
  const bestByCategory = new Map<string, CombatBlock>();
  for (const block of annotationsToBlocks(annotations)) {
    const category = (block.category ?? "POSITION").toUpperCase();
    const current = bestByCategory.get(category);
    const currentConfidence = current?.confidence ?? 0;
    const nextConfidence = block.confidence ?? 0;
    if (!current || nextConfidence > currentConfidence) {
      bestByCategory.set(category, block);
    }
  }
  return ["POSITION", "SUBMISSION", "TRANSITION"]
    .map((category) => bestByCategory.get(category))
    .filter((block): block is CombatBlock => Boolean(block));
}

function buildVerdictBlocksFromStory(story: CombatBlock[]): CombatBlock[] {
  const bestByCategory = new Map<string, CombatBlock>();
  for (const block of story) {
    const category = (block.category ?? "POSITION").toUpperCase();
    const current = bestByCategory.get(category);
    const currentScore = (current?.confidence ?? 0) * 100 + (current?.duration ?? 0);
    const nextScore = (block.confidence ?? 0) * 100 + (block.duration ?? 0);
    if (!current || nextScore >= currentScore) {
      bestByCategory.set(category, block);
    }
  }
  return ["POSITION", "SUBMISSION", "TRANSITION"]
    .map((category) => bestByCategory.get(category))
    .filter((block): block is CombatBlock => Boolean(block));
}

function makeVerdictBlock(category: string, technique: string): CombatBlock {
  return {
    category,
    technique,
    label: technique,
    status: category === "POSITION" ? "Secured" : ATTACK_CATEGORIES.has(category) ? "Attempted" : "Identified",
    description: "",
    duration: 1,
  };
}

function buildCanonicalVerdictBlocks(pub: PublicationDto): CombatBlock[] {
  const tags = new Set((pub.tags ?? []).map(normalizeTag).filter(Boolean));
  const primaryTechnique = normalizeTag(pub.primaryTechnique ?? pub.treeId ?? "");
  const treeType = normalizeTag(pub.treeType ?? "");
  const treeSubtype = normalizeTag(pub.treeSubtype ?? "");
  const blocks: CombatBlock[] = [];
  const add = (category: string, technique?: string | null) => {
    const normalized = normalizeTechniqueTag(technique ?? "");
    if (!normalized || blocks.some(block => block.category === category && block.technique === normalized)) {
      return;
    }
    blocks.push(makeVerdictBlock(category, normalized));
  };

  if (tags.has("arm_drag") || normalizeTag(pub.primaryTechnique ?? "").includes("arm_drag")) {
    add("GRIP", "arm_drag");
  }
  if (tags.has("back_take") || normalizeTag(pub.primaryTechnique ?? "").startsWith("back_take")) {
    add("TRANSITION", "back_take");
  } else {
    const canonicalCategory = labelToCategory([primaryTechnique, treeType, treeSubtype].filter(Boolean).join("_"));
    add(canonicalCategory, pub.primaryTechnique);
  }
  if (tags.has("back_control") || normalizeTag(pub.primaryPosition ?? "") === "back_control") {
    add("POSITION", "back_control");
  } else {
    add(labelToCategory(pub.primaryPosition), pub.primaryPosition);
  }

  return VERDICT_CATEGORY_ORDER
    .map(category => blocks.find(block => block.category === category))
    .filter((block): block is CombatBlock => Boolean(block));
}

// ── Block color map ───────────────────────────────────────────────────────────
const BLOCK_COLORS: Record<string, string> = {
  side_control: "#2563eb", mount: "#1d4ed8", back: "#1e40af",
  closed_guard: "#3b82f6", open_guard: "#60a5fa", half_guard: "#3b82f6",
  kimura: "#dc2626", armbar: "#b91c1c", rear_naked_choke: "#dc2626",
  triangle_choke: "#ef4444", heel_hook: "#991b1b", americana: "#dc2626",
  "guard pass": "#ea580c", takedown: "#d97706", sweep: "#f59e0b",
  "half guard sweep": "#f59e0b", "guard pass torreando": "#ea580c",
  scramble: "#6b7280",
};
function blockColor(label: string): string {
  const key = label.toLowerCase();
  for (const k of Object.keys(BLOCK_COLORS)) {
    if (key.includes(k)) return BLOCK_COLORS[k];
  }
  return "#4b5563";
}

// ── Analysis Verdict — unique techniques per category (the "correct" analysis) ──
function AnalysisVerdict({ story }: { story: CombatBlock[] }) {
  if (!story.length) return null;

  const rows = buildVerdictBlocksFromStory(story);

  if (!rows.length) return null;

  return (
    <div style={{ marginBottom: "1rem", background: "#1b1b1d", borderRadius: 4, padding: "1.25rem 1.5rem", border: "1px solid rgba(61,73,67,0.18)" }}>
      <h4 style={{ fontSize: "0.5625rem", fontFamily: "'Manrope', sans-serif", fontWeight: 800, textTransform: "uppercase", letterSpacing: "0.18em", color: "#87948c", marginBottom: "1.1rem" }}>
        Analysis Verdict
      </h4>
      <div style={{ display: "flex", flexDirection: "column", gap: "0.85rem" }}>
        {rows.map((block) => {
          const cat = (block.category ?? "POSITION").toUpperCase();
          const colors = CATEGORY_COLORS[cat] ?? { bg: "rgba(71,70,76,0.3)", text: "#9ca3af", border: "rgba(71,70,76,0.5)" };
          const label = block.label || block.technique || "";
          return (
            <div key={cat} style={{ display: "flex", alignItems: "baseline", gap: "0.9rem", flexWrap: "wrap" }}>
              <span style={{
                display: "inline-flex", alignItems: "center",
                padding: "0.2rem 0.6rem", borderRadius: 2,
                background: colors.bg, border: `1px solid ${colors.border}`,
                color: colors.text, fontSize: "0.5rem",
                fontFamily: "'Manrope', sans-serif", fontWeight: 800,
                textTransform: "uppercase", letterSpacing: "0.12em",
                flexShrink: 0, minWidth: 90, justifyContent: "center",
              }}>
                {cat}
              </span>
              <span style={{
                fontFamily: "'Space Grotesk', sans-serif", fontWeight: 700,
                fontSize: "0.875rem", color: "#e5e1e4",
              }}>
                {label}
              </span>
            </div>
          );
        })}
      </div>
    </div>
  );
}

// ── PDF-style summary (detailed, all blocks) ──────────────────────────────
function PDFSummary({ story }: { story: CombatBlock[] }) {
  if (!story.length) return null;

  const cc = (cat?: string) =>
    CATEGORY_COLORS[(cat ?? "").toUpperCase()] ?? { bg: "rgba(71,70,76,0.3)", text: "#9ca3af", border: "rgba(71,70,76,0.5)" };

  return (
    <div style={{ marginBottom: "1.5rem", background: "#1b1b1d", borderRadius: 4, padding: "1.25rem 1.5rem", border: "1px solid rgba(61,73,67,0.12)" }}>
      <h4 style={{ fontSize: "0.5625rem", fontFamily: "'Manrope', sans-serif", fontWeight: 800, textTransform: "uppercase", letterSpacing: "0.18em", color: "#87948c", marginBottom: "1rem" }}>
        Detected Frames
      </h4>
      <div style={{ display: "flex", flexDirection: "column", gap: "0.65rem" }}>
        {story.map((block, i) => {
          const colors = cc(block.category);
          const start = block.start ?? block.start_timestamp ?? 0;
          const conf = block.confidence ?? (block.peak_confidence != null ? Math.round(block.peak_confidence * 100) : null);
          const cat = (block.category ?? "BLOCK").toUpperCase();
          const label = block.label || block.technique || "";
          const status = block.status ?? "";

          return (
            <div key={i} style={{ display: "flex", gap: "0.6rem", alignItems: "baseline", flexWrap: "wrap" }}>
              {/* CATEGORY: Label (Status) */}
              <span style={{ fontFamily: "'Manrope', sans-serif", fontWeight: 800, fontSize: "0.75rem", color: colors.text, flexShrink: 0 }}>
                {cat}:
              </span>
              <span style={{ fontFamily: "'Space Grotesk', sans-serif", fontWeight: 700, fontSize: "0.8125rem", color: "#e5e1e4", flexShrink: 0 }}>
                {label}
              </span>
              {status && (
                <span style={{ fontFamily: "'Manrope', sans-serif", fontSize: "0.75rem", color: "#87948c", flexShrink: 0 }}>
                  ({status}):
                </span>
              )}
              {/* Description */}
              {block.description ? (
                <span style={{ fontFamily: "'Manrope', sans-serif", fontSize: "0.75rem", color: "#bccac1", flex: 1 }}>
                  {block.description}
                  {block.visuals && block.visuals.length > 0 && (
                    <span style={{ color: "#68dbae" }}>
                      {" "}[Visuals: {block.visuals.join(", ")}]
                    </span>
                  )}
                </span>
              ) : null}
              {/* Confidence + timestamp */}
              <span style={{ fontFamily: "'Space Grotesk', sans-serif", fontWeight: 700, fontSize: "0.75rem", color: "#87948c", flexShrink: 0, marginLeft: "auto" }}>
                {conf != null ? `${conf}%` : ""} <span style={{ color: "#68dbae" }}>{fmtTime(start)}</span>
              </span>
            </div>
          );
        })}
      </div>
    </div>
  );
}

// ── CombatTimeline ──────────────────────────────────────────────────────────
function CombatTimeline({ story, onSeek }: { story: CombatBlock[]; onSeek?: (t: number) => void }) {
  const lastBlock = story.length > 0 ? story[story.length - 1] : null;
  const total = lastBlock ? (lastBlock.end ?? ((lastBlock.start_timestamp ?? 0) + lastBlock.duration)) : 1;
  const [hovered, setHovered] = React.useState<number | null>(null);

  if (!story.length) return null;

  return (
    <div style={{ marginTop: "1.5rem", marginBottom: "1rem" }}>
      <h4 style={{ fontSize: "0.5625rem", fontFamily: "'Manrope', sans-serif", fontWeight: 800, textTransform: "uppercase", letterSpacing: "0.18em", color: "#87948c", marginBottom: "0.75rem" }}>
        Combat Story
      </h4>
      {/* Bar */}
      <div style={{ position: "relative", height: 28, display: "flex", borderRadius: 4, overflow: "hidden", cursor: "pointer" }}>
        {story.map((block, i) => (
          <div
            key={i}
            style={{ height: "100%", width: `${(block.duration / total) * 100}%`, background: blockColor(block.technique || block.label), position: "relative", transition: "filter 0.15s", filter: hovered === i ? "brightness(1.3)" : "brightness(1)" }}
            title={`${block.technique || block.label} · ${block.duration}s · ${Math.round((block.peak_confidence ?? (block.confidence ? block.confidence / 100 : 0)) * 100)}%`}
            onMouseEnter={() => setHovered(i)}
            onMouseLeave={() => setHovered(null)}
            onClick={() => onSeek?.(block.start ?? block.start_timestamp ?? 0)}
          />
        ))}
      </div>
      {/* Tooltip */}
      {hovered !== null && story[hovered] && (
        <div style={{ marginTop: "0.5rem", fontSize: "0.75rem", color: "#e5e1e4", fontFamily: "'Space Grotesk', sans-serif", fontWeight: 600 }}>
          <span style={{ color: blockColor(story[hovered].technique || story[hovered].label) }}>■</span>
          {" "}{story[hovered].technique || story[hovered].label} · {story[hovered].duration}s · {Math.round((story[hovered].peak_confidence ?? (story[hovered].confidence ? story[hovered].confidence / 100 : 0)) * 100)}% · {fmtTime(story[hovered].start ?? story[hovered].start_timestamp ?? 0)}→{fmtTime(story[hovered].end ?? ((story[hovered].start_timestamp ?? 0) + story[hovered].duration))}
        </div>
      )}
      {/* Legend */}
      <div style={{ display: "flex", flexWrap: "wrap", gap: 6, marginTop: "0.75rem" }}>
        {story.map((block, i) => (
          <button
            key={i}
            onClick={() => onSeek?.(block.start ?? block.start_timestamp ?? 0)}
            style={{ display: "flex", alignItems: "center", gap: 4, background: "rgba(27,27,29,0.8)", border: `1px solid ${blockColor(block.technique || block.label)}33`, borderRadius: 3, padding: "0.2rem 0.5rem", cursor: "pointer" }}
          >
            <span style={{ width: 6, height: 6, borderRadius: 1, background: blockColor(block.technique || block.label), display: "inline-block", flexShrink: 0 }} />
            <span style={{ fontSize: "0.5625rem", fontFamily: "'Manrope', sans-serif", fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.08em", color: "#bccac1" }}>
              {block.technique || block.label} ({block.duration}s)
            </span>
          </button>
        ))}
      </div>
    </div>
  );
}

// ── Category chip colors ──────────────────────────────────────────────────
const CATEGORY_COLORS: Record<string, { bg: string; text: string; border: string }> = {
  SUBMISSION: { bg: "rgba(220,38,38,0.12)",  text: "#f87171", border: "rgba(220,38,38,0.35)" },
  CHOKE:      { bg: "rgba(190,18,60,0.12)",  text: "#fb7185", border: "rgba(190,18,60,0.35)" },
  JOINT_LOCK: { bg: "rgba(220,38,38,0.12)",  text: "#f87171", border: "rgba(220,38,38,0.35)" },
  LEG_LOCK:   { bg: "rgba(153,27,27,0.14)",  text: "#fca5a5", border: "rgba(153,27,27,0.38)" },
  TRANSITION: { bg: "rgba(234,88,12,0.12)",  text: "#fb923c", border: "rgba(234,88,12,0.35)" },
  PASS:       { bg: "rgba(234,88,12,0.12)",  text: "#fdba74", border: "rgba(234,88,12,0.35)" },
  SWEEP:      { bg: "rgba(245,158,11,0.12)", text: "#fbbf24", border: "rgba(245,158,11,0.35)" },
  FEINT:      { bg: "rgba(14,165,233,0.12)", text: "#38bdf8", border: "rgba(14,165,233,0.35)" },
  THROW:      { bg: "rgba(217,119,6,0.12)",  text: "#f59e0b", border: "rgba(217,119,6,0.35)" },
  TAKEDOWN:   { bg: "rgba(217,119,6,0.12)",  text: "#f59e0b", border: "rgba(217,119,6,0.35)" },
  GUARD_PULL: { bg: "rgba(168,85,247,0.12)", text: "#c084fc", border: "rgba(168,85,247,0.35)" },
  ESCAPE:     { bg: "rgba(16,185,129,0.12)", text: "#34d399", border: "rgba(16,185,129,0.35)" },
  POSITION:   { bg: "rgba(37,99,235,0.12)",  text: "#60a5fa", border: "rgba(37,99,235,0.35)" },
  GRIP:       { bg: "rgba(20,184,166,0.12)", text: "#2dd4bf", border: "rgba(20,184,166,0.35)" },
};
function catColors(cat?: string) {
  return CATEGORY_COLORS[(cat ?? "").toUpperCase()] ?? { bg: "rgba(71,70,76,0.3)", text: "#9ca3af", border: "rgba(71,70,76,0.5)" };
}

// ── Combat story block card ───────────────────────────────────────────────
function StoryBlockCard({ block, defaultOpen }: { block: CombatBlock; defaultOpen: boolean }) {
  const [expanded, setExpanded] = useState(defaultOpen);
  const cc = catColors(block.category);
  const start = block.start ?? block.start_timestamp ?? 0;
  const confidence = block.confidence ?? (block.peak_confidence != null ? Math.round(block.peak_confidence * 100) : null);

  return (
    <div
      style={{ background: "#1b1b1d", borderRadius: 4, overflow: "hidden", border: "1px solid rgba(61,73,67,0.08)", transition: "border-color 0.2s" }}
      onMouseEnter={e => (e.currentTarget.style.borderColor = "rgba(61,73,67,0.25)")}
      onMouseLeave={e => (e.currentTarget.style.borderColor = "rgba(61,73,67,0.08)")}
    >
      {/* Header */}
      <button
        type="button"
        onClick={() => setExpanded(x => !x)}
        style={{ width: "100%", padding: "1rem 1.25rem", display: "flex", alignItems: "center", gap: 10, background: "none", border: "none", cursor: "pointer", textAlign: "left" }}
      >
        {/* Category badge */}
        <span style={{ display: "inline-flex", alignItems: "center", padding: "0.2rem 0.55rem", borderRadius: 2, background: cc.bg, border: `1px solid ${cc.border}`, color: cc.text, fontSize: "0.5rem", fontFamily: "'Manrope', sans-serif", fontWeight: 800, textTransform: "uppercase", letterSpacing: "0.12em", flexShrink: 0 }}>
          {block.category ?? "BLOCK"}
        </span>
        {/* Technique name */}
        <span style={{ fontSize: "0.875rem", fontFamily: "'Space Grotesk', sans-serif", fontWeight: 700, color: "#e5e1e4", flex: 1, minWidth: 0, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>
          {block.technique || block.label}
        </span>
        {/* Status badge */}
        {block.status && (
          <span style={{ fontSize: "0.5rem", fontFamily: "'Manrope', sans-serif", fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.1em", color: "#87948c", background: "rgba(61,73,67,0.2)", padding: "0.15rem 0.4rem", borderRadius: 2, flexShrink: 0 }}>
            {block.status}
          </span>
        )}
        {/* Timestamp */}
        <span style={{ fontSize: "0.6875rem", fontFamily: "'Space Grotesk', sans-serif", fontWeight: 600, color: "#68dbae", flexShrink: 0 }}>
          {fmtTime(start)}
        </span>
        {/* Confidence */}
        {confidence != null && (
          <span style={{ fontSize: "0.625rem", fontFamily: "'Manrope', sans-serif", color: "#87948c", flexShrink: 0 }}>
            {confidence}%
          </span>
        )}
        {/* Duration */}
        <span style={{ fontSize: "0.625rem", fontFamily: "'Manrope', sans-serif", color: "#47464c", flexShrink: 0 }}>
          {block.duration}s
        </span>
        {/* Expand chevron */}
        <span className="material-symbols-outlined" style={{ fontSize: 16, color: "#47464c", flexShrink: 0, transform: expanded ? "rotate(180deg)" : "none", transition: "transform 0.2s" }}>
          expand_more
        </span>
      </button>

      {/* Expanded body */}
      {expanded && (
        <div style={{ padding: "0 1.25rem 1.25rem", borderTop: "1px solid rgba(61,73,67,0.1)" }}>
          {block.description ? (
            <p style={{ marginTop: "1rem", fontSize: "0.875rem", color: "#bccac1", lineHeight: 1.7, whiteSpace: "pre-line" }}>
              {block.description}
            </p>
          ) : (
            <p style={{ marginTop: "1rem", fontSize: "0.8125rem", color: "#47464c", fontStyle: "italic" }}>
              No description available.
            </p>
          )}
          {block.visuals && block.visuals.length > 0 && (
            <ul style={{ marginTop: "0.75rem", paddingLeft: "1.25rem", display: "flex", flexDirection: "column", gap: "0.3rem" }}>
              {block.visuals.map((v, i) => (
                <li key={i} style={{ fontSize: "0.75rem", color: "#68dbae", fontFamily: "'Space Grotesk', sans-serif" }}>
                  {v}
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}

// ── EditModal ─────────────────────────────────────────────────────────────────
function EditModal({
  pub,
  story,
  onClose,
  onSave,
}: {
  pub: PublicationDto;
  story: CombatBlock[];
  onClose: () => void;
  onSave: (data: {
    title: string;
    description: string;
    practiceTypes: PracticeType[];
    tags: string[];
    primaryTechnique: string;
    primaryPosition: string;
    language: string;
    athletes: string[];
    instructor: string;
    eventName: string;
    academy: string;
    levelTarget?: "beginner" | "intermediate" | "advanced" | "all_levels";
  }) => void;
}) {
  const metadata = splitMetadataTags(pub.tags ?? []);
  const inferredTags = inferTagsFromStory(story);
  const initialDescription = shouldAutofillDescription(pub.description)
    ? (buildDescriptionFromStory(story) || pub.description)
    : pub.description;
  const [title, setTitle] = useState(pub.title);
  const [description, setDescription] = useState(initialDescription);
  const [practiceTypes, setPracticeTypes] = useState<PracticeType[]>(
    (pub.practiceTypes && pub.practiceTypes.length > 0)
      ? pub.practiceTypes
      : metadata.practiceTypes
  );
  const [tags, setTags] = useState<string[]>(
    metadata.freeTags.length > 0 ? metadata.freeTags : inferredTags
  );
  const [primaryTechnique, setPrimaryTechnique] = useState(pub.primaryTechnique ?? inferPrimaryTechnique(story, pub.primaryDetectedClass));
  const [primaryPosition, setPrimaryPosition] = useState(pub.primaryPosition ?? inferPrimaryPosition(story));
  const [language, setLanguage] = useState(pub.language ?? "en");
  const [athletesInput, setAthletesInput] = useState((pub.athletes ?? []).join(", "));
  const [instructor, setInstructor] = useState(pub.instructor ?? "");
  const [eventName, setEventName] = useState(pub.eventName ?? "");
  const [academy, setAcademy] = useState(pub.academy ?? "");
  const [levelTarget, setLevelTarget] = useState<"beginner" | "intermediate" | "advanced" | "all_levels" | "">(pub.levelTarget ?? "");
  const [tagInput, setTagInput] = useState("");

  const addTag = (t: string) => {
    const clean = normalizeTag(t);
    if (clean === "gi" || clean === "nogi") {
      setPracticeTypes(current => current.includes(clean) ? current : [...current, clean]);
      setTagInput("");
      return;
    }
    if (clean && !tags.includes(clean)) setTags(ts => [...ts, clean]);
    setTagInput("");
  };
  const removeTag = (t: string) => setTags(ts => ts.filter(x => x !== t));
  const togglePracticeType = (value: PracticeType) => {
    setPracticeTypes(current =>
      current.includes(value)
        ? current.filter(item => item !== value)
        : [...current, value]
    );
  };

  const autoFillDescription = () => {
    if (!story.length) return;
    setDescription(buildDescriptionFromStory(story));
    if (tags.length === 0) {
      setTags(inferTagsFromStory(story));
    }
  };

  const tagCategoryColor = (tag: string) => {
    const cat = labelToCategory(tag);
    return CATEGORY_COLORS[cat] ?? { text: "#87948c", border: "rgba(61,73,67,0.4)" };
  };

  return (
    <div
      style={{ position: "fixed", inset: 0, zIndex: 100, background: "rgba(0,0,0,0.7)", display: "flex", alignItems: "center", justifyContent: "center", padding: "1rem" }}
      onClick={e => { if (e.target === e.currentTarget) onClose(); }}
    >
      <div style={{ background: "#1b1b1d", borderRadius: 6, width: "100%", maxWidth: 560, padding: "1.75rem", display: "flex", flexDirection: "column", gap: "1.25rem", maxHeight: "90vh", overflowY: "auto" }}>
        <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
          <h2 style={{ fontFamily: "'Space Grotesk', sans-serif", fontWeight: 700, fontSize: "1rem", textTransform: "uppercase", letterSpacing: "0.1em" }}>Edit Session</h2>
          <button onClick={onClose} style={{ background: "none", border: "none", color: "#87948c", cursor: "pointer", lineHeight: 1 }}>
            <span className="material-symbols-outlined">close</span>
          </button>
        </div>

        {/* Title */}
        <div>
          <label style={modalLabelStyle}>Title</label>
          <input
            type="text"
            value={title}
            onChange={e => setTitle(e.target.value)}
            maxLength={60}
            style={{ width: "100%", background: "#131315", border: "1px solid rgba(61,73,67,0.3)", color: "#e5e1e4", fontFamily: "'Space Grotesk', sans-serif", fontSize: "0.9375rem", fontWeight: 600, padding: "0.75rem 0.9rem", outline: "none", borderRadius: 3, boxSizing: "border-box" }}
          />
        </div>

        {/* Description */}
        <div>
          <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: 6 }}>
            <label style={modalLabelStyle}>Notes / Description</label>
            {story.length > 0 && (
              <button
                type="button"
                onClick={autoFillDescription}
                style={{ fontSize: "0.5625rem", fontFamily: "'Manrope', sans-serif", fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.08em", color: "#68dbae", background: "none", border: "1px solid rgba(104,219,174,0.3)", padding: "0.2rem 0.5rem", borderRadius: 2, cursor: "pointer" }}
              >
                Auto-fill from story
              </button>
            )}
          </div>
          <textarea
            value={description}
            onChange={e => setDescription(e.target.value)}
            rows={4}
            style={{ width: "100%", background: "#131315", border: "1px solid rgba(61,73,67,0.3)", color: "#e5e1e4", fontFamily: "'Manrope', sans-serif", fontSize: "0.875rem", lineHeight: 1.6, padding: "0.75rem 0.9rem", outline: "none", resize: "vertical", borderRadius: 3, boxSizing: "border-box" }}
          />
        </div>

        {/* Tags */}
        <div>
          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "0.9rem", marginBottom: "1rem" }}>
            <div>
              <label style={modalLabelStyle}>Primary Technique</label>
              <input
                type="text"
                value={primaryTechnique}
                onChange={e => setPrimaryTechnique(e.target.value)}
                style={{ width: "100%", background: "#131315", border: "1px solid rgba(61,73,67,0.3)", color: "#e5e1e4", fontFamily: "'Manrope', sans-serif", fontSize: "0.8125rem", padding: "0.7rem 0.8rem", outline: "none", borderRadius: 3, boxSizing: "border-box" }}
              />
            </div>
            <div>
              <label style={modalLabelStyle}>Primary Position</label>
              <input
                type="text"
                value={primaryPosition}
                onChange={e => setPrimaryPosition(e.target.value)}
                style={{ width: "100%", background: "#131315", border: "1px solid rgba(61,73,67,0.3)", color: "#e5e1e4", fontFamily: "'Manrope', sans-serif", fontSize: "0.8125rem", padding: "0.7rem 0.8rem", outline: "none", borderRadius: 3, boxSizing: "border-box" }}
              />
            </div>
            <div>
              <label style={modalLabelStyle}>Language</label>
              <input
                type="text"
                value={language}
                onChange={e => setLanguage(e.target.value)}
                placeholder="en"
                style={{ width: "100%", background: "#131315", border: "1px solid rgba(61,73,67,0.3)", color: "#e5e1e4", fontFamily: "'Manrope', sans-serif", fontSize: "0.8125rem", padding: "0.7rem 0.8rem", outline: "none", borderRadius: 3, boxSizing: "border-box" }}
              />
            </div>
            <div>
              <label style={modalLabelStyle}>Target Level</label>
              <select
                value={levelTarget}
                onChange={e => setLevelTarget(e.target.value as "beginner" | "intermediate" | "advanced" | "all_levels" | "")}
                style={{ width: "100%", background: "#131315", border: "1px solid rgba(61,73,67,0.3)", color: "#e5e1e4", fontFamily: "'Manrope', sans-serif", fontSize: "0.8125rem", padding: "0.7rem 0.8rem", outline: "none", borderRadius: 3, boxSizing: "border-box" }}
              >
                <option value="">Select level</option>
                <option value="beginner">Beginner</option>
                <option value="intermediate">Intermediate</option>
                <option value="advanced">Advanced</option>
                <option value="all_levels">All levels</option>
              </select>
            </div>
          </div>

          <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "0.9rem", marginBottom: "1rem" }}>
            <div>
              <label style={modalLabelStyle}>Athletes</label>
              <input
                type="text"
                value={athletesInput}
                onChange={e => setAthletesInput(e.target.value)}
                placeholder="Athlete A, Athlete B"
                style={{ width: "100%", background: "#131315", border: "1px solid rgba(61,73,67,0.3)", color: "#e5e1e4", fontFamily: "'Manrope', sans-serif", fontSize: "0.8125rem", padding: "0.7rem 0.8rem", outline: "none", borderRadius: 3, boxSizing: "border-box" }}
              />
            </div>
            <div>
              <label style={modalLabelStyle}>Instructor</label>
              <input
                type="text"
                value={instructor}
                onChange={e => setInstructor(e.target.value)}
                style={{ width: "100%", background: "#131315", border: "1px solid rgba(61,73,67,0.3)", color: "#e5e1e4", fontFamily: "'Manrope', sans-serif", fontSize: "0.8125rem", padding: "0.7rem 0.8rem", outline: "none", borderRadius: 3, boxSizing: "border-box" }}
              />
            </div>
            <div>
              <label style={modalLabelStyle}>Event</label>
              <input
                type="text"
                value={eventName}
                onChange={e => setEventName(e.target.value)}
                style={{ width: "100%", background: "#131315", border: "1px solid rgba(61,73,67,0.3)", color: "#e5e1e4", fontFamily: "'Manrope', sans-serif", fontSize: "0.8125rem", padding: "0.7rem 0.8rem", outline: "none", borderRadius: 3, boxSizing: "border-box" }}
              />
            </div>
            <div>
              <label style={modalLabelStyle}>Academy</label>
              <input
                type="text"
                value={academy}
                onChange={e => setAcademy(e.target.value)}
                style={{ width: "100%", background: "#131315", border: "1px solid rgba(61,73,67,0.3)", color: "#e5e1e4", fontFamily: "'Manrope', sans-serif", fontSize: "0.8125rem", padding: "0.7rem 0.8rem", outline: "none", borderRadius: 3, boxSizing: "border-box" }}
              />
            </div>
          </div>

          <label style={modalLabelStyle}>Practice Type</label>
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginBottom: "1rem" }}>
            {PRACTICE_TYPE_OPTIONS.map(option => (
              <button
                key={option}
                type="button"
                onClick={() => togglePracticeType(option)}
                style={{
                  padding: "0.45rem 0.8rem",
                  borderRadius: 2,
                  border: practiceTypes.includes(option) ? "1px solid rgba(104,219,174,0.4)" : "1px solid rgba(61,73,67,0.3)",
                  background: practiceTypes.includes(option) ? "rgba(104,219,174,0.12)" : "transparent",
                  color: practiceTypes.includes(option) ? "#68dbae" : "#87948c",
                  fontSize: "0.625rem",
                  fontFamily: "'Manrope', sans-serif",
                  fontWeight: 800,
                  textTransform: "uppercase",
                  letterSpacing: "0.1em",
                  cursor: "pointer",
                }}
              >
                {option === "nogi" ? "No-Gi" : "Gi"}
              </button>
            ))}
          </div>

          <label style={modalLabelStyle}>Tags</label>
          <div style={{ display: "flex", flexWrap: "wrap", gap: 6, marginBottom: 8 }}>
            {tags.map(t => {
              const cc = tagCategoryColor(t);
              const cat = labelToCategory(t);
              return (
                <span key={t} style={{ display: "inline-flex", alignItems: "center", gap: 4, padding: "0.25rem 0.6rem", borderRadius: 2, background: "rgba(27,27,29,0.8)", border: `1px solid ${cc.border}`, color: "#e5e1e4", fontSize: "0.625rem", fontFamily: "'Manrope', sans-serif", fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.08em" }}>
                  <span style={{ color: cc.text, fontSize: "0.5rem" }}>{cat}</span>
                  <span style={{ color: "#47464c", margin: "0 2px" }}>·</span>
                  {t.replace(/_/g, " ")}
                  <button type="button" onClick={() => removeTag(t)} style={{ background: "none", border: "none", color: "#87948c", cursor: "pointer", padding: 0, lineHeight: 1, marginLeft: 2 }}>
                    <span className="material-symbols-outlined" style={{ fontSize: 11 }}>close</span>
                  </button>
                </span>
              );
            })}
            <input
              type="text"
              value={tagInput}
              onChange={e => setTagInput(e.target.value)}
              onKeyDown={e => { if (e.key === "Enter" || e.key === ",") { e.preventDefault(); addTag(tagInput); } }}
              onBlur={() => { if (tagInput.trim()) addTag(tagInput); }}
              placeholder="+ Add tag"
              style={{ padding: "0.25rem 0.6rem", background: "transparent", border: "1px dashed rgba(61,73,67,0.6)", color: "#87948c", fontSize: "0.625rem", fontFamily: "'Manrope', sans-serif", fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.08em", outline: "none", borderRadius: 2, minWidth: 80 }}
            />
          </div>
          <p style={{ fontSize: "0.625rem", color: "#47464c", fontFamily: "'Manrope', sans-serif" }}>
            Tags are normalized (snake_case). Category inferred from tag name.
          </p>
        </div>

        {/* Actions */}
        <div style={{ display: "flex", gap: 8, justifyContent: "flex-end" }}>
          <button onClick={onClose} style={{ padding: "0.65rem 1.25rem", background: "transparent", border: "1px solid rgba(61,73,67,0.4)", color: "#87948c", fontFamily: "'Manrope', sans-serif", fontWeight: 700, fontSize: "0.6875rem", textTransform: "uppercase", letterSpacing: "0.1em", borderRadius: 3, cursor: "pointer" }}>
            Cancel
          </button>
          <button
            onClick={() => {
              if (practiceTypes.length === 0) {
                return;
              }
              onSave({
                title,
                description,
                practiceTypes,
                tags: buildPublicationTags(practiceTypes, tags),
                primaryTechnique,
                primaryPosition,
                language,
                athletes: athletesInput.split(",").map(v => v.trim()).filter(Boolean),
                instructor,
                eventName,
                academy,
                levelTarget: levelTarget || undefined,
              });
            }}
            disabled={practiceTypes.length === 0}
            style={{ padding: "0.65rem 1.25rem", background: "#68dbae", color: "#003121", fontFamily: "'Space Grotesk', sans-serif", fontWeight: 700, fontSize: "0.6875rem", textTransform: "uppercase", letterSpacing: "0.1em", border: "none", borderRadius: 3, cursor: practiceTypes.length > 0 ? "pointer" : "not-allowed", opacity: practiceTypes.length > 0 ? 1 : 0.55 }}
          >
            Save Changes
          </button>
        </div>
      </div>
    </div>
  );
}

const modalLabelStyle: React.CSSProperties = {
  display: "block",
  fontSize: "0.5625rem",
  fontFamily: "'Manrope', sans-serif",
  fontWeight: 800,
  textTransform: "uppercase",
  letterSpacing: "0.15em",
  color: "#87948c",
  marginBottom: 6,
};

// ── ProcessingPortal ─────────────────────────────────────────────────────────
const ANALYSIS_STEPS = [
  { label: "Uploading",        icon: "upload_file" },
  { label: "Extracting Frames",icon: "movie_filter" },
  { label: "AI Reasoning",     icon: "psychology" },
  { label: "Generating Story", icon: "auto_stories" },
  { label: "Ready",            icon: "check_circle" },
];
/**
 * Maps DB publication status → active step index.
 * UPLOADED    → 1 (frames not yet extracted)
 * PROCESSING  → 3 (AI Reasoning in progress)
 * COMPLETED   → 4 (Ready)
 * ERROR       → keeps last step frozen
 */
function statusToStep(status: string): number {
  switch (status) {
    case "UPLOADED":    return 1;
    case "PROCESSING":  return 3;
    case "COMPLETED":   return 4;
    default:            return 1;
  }
}

function ProcessingPortal({ status }: { status: string }) {
  const step = statusToStep(status);
  return (
    <div style={{ background: "rgba(255,185,93,0.06)", border: "1px solid rgba(201,129,0,0.25)", borderRadius: 6, padding: "1.5rem", marginBottom: "1.5rem" }}>
      <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: "1.25rem" }}>
        <span className="material-symbols-outlined" style={{ fontSize: 18, color: "#ffb95d", animation: "spin 1.5s linear infinite" }}>autorenew</span>
        <span style={{ fontSize: "0.875rem", fontFamily: "'Space Grotesk', sans-serif", fontWeight: 700, color: "#ffb95d" }}>Analysis in progress</span>
      </div>
      <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
        {ANALYSIS_STEPS.map((s, i) => {
          const done   = i < step;
          const active = i === step;
          return (
            <div key={i} style={{ display: "flex", alignItems: "center", gap: 6, padding: "0.4rem 0.75rem", borderRadius: 4, background: done ? "rgba(104,219,174,0.1)" : active ? "rgba(255,185,93,0.12)" : "rgba(61,73,67,0.06)", border: `1px solid ${done ? "rgba(104,219,174,0.25)" : active ? "rgba(255,185,93,0.3)" : "rgba(61,73,67,0.15)"}` }}>
              <span className="material-symbols-outlined" style={{ fontSize: 14, color: done ? "#68dbae" : active ? "#ffb95d" : "#47464c" }}>{done ? "check" : s.icon}</span>
              <span style={{ fontSize: "0.5625rem", fontFamily: "'Manrope', sans-serif", fontWeight: 800, textTransform: "uppercase", letterSpacing: "0.1em", color: done ? "#68dbae" : active ? "#ffb95d" : "#47464c" }}>{s.label}</span>
            </div>
          );
        })}
      </div>
    </div>
  );
}

// ── Status banner ───────────────────────────────────────────────────────────
function StatusBanner({ status, onStartAnalysis, canAnalyze }: {
  status: string;
  onStartAnalysis: () => void;
  canAnalyze: boolean;
}) {
  if (status === "PROCESSING") return <ProcessingPortal status={status} />;

  if (status === "UPLOADED" && canAnalyze) return (
    <div style={{ padding: "0.85rem 1.25rem", background: "rgba(104,219,174,0.06)", border: "1px solid rgba(104,219,174,0.2)", borderRadius: 4, display: "flex", alignItems: "center", justifyContent: "space-between", gap: 10, marginBottom: "1.5rem", flexWrap: "wrap" }}>
      <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
        <span className="material-symbols-outlined" style={{ fontSize: 18, color: "#68dbae" }}>info</span>
        <span style={{ fontSize: "0.8125rem", color: "#bccac1", fontFamily: "'Manrope', sans-serif" }}>
          This session has not been analyzed yet.
        </span>
      </div>
      <button onClick={onStartAnalysis} style={{ background: "#26a37a", color: "#003121", fontFamily: "'Space Grotesk', sans-serif", fontWeight: 700, fontSize: "0.6875rem", textTransform: "uppercase", letterSpacing: "0.12em", padding: "0.5rem 1rem", border: "none", borderRadius: 4, cursor: "pointer" }}>
        Start Analysis
      </button>
    </div>
  );

  if (status === "ERROR") return (
    <div style={{ padding: "0.85rem 1.25rem", background: "rgba(147,0,10,0.1)", border: "1px solid rgba(255,180,171,0.3)", borderRadius: 4, display: "flex", alignItems: "center", gap: 10, marginBottom: "1.5rem" }}>
      <span className="material-symbols-outlined" style={{ fontSize: 18, color: "#ffb4ab" }}>error</span>
      <span style={{ fontSize: "0.8125rem", color: "#ffb4ab", fontFamily: "'Manrope', sans-serif" }}>
        Analysis failed. Please try re-running the analysis.
      </span>
      {canAnalyze && (
        <button onClick={onStartAnalysis} style={{ marginLeft: "auto", background: "rgba(255,180,171,0.15)", color: "#ffb4ab", fontFamily: "'Manrope', sans-serif", fontWeight: 700, fontSize: "0.625rem", textTransform: "uppercase", letterSpacing: "0.1em", padding: "0.4rem 0.75rem", border: "1px solid rgba(255,180,171,0.3)", borderRadius: 4, cursor: "pointer" }}>
          Retry
        </button>
      )}
    </div>
  );

  return null;
}

// ── Summary stats (story-based) ───────────────────────────────────────────
function SummaryStats({ story, pub }: { story: CombatBlock[]; pub: PublicationDto }) {
  const avgConf = story.length
    ? story.reduce((s, b) => s + (b.confidence ?? (b.peak_confidence != null ? b.peak_confidence * 100 : 0)), 0) / story.length
    : 0;

  const lastBlock = story.length > 0 ? story[story.length - 1] : null;
  const totalDuration = lastBlock
    ? (lastBlock.start ?? lastBlock.start_timestamp ?? 0) + lastBlock.duration
    : 0;

  const primaryTech = pub.primaryDetectedClass
    ? (CLASS_LABELS[pub.primaryDetectedClass] ?? pub.primaryDetectedClass.replace(/_/g, " "))
    : (story[0]?.technique ?? "—");

  return (
    <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(120px, 1fr))", gap: "0.75rem", marginBottom: "2rem" }}>
      {[
        { label: "Story Blocks",      value: String(story.length), icon: "auto_stories" },
        { label: "Avg Confidence",    value: `${Math.round(avgConf)}%`, icon: "verified" },
        { label: "Video Duration",    value: fmtTime(totalDuration), icon: "schedule" },
        { label: "Primary Technique", value: primaryTech.split(" ")[0], icon: "psychology" },
      ].map(s => (
        <div key={s.label} style={{ background: "#1b1b1d", borderRadius: 4, padding: "1rem", display: "flex", flexDirection: "column", gap: 6 }}>
          <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
            <span className="material-symbols-outlined" style={{ fontSize: 14, color: "#68dbae" }}>{s.icon}</span>
            <span style={{ fontSize: "0.5625rem", fontFamily: "'Manrope', sans-serif", fontWeight: 800, textTransform: "uppercase", letterSpacing: "0.12em", color: "#87948c" }}>{s.label}</span>
          </div>
          <span style={{ fontFamily: "'Space Grotesk', sans-serif", fontWeight: 900, fontSize: "1.5rem", color: "#e5e1e4", lineHeight: 1 }}>{s.value}</span>
        </div>
      ))}
    </div>
  );
}

// ── Page ───────────────────────────────────────────────────────────────────
export default function AnalysisPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const publicationId = Number(id);
  const router = useRouter();
  const { user } = useAuthStore();
  const queryClient = useQueryClient();
  const [mounted, setMounted] = useState(false);
  const [showEditModal, setShowEditModal] = useState(false);

  useEffect(() => { setMounted(true); }, []);
  useEffect(() => { if (mounted && !user) router.replace("/login"); }, [mounted, user, router]);

  const { data: pub, isLoading: pubLoading } = useQuery({
    queryKey: ["publication", publicationId],
    queryFn: () => getPublication(publicationId),
    enabled: mounted && !!user,
    refetchInterval: (query) =>
      query.state.data?.status === "PROCESSING" ? 8000 : false,
  });

  const { data: combatStory, isError: storyError } = useQuery({
    queryKey: ["story", publicationId],
    queryFn: () => getCombatStory(publicationId).catch(err => {
      console.error("Failed to fetch story:", err);
      throw err;
    }),
    enabled: mounted && !!user && pub?.status === "COMPLETED",
  });

  const { data: annotations } = useQuery({
    queryKey: ["annotations", publicationId],
    queryFn: () => getAnnotations(publicationId),
    enabled: mounted && !!user && pub?.status === "COMPLETED",
  });

  const { data: myPublications } = useQuery({
    queryKey: ["my-publications", "analysis-navigation"],
    queryFn: getMyPublications,
    enabled: mounted && !!user,
  });

  const videoRef = useRef<HTMLVideoElement>(null);
  const [videoLoadError, setVideoLoadError] = useState(false);
  const handleSeek = useCallback((t: number) => {
    if (videoRef.current) {
      videoRef.current.currentTime = t;
      videoRef.current.play();
    }
  }, []);

  const startMutation = useMutation({
    mutationFn: () => startAnalysis(publicationId, true, false, pub?.status === "COMPLETED"),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["publication", publicationId] });
      queryClient.invalidateQueries({ queryKey: ["story", publicationId] });
      queryClient.invalidateQueries({ queryKey: ["annotations", publicationId] });
    },
  });

  const deleteMutation = useMutation({
    mutationFn: () => deletePublication(publicationId),
    onSuccess: () => router.replace("/"),
  });

  const updateMutation = useMutation({
    mutationFn: (data: {
      title: string;
      description: string;
      practiceTypes: PracticeType[];
      tags: string[];
      primaryTechnique: string;
      primaryPosition: string;
      language: string;
      athletes: string[];
      instructor: string;
      eventName: string;
      academy: string;
      levelTarget?: "beginner" | "intermediate" | "advanced" | "all_levels";
    }) =>
      updatePublication(publicationId, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["publication", publicationId] });
      setShowEditModal(false);
    },
  });

  const publishMutation = useMutation({
    mutationFn: () => publishPublication(publicationId),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["publication", publicationId] });
    },
  });

  const isOwnPublication = pub?.authorId === user?.id;

  const reviewNavigation = useMemo(() => {
    if (!pub || !myPublications?.length) {
      return { previous: undefined as PublicationDto | undefined, next: undefined as PublicationDto | undefined };
    }
    const items = myPublications
      .filter(item => {
        if (!pub.datasetBatchId) {
          return true;
        }
        return item.datasetBatchId === pub.datasetBatchId;
      })
      .slice()
      .sort((a, b) => a.id - b.id);
    const index = items.findIndex(item => item.id === publicationId);
    return {
      previous: index > 0 ? items[index - 1] : undefined,
      next: index >= 0 && index < items.length - 1 ? items[index + 1] : undefined,
    };
  }, [myPublications, pub, publicationId]);

  if (!mounted || !user) return null;

  const ytId = extractYouTubeVideoId(pub?.videoUrl);
  const localVideoStreamUrl =
    pub?.videoUrl?.startsWith("local:")
      ? `${API_BASE_URL}/api/v1/publications/${publicationId}/video`
      : null;
  const detailedBlocks = combatStory && combatStory.length > 0
    ? combatStory
    : (annotations ? annotationsToBlocks(annotations) : []);
  const verdictBlocks = combatStory && combatStory.length > 1
    ? combatStory
    : pub
      ? buildCanonicalVerdictBlocks(pub)
      : (annotations ? buildVerdictBlocksFromAnnotations(annotations) : []);

  return (
    <div style={{ background: "#131315", minHeight: "100vh", color: "#e5e1e4", fontFamily: "'Manrope', sans-serif" }}>

      {/* ── Top bar ── */}
      <header style={{ position: "fixed", top: 0, width: "100%", zIndex: 50, display: "flex", alignItems: "center", justifyContent: "space-between", padding: "0 1.5rem", height: 64, background: "rgba(19,19,21,0.85)", backdropFilter: "blur(12px)", borderBottom: "1px solid rgba(61,73,67,0.1)" }}>
        <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
          <button onClick={() => router.back()} style={{ background: "none", border: "none", color: "#87948c", cursor: "pointer", lineHeight: 1 }}>
            <span className="material-symbols-outlined">arrow_back</span>
          </button>
          <span style={{ fontFamily: "'Space Grotesk', sans-serif", fontWeight: 700, fontSize: "0.875rem", letterSpacing: "0.12em", textTransform: "uppercase", color: "#e5e1e4" }}>
            {pubLoading ? "Loading…" : (pub?.title ?? "Analysis")}
          </span>
        </div>
        <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
          {pub && (
            <div style={{ display: "flex", gap: 4, alignItems: "center", paddingRight: isOwnPublication ? 8 : 0, borderRight: isOwnPublication ? "1px solid rgba(61,73,67,0.25)" : "none" }}>
              <button
                onClick={() => reviewNavigation.previous && router.push(`/analysis/${reviewNavigation.previous.id}`)}
                disabled={!reviewNavigation.previous}
                title={reviewNavigation.previous ? `Previous: ${reviewNavigation.previous.title}` : "No previous session"}
                style={{ width: 34, height: 34, display: "inline-flex", alignItems: "center", justifyContent: "center", background: "#1b1b1d", border: "1px solid rgba(61,73,67,0.35)", color: reviewNavigation.previous ? "#bccac1" : "#47464c", borderRadius: 4, cursor: reviewNavigation.previous ? "pointer" : "not-allowed", opacity: reviewNavigation.previous ? 1 : 0.55 }}
              >
                <span className="material-symbols-outlined" style={{ fontSize: 18 }}>chevron_left</span>
              </button>
              <button
                onClick={() => reviewNavigation.next && router.push(`/analysis/${reviewNavigation.next.id}`)}
                disabled={!reviewNavigation.next}
                title={reviewNavigation.next ? `Next: ${reviewNavigation.next.title}` : "No next session"}
                style={{ width: 34, height: 34, display: "inline-flex", alignItems: "center", justifyContent: "center", background: "#1b1b1d", border: "1px solid rgba(61,73,67,0.35)", color: reviewNavigation.next ? "#bccac1" : "#47464c", borderRadius: 4, cursor: reviewNavigation.next ? "pointer" : "not-allowed", opacity: reviewNavigation.next ? 1 : 0.55 }}
              >
                <span className="material-symbols-outlined" style={{ fontSize: 18 }}>chevron_right</span>
              </button>
            </div>
          )}
          {isOwnPublication && pub && (
            <>
            {(pub.status === "UPLOADED" || pub.status === "ERROR") && (
              <button
                onClick={() => startMutation.mutate()}
                disabled={startMutation.isPending}
                style={{ display: "flex", alignItems: "center", gap: 6, background: "#26a37a", color: "#003121", fontFamily: "'Space Grotesk', sans-serif", fontWeight: 700, fontSize: "0.625rem", textTransform: "uppercase", letterSpacing: "0.12em", padding: "0.5rem 0.85rem", border: "none", borderRadius: 4, cursor: "pointer" }}
              >
                <span className="material-symbols-outlined" style={{ fontSize: 14 }}>play_arrow</span>
                {startMutation.isPending ? "Starting…" : "Analyze"}
              </button>
            )}
            {pub.status === "COMPLETED" && (
              <button
                onClick={() => publishMutation.mutate()}
                disabled={publishMutation.isPending}
                style={{ display: "flex", alignItems: "center", gap: 6, background: pub.published ? "rgba(104,219,174,0.15)" : "#68dbae", color: pub.published ? "#68dbae" : "#003121", fontFamily: "'Space Grotesk', sans-serif", fontWeight: 700, fontSize: "0.625rem", textTransform: "uppercase", letterSpacing: "0.12em", padding: "0.5rem 0.85rem", border: pub.published ? "1px solid rgba(104,219,174,0.4)" : "none", borderRadius: 4, cursor: "pointer" }}
              >
                <span className="material-symbols-outlined" style={{ fontSize: 14 }}>{pub.published ? "visibility_off" : "publish"}</span>
                {pub.published ? "Unpublish" : "Publish"}
              </button>
            )}
            <button
              onClick={() => setShowEditModal(true)}
              style={{ background: "none", border: "none", color: "#87948c", cursor: "pointer", lineHeight: 1 }}
              title="Edit session"
            >
              <span className="material-symbols-outlined" style={{ fontSize: 18 }}>edit</span>
            </button>
            <button
              onClick={() => { if (confirm("Delete this session?")) deleteMutation.mutate(); }}
              style={{ background: "none", border: "none", color: "#87948c", cursor: "pointer", lineHeight: 1 }}
            >
              <span className="material-symbols-outlined" style={{ fontSize: 18 }}>delete</span>
            </button>
            </>
          )}
        </div>
      </header>

      {/* ── Main ── */}
      <main style={{ maxWidth: 1200, margin: "0 auto", padding: "5.5rem 1.5rem 4rem", display: "grid", gridTemplateColumns: "1fr 340px", gap: "2.5rem", alignItems: "start" }}>

        {pubLoading ? (
          <div style={{ gridColumn: "1 / -1", display: "flex", justifyContent: "center", paddingTop: "4rem" }}>
            <span className="material-symbols-outlined" style={{ fontSize: 40, color: "#353437", animation: "spin 1.5s linear infinite" }}>autorenew</span>
          </div>
        ) : !pub ? (
          <div style={{ gridColumn: "1 / -1", textAlign: "center", paddingTop: "4rem", color: "#87948c" }}>
            <p>Publication not found.</p>
          </div>
        ) : (
          <>
            {/* ── Left column: video + story ── */}
            <div>
              {/* Status banner */}
              <StatusBanner
                status={pub.status}
                onStartAnalysis={() => startMutation.mutate()}
                canAnalyze={isOwnPublication}
              />

              {/* Video player */}
              {ytId ? (
                <div style={{ aspectRatio: "16/9", background: "#0e0e10", borderRadius: 4, overflow: "hidden", marginBottom: "1.5rem" }}>
                  <iframe
                    src={`https://www.youtube-nocookie.com/embed/${ytId}?rel=0`}
                    style={{ width: "100%", height: "100%", border: "none" }}
                    allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
                    allowFullScreen
                  />
                </div>
              ) : localVideoStreamUrl ? (
                <div style={{ aspectRatio: "16/9", background: "#0e0e10", borderRadius: 4, overflow: "hidden", marginBottom: "1.5rem" }}>
                  {videoLoadError ? (
                    <div style={{ width: "100%", height: "100%", display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "center", gap: 12, color: "#87948c" }}>
                      <span className="material-symbols-outlined" style={{ fontSize: 48 }}>video_file</span>
                      <span style={{ fontSize: "0.875rem" }}>Archivo de vídeo no disponible</span>
                    </div>
                  ) : (
                    <video
                      ref={videoRef}
                      src={localVideoStreamUrl}
                      controls
                      preload="metadata"
                      onError={() => setVideoLoadError(true)}
                      style={{ width: "100%", height: "100%", objectFit: "contain" }}
                    />
                  )}
                </div>
              ) : pub.videoUrl && !pub.videoUrl.startsWith("local:") ? (
                <div style={{ aspectRatio: "16/9", background: "#0e0e10", borderRadius: 4, overflow: "hidden", marginBottom: "1.5rem" }}>
                  <video ref={videoRef} src={pub.videoUrl} controls style={{ width: "100%", height: "100%", objectFit: "contain" }} />
                </div>
              ) : (
                <div style={{ aspectRatio: "16/9", background: "#1b1b1d", borderRadius: 4, display: "flex", alignItems: "center", justifyContent: "center", marginBottom: "1.5rem" }}>
                  <span className="material-symbols-outlined" style={{ fontSize: 56, color: "#353437" }}>video_library</span>
                </div>
              )}

              {/* Analysis Verdict — unique techniques per category */}
              {verdictBlocks.length > 0 && (
                <AnalysisVerdict story={verdictBlocks} />
              )}

              {/* Detected frames — all blocks with timestamps */}
              {detailedBlocks.length > 0 && (
                <PDFSummary story={detailedBlocks} />
              )}

              {/* Combat Timeline bar */}
              {detailedBlocks.length > 0 && (
                <CombatTimeline story={detailedBlocks} onSeek={ytId ? undefined : handleSeek} />
              )}

              {/* Summary stats — story-based */}
              {detailedBlocks.length > 0 && (
                <SummaryStats story={detailedBlocks} pub={pub} />
              )}

              {/* Combat story block list */}
              {pub.status === "COMPLETED" && (
                <div>
                  <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: "1rem" }}>
                    <h2 style={{ fontFamily: "'Space Grotesk', sans-serif", fontWeight: 700, fontSize: "1rem", textTransform: "uppercase", letterSpacing: "0.08em" }}>
                      Combat Story
                    </h2>
                    {(combatStory || annotations) && (
                      <span style={{ fontSize: "0.6875rem", color: "#87948c", fontFamily: "'Manrope', sans-serif" }}>
                        {detailedBlocks.length} block{detailedBlocks.length !== 1 ? "s" : ""}
                      </span>
                    )}
                  </div>

                  {storyError ? (
                    <div style={{ padding: "2rem", textAlign: "center", color: "#ffb4ab", background: "rgba(147,0,10,0.1)", borderRadius: 4 }}>
                      <span className="material-symbols-outlined" style={{ fontSize: 32, display: "block", marginBottom: 8 }}>error</span>
                      <p style={{ fontSize: "0.875rem" }}>Failed to load combat story.</p>
                    </div>
                  ) : !combatStory && !annotations ? (
                    <div style={{ display: "flex", justifyContent: "center", padding: "2rem" }}>
                      <span className="material-symbols-outlined" style={{ color: "#353437", animation: "spin 1.5s linear infinite" }}>autorenew</span>
                    </div>
                  ) : detailedBlocks.length === 0 ? (
                    <div style={{ padding: "2rem", textAlign: "center", color: "#47464c", background: "#1b1b1d", borderRadius: 4 }}>
                      <span className="material-symbols-outlined" style={{ fontSize: 32, display: "block", marginBottom: 8 }}>auto_stories</span>
                      <p style={{ fontSize: "0.875rem" }}>No combat story generated for this session.</p>
                    </div>
                  ) : (
                    <div style={{ display: "flex", flexDirection: "column", gap: "0.6rem" }}>
                      {detailedBlocks.map((block, i) => (
                        <StoryBlockCard key={i} block={block} defaultOpen={i < 3} />
                      ))}
                    </div>
                  )}
                </div>
              )}
            </div>

            {/* ── Right column: session info ── */}
            <aside style={{ display: "flex", flexDirection: "column", gap: "1rem", position: "sticky", top: "5rem" }}>

              {/* Session meta */}
              <div style={{ background: "#1b1b1d", borderRadius: 4, padding: "1.25rem" }}>
                <h3 style={{ fontSize: "0.5625rem", fontFamily: "'Manrope', sans-serif", fontWeight: 800, textTransform: "uppercase", letterSpacing: "0.18em", color: "#87948c", marginBottom: "1rem" }}>
                  Session Info
                </h3>
                {[
                  { icon: "person",         label: "Author",   value: pub.authorName || "Unknown" },
                  { icon: "calendar_today", label: "Uploaded", value: pub.createdAt ? new Date(pub.createdAt).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" }) : "—" },
                  { icon: "circle",         label: "Status",   value: pub.status },
                  { icon: pub.published ? "public" : "lock", label: "Visibility", value: pub.published ? "Published" : "Private" },
                ].map(row => (
                  <div key={row.label} style={{ display: "flex", alignItems: "flex-start", gap: 10, padding: "0.6rem 0", borderBottom: "1px solid rgba(61,73,67,0.1)" }}>
                    <span className="material-symbols-outlined" style={{ fontSize: 14, color: "#68dbae", marginTop: 2 }}>{row.icon}</span>
                    <div>
                      <span style={{ display: "block", fontSize: "0.5625rem", fontFamily: "'Manrope', sans-serif", fontWeight: 800, textTransform: "uppercase", letterSpacing: "0.12em", color: "#47464c" }}>{row.label}</span>
                      <span style={{ fontSize: "0.8125rem", color: "#e5e1e4", fontWeight: 600 }}>{row.value}</span>
                    </div>
                  </div>
                ))}
              </div>

              {/* Tags */}
              {pub.tags?.length > 0 && (
                <div style={{ background: "#1b1b1d", borderRadius: 4, padding: "1.25rem" }}>
                  <h3 style={{ fontSize: "0.5625rem", fontFamily: "'Manrope', sans-serif", fontWeight: 800, textTransform: "uppercase", letterSpacing: "0.18em", color: "#87948c", marginBottom: "0.75rem" }}>
                    Tags
                  </h3>
                  <div style={{ display: "flex", flexWrap: "wrap", gap: 5 }}>
                    {pub.tags.map(t => (
                      <span key={t} style={{ fontSize: "0.5625rem", fontFamily: "'Manrope', sans-serif", fontWeight: 700, textTransform: "uppercase", letterSpacing: "0.08em", color: "#68dbae", background: "rgba(104,219,174,0.08)", border: "1px solid rgba(104,219,174,0.15)", padding: "0.25rem 0.5rem", borderRadius: 2 }}>
                        {t}
                      </span>
                    ))}
                  </div>
                </div>
              )}

              {/* Description */}
              <div style={{ background: "#1b1b1d", borderRadius: 4, padding: "1.25rem" }}>
                <h3 style={{ fontSize: "0.5625rem", fontFamily: "'Manrope', sans-serif", fontWeight: 800, textTransform: "uppercase", letterSpacing: "0.18em", color: "#87948c", marginBottom: "0.75rem" }}>
                  Notes
                </h3>
                <p style={{ fontSize: "0.8125rem", color: "#bccac1", lineHeight: 1.65 }}>
                  {pub.description || "No notes provided."}
                </p>
              </div>

              {/* Re-analyze button */}
              {isOwnPublication && pub.status === "COMPLETED" && (
                <button
                  onClick={() => startMutation.mutate()}
                  disabled={startMutation.isPending}
                  style={{ padding: "0.85rem", background: "#201f21", border: "1px solid rgba(61,73,67,0.3)", color: "#87948c", fontFamily: "'Manrope', sans-serif", fontWeight: 700, fontSize: "0.6875rem", textTransform: "uppercase", letterSpacing: "0.12em", borderRadius: 4, cursor: "pointer", display: "flex", alignItems: "center", justifyContent: "center", gap: 8 }}
                >
                  <span className="material-symbols-outlined" style={{ fontSize: 16 }}>refresh</span>
                  Re-run Analysis
                </button>
              )}
            </aside>
          </>
        )}
      </main>

      <style>{`@keyframes spin { to { transform: rotate(360deg); } }`}</style>

      {showEditModal && pub && (
        <EditModal
          pub={pub}
          story={detailedBlocks}
          onClose={() => setShowEditModal(false)}
          onSave={data => updateMutation.mutate(data)}
        />
      )}
    </div>
  );
}
