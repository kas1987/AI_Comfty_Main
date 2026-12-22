export type Flag = {
  path: string;
  severity: "p0" | "p1" | "p2" | "p3" | string;
  reason: string;
};

export type AuthorPhoto = {
  name: string;
  url: string;
  kind: "image" | "video" | "unknown" | string;
};

export type PhotoSet = {
  thumbnail: string | null;
  author: AuthorPhoto[];
};

export type RosterItem = {
  slug: string;
  name: string;
  age_years: number | null;
  residence: string;
  review_status: string;
  priority: string;
  flag_count: number;
  flags: Flag[];
  thumbnail: string | null;
  author_count: number;
  personality: string;
};

export type AnalysisPass = {
  pass_id: string;
  kind: string;
  source: string;
  status: string;
  finding: Record<string, unknown>;
};

export type AnalysisHistory = {
  schema: string;
  slug: string;
  canon_overwrite: boolean;
  review_status_unchanged: boolean;
  passes: AnalysisPass[];
};

export type ProfilePayload = {
  profile: Record<string, unknown>;
  flags: Flag[];
  priority: string;
  photos: PhotoSet;
  analysis?: AnalysisHistory | null;
};
