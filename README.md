# Validation Management Platform & Hybrid Knowledge Base Design
> **AI-Powered Validation Management Platform for Regulated Environments**

**Status:** Active / In Progress (Start: Aug 2026)  
**Role:** Data Architect (Relational Data Modeling, Document De-identification & AI Knowledge Base Data Design)  
**Current Progress:** Phase 1 - Relational Data Modeling (Completed) / Phase 2 - AI Knowledge Base & Retrieval Design (In Progress)

> **Notice & Disclaimer:**  
> - **WIP Project Notice:** This repository documents a corporate project that is currently under development (Work-in-Progress). The system architecture and detailed module implementations are continuously being updated, and some documents or sections may still be under construction.  
> - **Security & Dummy Data Disclaimer:** All example data, figures, identifiers, and source code samples in this repository and its technical documents are **dummy data**, processed or substituted for information security and confidentiality. No internal trade secrets, security data, or real customer information of the company are included.  
> - **Source Code Availability:** The source code of the platform services (Backend and AI) is a company asset and is not published. This repository publishes only the data model documents I designed ([Data Dictionary](docs/data-dictionary.md), [ERD Specifications](docs/erd-specifications.md), [Overall Data Structure](docs/erd-overview.md)) and the code of the [document de-identification pipeline](document-deidentification/) whose development I led. The structure and design of the unpublished parts can be explained on request.

---

## Project Executive Summary

This project builds an **AI-based Validation Management Platform** that complies with GMP and CSV (Computerized System Validation) regulations in the pharmaceutical and biotech domain and digitizes the entire Validation workflow, which had previously been fragmented.

The platform is designed to manage the **end-to-end Validation lifecycle** in a single system, from validation planning and pre-assessment through URS, design (FDS/DDS) and design qualification (DQ), functional risk assessment (FRA), qualification testing (IQ/OQ/PQ), deviation management, and the validation summary report (VSR).

External AI engineers develop the AI features with an LLM (OpenAI) and LangGraph, and I am responsible for designing the data of the entire platform and the data that the AI reads and writes. This portfolio focuses on the three areas I am responsible for:
- **Relational Data Modeling for Regulatory Compliance (RDBMS ERD)** `[Completed]`
- **De-identification Pipeline Preparing Deliverable Documents for the AI Knowledge Base (120,000 files)** `[Completed]`
- **Data Design of a Hybrid Retrieval Structure and Knowledge Base for AI-Based Audit Response and End-to-End Traceability** `[In Progress]`

---

## Tech Stack

| Category | Technologies |
| :--- | :--- |
| **Relational Database** | Amazon RDS (PostgreSQL) |
| **Backend** | Java, Spring Boot |
| **AI Service** | Python, FastAPI, LangGraph, OpenAI API |
| **Object Storage** | Amazon S3 |
| **Document Processing** | Python, PyMuPDF, lxml, OpenCV, RapidOCR (ONNX Runtime GPU), Office COM |
| **Languages** | Java, Python, SQL |

---

[![System Overview & Architecture](images/system-overview.png)](images/system-overview.png)

> The diagram above shows the target (To-Be) architecture of the platform. The implementation status of each component is indicated in the Architecture Summary below and the status labels of each section (Completed / In Progress / Planned).  
> Click the image to view it at full resolution.

## Architecture Summary
- **Validation Lifecycle** : End-to-end support for the entire process in a regulated (CSV) environment, from validation planning through URS, design, DQ, FRA, IQ/OQ/PQ, deviation management, and VSR
- **Core AI Audit & Traceability** : An audit response chatbot in which the AI queries platform data (requirements, risk assessments, tests, approval history) and presents the relevant evidence in response to questions from regulatory auditors, together with AI-generated drafts of deliverables and items
- **Compliance & Governance** : Audit Trail and history management built on database constraints and server-side validation, in line with 21 CFR Part 11 and ALCOA++ principles
- **Data Architecture** : 
  - **RDBMS (PostgreSQL)** : Management of Core Data, Audit Trail, and Source of Truth
  - **Object Storage (S3)** : Document Repository & Evidence Storage
  - **Vector DB · Graph DB (Planned)** : Semantic Search, End-to-End Lineage, and Impact/Dependency Analysis

---

## Key Technical Contributions & Engineering Design

### 1. End-to-End Relational Data Modeling & ERD Design (Completed)
Reflecting the complexity of a highly regulated domain, I personally designed the PostgreSQL schema of 86 tables across 14 business areas, from conceptual modeling to logical and physical ERD design. Each time the requirements changed, I reported the design to the project members and the PM, incorporated their feedback, and revised it several times.

- **Regulatory Compliance Schema Design:** Designed to enforce 21 CFR Part 11 (electronic signatures and audit trails) and ALCOA++ principles through both database constraints (PK, FK, CHECK, UNIQUE) and server-side validation rules. An electronic signature preserves the signed content together with the target revision, and audit trail records are never modified; only new records are appended.
- **Revision-Pinned Traceability:** Designed so that trace links between requirements (URS), design, risk assessment (FRA), and test items (IQ/OQ/PQ) point to the exact revision at the time of linking. Past approval evidence does not change when a new revision is created, and each requirement is linked to the regulatory clause it is based on, together with that clause's edition.
- **AI Output Provenance:** Drafts generated by AI do not immediately become official deliverables. Generation, user selection, and application to business records are managed as separate states, and the origin of each item, whether written directly or taken from an AI draft, is recorded.
- **Design Trade-off:** Polymorphic references were used to link revisions of many kinds of deliverables to each other. As a result, referential integrity must be validated in the application layer rather than by database foreign keys. To compensate, I defined rules under which the server checks the target table, primary key, and revision at every save, submission, and approval.

#### Data Model Documents
- [Data Dictionary](docs/data-dictionary.md) — columns, constraints, and business rules of the 86 tables
- [ERD Specifications](docs/erd-specifications.md) — table relationships in each of the 14 business areas
- [Overall Data Structure](docs/erd-overview.md) — overall structure across areas

---

### 2. AI Knowledge Base Preparation (In Progress)
I am preparing the knowledge base that the AI will use for retrieval and for generating document drafts. The first step, de-identification of the deliverable documents, has been completed.

- **Document De-identification (Completed):** So that external AI engineers could use the deliverables written by the in-house GMP and CSV teams across 119 CSV projects (121,586 Office, PDF, image, and archive files; 466GB), I built a local automated pipeline that replaces identifying information with pseudonyms or masks it. After duplicates and earlier versions were excluded, 87,948 files passed verification and were retained in the output.
  - **Consistent Pseudonymization:** Different spellings of the same entity (Korean, English, abbreviations) are mapped to a single pseudonym, so that relationships within documents, such as "Person A wrote it and Person B reviewed it," remain intact after de-identification.
  - **Format-Preserving Processing:** The original format and layout were preserved by editing Office XML directly, redacting PDFs, and masking text that OCR found inside images.
  - **Render-Level Verification:** In addition to text checks, the pages rendered by Office were OCR-checked and compared against the originals. Only files that passed were retained in the output; files that never passed were recorded as unprocessed together with the reason.
  - **On-Premise, AI-Assisted Engineering:** All document processing took place only on the local PC. An AI coding agent wrote the rules and code, operated the pipeline, reviewed the replacement map of each project, and analyzed the causes of verification failures; it did not read the documents one by one. Processing and exhaustive verification of the 120,000 files were carried out by code on local PC resources.
  - Detailed documentation: [De-identification pipeline (design, techniques, verification, limitations)](document-deidentification/)
- **Vector Indexing (Planned, with AI engineers):** The de-identified documents will be parsed and embedded in chunks and loaded into pgvector. This will enable context retrieval based on meaning (semantic search) going beyond simple keyword matching.

---

### 3. Validity-Aware Hybrid Retrieval for Regulatory Audit (In Progress)
In a regulatory audit, the evidence presented by the AI must be "documents that are currently valid and approved," not "documents similar to the question." Together with the AI engineers, I am designing a retrieval structure that allows the AI to find the relevant documents and trace their approval history in response to auditors' questions.

- **Problem:** Retired earlier versions, unapproved drafts, and replaced risk assessments are semantically very close to a question. If evidence is selected by semantic similarity alone, evidence that cannot be used in an audit rises to the top.
- **Current Baseline:** The current audit response chatbot works by having the LLM select and call predefined query APIs (URS, FRA, phase-specific documents, etc.). It is accurate for structured questions but limited when it comes to unstructured document content or multi-hop questions ("Through which risk assessments and tests was this requirement approved?").
- **Approach (in design):** The design uses the revision-pinned trace links and approval states of the relational schema from Section 1 as constraints in the retrieval stage: candidates are found by semantic search, and invalid evidence is filtered out before it is passed to the AI.
- **Next Step (planned):** Add an approval-lineage graph model (Graph DB) that can directly follow the path from requirement → risk assessment → test → approval.
- **Evaluation Plan:** Using real audit-question scenarios, compare the current approach (API calls), semantic search alone, and the approach combined with validity constraints. The metrics are evidence accuracy and the "invalid-evidence citation rate."
