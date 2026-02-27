MLO Copilot — System Architecture
Overview

MLO Copilot is a Strategic Deal Structuring Co-Pilot for mortgage brokers.

It is decision support software, not underwriting software.

Core principles:

Structured scenario logging

Transparent DTI/LTV calculations

Guideline-backed answers with citations

Case outcome feedback loop

Multi-tenant safe

No raw guideline document storage

System Goals

Help MLOs structure deals intelligently

Surface missing inputs and red flags early

Provide citation-backed guideline answers

Log structured case data for future intelligence

Build a “Similar Past Cases” layer over time

Tech Stack

Backend: FastAPI (Python)

Database: DynamoDB

Vector Search: Pinecone + OpenSearch (pluggable)

Auth: TBD (JWT / Cognito / etc.)

Frontend: Web App (Wizard + Chat Panel)

High-Level Flow

Loan Officer
→ Intake Wizard
→ Case Service (Dynamo)
→ Calculation Service
→ RAG Service
→ Snapshot Generator
→ Case Log + Events
→ Outcome Update
→ Insights Layer (future)

Core Services
1. Case Service

Responsible for:

Creating cases

Updating intake data

Logging events

Updating outcomes

Returning case summaries

This is the system of record.

2. Calculation Service

Stateless logic service.

Calculates:

LTV

CLTV

Front DTI

Back DTI

Basic risk flags

Rules:

Show math used for calculations

If inputs missing, return missing_inputs[]

Never make underwriting decisions

3. RAG Service

Pluggable retrieval layer.

Supports:

Pinecone (semantic search)

OpenSearch (hybrid / keyword search)

Returns:

answer

citations[]

retrieval_confidence

missing_inputs[]

Never stores full documents in Dynamo.

4. Snapshot Service

Generates:

Prequal Snapshot

Suggested directions

Questions to ask next

Document checklist

Risk flags

Guideline citations

This is the broker-facing output layer.

DynamoDB Design

Single table: mlo_cases

Partition Key (PK)
TENANT#{tenant_id}
Sort Key (SK)

Different item types:

CASE#{case_id}

EVENT#{case_id}#{timestamp_iso}

OUTCOME#{case_id}#{timestamp_iso}

Item Types
Case Item (Latest State)

Contains:

status

deal

borrowers

income

assets

liabilities

property

calculations

risk_flags

copilot suggestions

human_decision

updated_at

This is the current snapshot.

Event Item (Audit Trail)

Contains:

event_type

actor

diff_summary

trace_id

timestamp

Used for:

Audit trail

Debugging

Compliance review

Historical analysis

Outcome Item

Contains:

aus result

decision

conditions

denial reasons

final lender

closed_date

Used for:

Reinforcement learning

Similar case comparison

Required GSIs
GSI1 — Case Lookup by ID

Allows direct lookup by case_id.

GSI2 — Pipeline View

PK:

TENANT#{tenant_id}#STATUS#{status}

SK:

updated_at

Used for:

Open pipeline

Stalled cases

Approved cases

GSI3 — Cases by User

PK:

TENANT#{tenant_id}#USER#{user_id}

SK:

created_at

Used for:

“My cases”

Performance tracking

Citation Storage Model

Each citation object contains:

doc_id

source_type

section

snippet

snippet_hash (sha256)

retrieval_confidence

retriever_backend

retrieved_at

Never store:

Full PDFs

Full guideline documents

Guardrails

The system must:

Label outputs as "Decision Support Only"

Never provide underwriting approval

Flag missing required inputs

Cite guidelines for rule-like claims

Avoid prohibited basis reasoning (ECOA compliance)

API Endpoints (MVP)

POST /cases
GET /cases/{id}
PATCH /cases/{id}
POST /cases/{id}/calculate
POST /cases/{id}/guidelines/query
POST /cases/{id}/snapshot
POST /cases/{id}/outcome

Multi-Tenant Model

All data partitioned by:

TENANT#{tenant_id}

No cross-tenant queries allowed.

All endpoints must validate:

user belongs to tenant

user role permissions

Phase Roadmap
Phase 0 — Logging

Structured intake

DTI/LTV

Snapshot

Outcome updates

Phase 1 — Similar Cases

Compare by:

Income type

Credit band

LTV band

DTI band

Property type

Show outcome patterns

Phase 2 — Playbook Intelligence

Common denial reasons by profile

Common condition patterns

Lender preference patterns

Design Philosophy

MLO Copilot is:

Transparent

Structured

Explainable

Audit-friendly

Incrementally intelligent

It is not:

An automated underwriter

A replacement for broker judgment

A document storage platform

Long-Term Vision

Every logged case becomes structured intelligence.

Over time:

The system learns patterns

Brokers gain memory advantage

Deal structuring improves

Risk surfaces earlier

Closing ratios increase