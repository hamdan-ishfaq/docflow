CREATE TABLE "action_runs" (
	"id" serial PRIMARY KEY NOT NULL,
	"proposal_id" integer NOT NULL,
	"result" text NOT NULL,
	"simulated" boolean DEFAULT true NOT NULL,
	"ran_at" timestamp with time zone DEFAULT now() NOT NULL
);
--> statement-breakpoint
CREATE TABLE "answer_cache" (
	"key" text PRIMARY KEY NOT NULL,
	"value" jsonb NOT NULL,
	"created_at" timestamp with time zone DEFAULT now() NOT NULL
);
--> statement-breakpoint
CREATE TABLE "audit_log" (
	"id" serial PRIMARY KEY NOT NULL,
	"proposal_id" integer NOT NULL,
	"visitor_id" text NOT NULL,
	"entry" text NOT NULL,
	"at" timestamp with time zone DEFAULT now() NOT NULL
);
--> statement-breakpoint
CREATE TABLE "config_advice" (
	"spend_area" text NOT NULL,
	"flow" text NOT NULL,
	"items" integer NOT NULL,
	"blocked_items" integer NOT NULL,
	"median_days_blocked" real,
	"paid_before_gr" integer NOT NULL,
	"block_rate_pct" real NOT NULL,
	"tolerance_advice" text,
	"gr_iv_advice" text,
	CONSTRAINT "config_advice_spend_area_flow_pk" PRIMARY KEY("spend_area","flow")
);
--> statement-breakpoint
CREATE TABLE "decisions" (
	"id" serial PRIMARY KEY NOT NULL,
	"proposal_id" integer NOT NULL,
	"decision" text NOT NULL,
	"idempotency_key" text NOT NULL,
	"decided_at" timestamp with time zone DEFAULT now() NOT NULL
);
--> statement-breakpoint
CREATE TABLE "events" (
	"event_id" integer PRIMARY KEY NOT NULL,
	"case_id" text NOT NULL,
	"seq" integer NOT NULL,
	"ts" timestamp with time zone NOT NULL,
	"activity" text NOT NULL,
	"event_class" text NOT NULL,
	"tx" text NOT NULL,
	"user_id" text NOT NULL,
	"user_kind" text NOT NULL,
	"is_suspect_ts" boolean NOT NULL
);
--> statement-breakpoint
CREATE TABLE "evidence" (
	"case_id" text NOT NULL,
	"event_id" integer NOT NULL,
	"code" text NOT NULL,
	CONSTRAINT "evidence_case_id_event_id_code_pk" PRIMARY KEY("case_id","event_id","code")
);
--> statement-breakpoint
CREATE TABLE "item_flags" (
	"case_id" text NOT NULL,
	"code" text NOT NULL,
	"kind" text NOT NULL,
	CONSTRAINT "item_flags_case_id_code_pk" PRIMARY KEY("case_id","code")
);
--> statement-breakpoint
CREATE TABLE "items" (
	"case_id" text PRIMARY KEY NOT NULL,
	"ebeln" text NOT NULL,
	"ebelp" text NOT NULL,
	"company" text NOT NULL,
	"vendor" text NOT NULL,
	"vendor_name" text NOT NULL,
	"spend_area" text NOT NULL,
	"month" text NOT NULL,
	"flow" text NOT NULL,
	"status" text NOT NULL,
	"reason_code" text NOT NULL,
	"flag_codes" text[] NOT NULL,
	"is_touchless" boolean NOT NULL,
	"invoice_to_clear_days" real,
	"invoiced_at" timestamp with time zone,
	"blocked_days" real,
	"event_count" integer NOT NULL
);
--> statement-breakpoint
CREATE TABLE "meta" (
	"key" text PRIMARY KEY NOT NULL,
	"value" jsonb NOT NULL
);
--> statement-breakpoint
CREATE TABLE "proposals" (
	"id" serial PRIMARY KEY NOT NULL,
	"visitor_id" text NOT NULL,
	"case_id" text NOT NULL,
	"action" text NOT NULL,
	"rationale" text NOT NULL,
	"event_ids" integer[] NOT NULL,
	"source" text NOT NULL,
	"created_at" timestamp with time zone DEFAULT now() NOT NULL
);
--> statement-breakpoint
CREATE TABLE "usage_counters" (
	"bucket" text NOT NULL,
	"key" text NOT NULL,
	"count" integer NOT NULL,
	CONSTRAINT "usage_counters_bucket_key_pk" PRIMARY KEY("bucket","key")
);
--> statement-breakpoint
ALTER TABLE "action_runs" ADD CONSTRAINT "action_runs_proposal_id_proposals_id_fk" FOREIGN KEY ("proposal_id") REFERENCES "public"."proposals"("id") ON DELETE no action ON UPDATE no action;--> statement-breakpoint
ALTER TABLE "audit_log" ADD CONSTRAINT "audit_log_proposal_id_proposals_id_fk" FOREIGN KEY ("proposal_id") REFERENCES "public"."proposals"("id") ON DELETE no action ON UPDATE no action;--> statement-breakpoint
ALTER TABLE "decisions" ADD CONSTRAINT "decisions_proposal_id_proposals_id_fk" FOREIGN KEY ("proposal_id") REFERENCES "public"."proposals"("id") ON DELETE no action ON UPDATE no action;--> statement-breakpoint
ALTER TABLE "events" ADD CONSTRAINT "events_case_id_items_case_id_fk" FOREIGN KEY ("case_id") REFERENCES "public"."items"("case_id") ON DELETE no action ON UPDATE no action;--> statement-breakpoint
ALTER TABLE "proposals" ADD CONSTRAINT "proposals_case_id_items_case_id_fk" FOREIGN KEY ("case_id") REFERENCES "public"."items"("case_id") ON DELETE no action ON UPDATE no action;--> statement-breakpoint
CREATE UNIQUE INDEX "action_runs_proposal_idx" ON "action_runs" USING btree ("proposal_id");--> statement-breakpoint
CREATE UNIQUE INDEX "decisions_proposal_idx" ON "decisions" USING btree ("proposal_id");--> statement-breakpoint
CREATE UNIQUE INDEX "decisions_key_idx" ON "decisions" USING btree ("idempotency_key");--> statement-breakpoint
CREATE INDEX "events_case_idx" ON "events" USING btree ("case_id");--> statement-breakpoint
CREATE INDEX "items_status_idx" ON "items" USING btree ("status");--> statement-breakpoint
CREATE INDEX "items_vendor_idx" ON "items" USING btree ("vendor");--> statement-breakpoint
CREATE INDEX "items_area_idx" ON "items" USING btree ("spend_area");--> statement-breakpoint
CREATE UNIQUE INDEX "proposals_once_idx" ON "proposals" USING btree ("visitor_id","case_id","action");