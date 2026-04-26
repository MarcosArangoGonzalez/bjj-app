export type PracticeType = "gi" | "nogi";

const TAG_ALIASES: Record<string, string> = {
  "no_gi": "nogi",
  "rnc": "rear_naked_choke",
  "sidecontrol": "side_control",
  "backcontrol": "back_control",
  "ankle_lock": "straight_foot_lock",
  "straight_ankle_lock": "straight_foot_lock",
};

export function normalizeTag(tag: string): string {
  const normalized = tag
    .trim()
    .toLowerCase()
    .replace(/[\s-]+/g, "_")
    .replace(/[^a-z0-9_]/g, "")
    .replace(/_{2,}/g, "_")
    .replace(/^_+|_+$/g, "");

  return TAG_ALIASES[normalized] ?? normalized;
}

export function splitMetadataTags(tags: string[]): {
  practiceTypes: PracticeType[];
  freeTags: string[];
} {
  const practiceTypes: PracticeType[] = [];
  const freeTags: string[] = [];

  for (const rawTag of tags) {
    const normalized = normalizeTag(rawTag);
    if (!normalized) {
      continue;
    }
    if (normalized === "gi" || normalized === "nogi") {
      if (!practiceTypes.includes(normalized)) {
        practiceTypes.push(normalized);
      }
      continue;
    }
    if (!freeTags.includes(normalized)) {
      freeTags.push(normalized);
    }
  }

  return { practiceTypes, freeTags };
}

export function buildPublicationTags(practiceTypes: PracticeType[], tags: string[]): string[] {
  const canonical = new Set<string>();
  for (const practiceType of practiceTypes) {
    canonical.add(practiceType);
  }
  for (const rawTag of tags) {
    const normalized = normalizeTag(rawTag);
    if (!normalized || normalized === "gi" || normalized === "nogi") {
      continue;
    }
    canonical.add(normalized);
  }
  return Array.from(canonical);
}
