// Hosted-platform schema (Phase 4). Drizzle 0.45 API (see docs/notes/better-auth-drizzle.md).
//
// Every tenant-owned row carries org_id NOT NULL from day one, so org isolation is enforceable by a
// single WHERE on every data path. The auth tables (user/session/account/organization membership)
// are added by the better-auth CLI in a later slice; this file defines the run pipeline and a
// minimal `organization` table the auth adapter can adopt (its keys map to these tables).

import {
  index,
  integer,
  jsonb,
  pgEnum,
  pgTable,
  real,
  text,
  timestamp,
  uniqueIndex,
  uuid,
} from "drizzle-orm/pg-core";

import { newId } from "./id";

const tstz = (name: string) => timestamp(name, { withTimezone: true, mode: "date" });

export const runStatus = pgEnum("run_status", [
  "queued",
  "running",
  "succeeded",
  "failed",
  "blocked",
  "canceled",
]);
export const sourceKind = pgEnum("source_kind", ["bundled", "upload"]);

export const organizations = pgTable(
  "organization",
  {
    id: text("id")
      .primaryKey()
      .$defaultFn(() => newId("organization")),
    name: text("name").notNull(),
    slug: text("slug").notNull(),
    logo: text("logo"),
    metadata: text("metadata"),
    createdAt: tstz("created_at").notNull().defaultNow(),
  },
  (t) => [uniqueIndex("organization_slug_uidx").on(t.slug)],
);

export const projects = pgTable(
  "project",
  {
    id: text("id")
      .primaryKey()
      .$defaultFn(() => newId("project")),
    orgId: text("org_id")
      .notNull()
      .references(() => organizations.id, { onDelete: "cascade" }),
    name: text("name").notNull(),
    slug: text("slug").notNull(),
    createdAt: tstz("created_at").notNull().defaultNow(),
  },
  (t) => [uniqueIndex("project_org_slug_uidx").on(t.orgId, t.slug)],
);

export const runs = pgTable(
  "run",
  {
    id: uuid("id").primaryKey().defaultRandom(), // gen_random_uuid(): the worker never generates ids
    orgId: text("org_id")
      .notNull()
      .references(() => organizations.id, { onDelete: "cascade" }),
    projectId: text("project_id")
      .notNull()
      .references(() => projects.id, { onDelete: "cascade" }),
    status: runStatus("status").notNull().default("queued"),
    sourceKind: sourceKind("source_kind").notNull().default("bundled"),
    taskPath: text("task_path").notNull(), // bundled task path, or an extracted upload directory
    preset: text("preset").notNull().default("standard"),
    seed: integer("seed").notNull().default(7),
    engineVersion: text("engine_version"),
    verdict: text("verdict"),
    killRate: real("kill_rate"),
    costUsd: real("cost_usd"),
    report: jsonb("report").$type<Record<string, unknown>>(),
    publicCertId: text("public_cert_id"),
    error: text("error"),
    attempts: integer("attempts").notNull().default(0),
    leaseExpiresAt: tstz("lease_expires_at"), // a running run whose lease has passed is reclaimable
    createdBy: text("created_by"), // user id; FK added with the auth tables
    createdAt: tstz("created_at").notNull().defaultNow(),
    startedAt: tstz("started_at"),
    finishedAt: tstz("finished_at"),
  },
  (t) => [index("run_claim_idx").on(t.status, t.createdAt)],
);

export const findings = pgTable(
  "finding",
  {
    id: uuid("id").primaryKey().defaultRandom(),
    orgId: text("org_id")
      .notNull()
      .references(() => organizations.id, { onDelete: "cascade" }),
    runId: uuid("run_id")
      .notNull()
      .references(() => runs.id, { onDelete: "cascade" }),
    findingKey: text("finding_key").notNull(), // the engine's finding id (F-A-1, …)
    severity: text("severity").notNull(),
    attackClass: text("attack_class").notNull(),
    technique: text("technique").notNull(),
    title: text("title").notNull(),
    explanation: text("explanation").notNull(),
    distinguishingInput: text("distinguishing_input"),
    createdAt: tstz("created_at").notNull().defaultNow(),
  },
  (t) => [index("finding_run_idx").on(t.runId)],
);

export const certificates = pgTable(
  "certificate",
  {
    id: uuid("id").primaryKey().defaultRandom(),
    orgId: text("org_id")
      .notNull()
      .references(() => organizations.id, { onDelete: "cascade" }),
    runId: uuid("run_id").references(() => runs.id, { onDelete: "set null" }),
    publicId: text("public_id").notNull(),
    payload: jsonb("payload").$type<Record<string, unknown>>().notNull(),
    signature: text("signature").notNull(),
    publicJwk: jsonb("public_jwk").$type<Record<string, unknown>>().notNull(),
    createdAt: tstz("created_at").notNull().defaultNow(),
  },
  (t) => [uniqueIndex("certificate_public_id_uidx").on(t.publicId)],
);

export type Run = typeof runs.$inferSelect;
export type NewRun = typeof runs.$inferInsert;
export type Finding = typeof findings.$inferSelect;
export type Certificate = typeof certificates.$inferSelect;
