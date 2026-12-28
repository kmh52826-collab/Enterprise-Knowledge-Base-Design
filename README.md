# Validation Management Platform: Regulated Data Architecture and AI Services
> **AI-Powered Validation Management Platform for Regulated Environments**

**Period:** Aug 2026 – Dec 2026  
**Role:** Data Architect & AI Workstream Lead (Relational Data Modeling, Document De-identification, AI Service Direction and Data Design)  

> **Notice & Disclaimer:**  
> - **Security & Dummy Data Disclaimer:** All example data, figures, identifiers, and source code samples in this repository and its technical documents are **dummy data**, processed or substituted for information security and confidentiality. No internal trade secrets, security data, or real customer information of the company are included.  
> - **Source Code Availability:** The source code of the platform services (Backend and AI) is a company asset and is not published; I am glad to explain it in more detail on request. This repository publishes three things:
>   - **Data model documents:** [Data Dictionary](docs/data-dictionary.md), which links to the ERD Specifications and the Overall Data Structure.
>   - **Document de-identification pipeline:** [pipeline code](document-deidentification/) that located identifying information in 120,000 project deliverables and replaced it with pseudonyms or masked it, published with its design and verification documents.
>   - **AI services design document:** [AI Services](docs/ai-services.md), which describes structure and design without source code.

---

## Project Executive Summary

This project built an **AI-based Validation Management Platform** that complies with GMP and CSV (Computerized System Validation) regulations in the pharmaceutical and biotech domain and digitizes the entire validation workflow, which had previously been fragmented.

The platform manages the **end-to-end validation lifecycle** in a single system, from validation planning and pre-assessment through URS, design (FDS/DDS) and design qualification (DQ), functional risk assessment (FRA), qualification testing (IQ/OQ/PQ), deviation management, and the validation summary report (VSR).

I designed the data model of the entire platform, including the data that the AI services read and write, and led the AI workstream with two external AI engineers (OpenAI API, LangGraph). This portfolio focuses on four areas:
- **Relational Data Modeling for Regulatory Compliance (RDBMS ERD, 84 tables)**
- **De-identification Pipeline Preparing Deliverable Documents for the AI Knowledge Base (120,000 files)**
- **AI Services for Validation Documents and Audit Response, and Their Data Design**
- **Research Direction: Validity-Aware Hybrid Retrieval for Regulatory Audit**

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

> The diagram above shows the platform architecture. The dashed area (validity-aware hybrid retrieval) was not built in this project; it is the research direction described in Section 4.  
> Click the image to view it at full resolution.

## Architecture Summary
- **Validation Lifecycle** : End-to-end support for the entire process in a regulated (CSV) environment, from validation planning through URS, design, DQ, FRA, IQ/OQ/PQ, deviation management, and VSR
- **Core AI Audit & Traceability** : AI-generated drafts of 10 deliverable types and 6 item types, section translation, and an audit response chatbot in which the AI queries platform data (requirements, risk assessments, tests, approval history) in response to questions from regulatory auditors and cites the records it used
- **Compliance & Governance** : Audit Trail and history management built on database constraints and server-side validation, in line with 21 CFR Part 11 and ALCOA++ principles
- **Data Architecture** : 
  - **RDBMS (PostgreSQL)** : Management of Core Data, Audit Trail, and Source of Truth
  - **Object Storage (S3)** : Document Repository & Evidence Storage
  - **Validity-Aware Hybrid Retrieval (Research Direction, Section 4)** : Semantic Search (pgvector) with validity filtering in the same PostgreSQL database, and a Lineage Graph Model over the trace links

---

## Key Technical Contributions & Engineering Design

### 1. End-to-End Relational Data Modeling & ERD Design
Reflecting the complexity of a highly regulated domain, I personally designed the PostgreSQL schema of 84 tables across 14 business areas (1,365 columns; 629 constraints and business validation rules), from conceptual modeling to logical and physical ERD design. Each time the requirements changed, I reported the design to the project members and the PM, incorporated their feedback, and revised it several times.

- **Single Source of Truth for Development:** The development team implemented the database from this data dictionary through versioned schema migrations. During development, I checked change requests from the development team (for example, a new table for SSO login requests) against the business rules, incorporated them into the dictionary and the ERD, and shared the updates; in this way, the documents and the implemented schema were kept aligned.
- **Regulatory Compliance Schema Design:** Designed to enforce 21 CFR Part 11 (electronic signatures and audit trails) and ALCOA++ principles through both database constraints (PK, FK, CHECK, UNIQUE) and server-side validation rules. An electronic signature preserves the signed content together with the target revision, and audit trail records are never modified; only new records are appended.
- **Revision-Pinned Traceability:** Designed so that trace links between requirements (URS), design, risk assessment (FRA), and test items (IQ/OQ/PQ) point to the exact revision at the time of linking. Past approval evidence does not change when a new revision is created, and each requirement is linked to the regulatory clause it is based on, together with that clause's edition.
- **AI Output Provenance:** Drafts generated by AI do not immediately become official deliverables. Generation, user adoption, and application to business records are recorded separately, along with the business revision to which a draft was applied, and each requirement, risk scenario, and test item records its origin (manual entry, library, system package, or AI draft).
- **Design Trade-off:** Polymorphic references were used to link revisions of many kinds of deliverables to each other. As a result, referential integrity must be validated in the application layer rather than by database foreign keys. To compensate, I defined rules under which the server checks the target table, primary key, and revision at every save, submission, and approval.

#### Data Model Documents
- [Data Dictionary](docs/data-dictionary.md) — columns, constraints, and business rules of the 84 tables. It also links to the table relationships in each of the 14 business areas (ERD Specifications) and the overall structure across areas (Overall Data Structure).

---

### 2. Document De-identification for the AI Knowledge Base
So that external AI engineers could use the deliverables written by the in-house GMP and CSV teams across 119 CSV projects (121,586 Office, PDF, image, and archive files; 466GB), I built a local automated pipeline that replaces identifying information with pseudonyms or masks it. After duplicates and earlier versions were excluded, 87,948 files passed verification and were retained in the output.

- **Consistent Pseudonymization:** Different spellings of the same entity (Korean, English, abbreviations) are mapped to a single pseudonym, so that relationships within documents, such as "Person A wrote it and Person B reviewed it," remain intact after de-identification.
- **Format-Preserving Processing:** The original format and layout were preserved by editing Office XML directly, redacting PDFs, and masking text that OCR found inside images.
- **Render-Level Verification:** In addition to text checks, the pages rendered by Office were OCR-checked and compared against the originals. Only files that passed were retained in the output; files that never passed were recorded as unprocessed together with the reason.
- **On-Premise, AI-Assisted Engineering:** All document processing took place only on the local PC. An AI coding agent wrote the rules and code, operated the pipeline, reviewed the replacement map of each project, and analyzed the causes of verification failures; it did not read the documents one by one. Processing and exhaustive verification of the 120,000 files were carried out by code on local PC resources.
- Detailed documentation: [De-identification pipeline (design, techniques, verification, limitations)](document-deidentification/)

---

### 3. AI Services for Validation Documents and Audit Response
I led the development of the platform's AI services with two external AI engineers: I set the direction and the tasks, reviewed their work and gave feedback, designed the data the services read and write, and consolidated the results so that the services can be operated and maintained after the engineers leave. The services run in a separate Python service (FastAPI, LangGraph) that the backend calls and consist of four parts:

- **Document Generation (10 types):** Writes each section of a deliverable (VP, VA, QIA, URS, FDS, FRA, DQ, IQ, OQ, PQ) from project and system information, regulatory clauses, and, for stages that have items, the confirmed items of that stage. Confirmed items are inserted into the document tables unchanged; the model writes only the surrounding text.
- **Item Generation (6 types):** Proposes drafts of URS requirements, FRA risk scenarios (with severity, occurrence, and detectability scores), IQ/OQ/PQ test procedures, and answers to the 10 QIA questions. The model is not asked for risk class or priority; code computes them from the scores using the risk assessment calculation rules defined in the data dictionary.
- **Translation:** Translates document sections and rejects any translation in which the number of masking tokens differs from the source.
- **Audit Response Chatbot:** An agent that chooses among 14 lookup tools over the platform database, streams its answer, and cites only records it actually retrieved.

[![AI Services Overview](images/ai/ai-overview.png)](images/ai/ai-overview.png)

> The backend is the only caller of the AI service: it submits generation and translation jobs, receives the results by callback, and relays chatbot questions and streamed answers.

Design choices that make generative AI usable in a regulated workflow:
- **Human in the loop:** AI output is stored as a draft. It becomes a business record only after a user adopts and applies it; the record keeps its AI origin and can be traced back to the job, model, and prompt version that produced it.
- **Checked structured output:** Every model response must follow a JSON contract that code validates; if the check fails, the request is sent to the model again with the reason, up to three attempts per call.
- **Grounded citations:** The chatbot's citations are taken only from records collected from tool results; the model merely selects among them, so it cannot invent an identifier.
- **Privacy:** In generation and translation jobs, names and company names are replaced with masking tokens before the text reaches the model and restored after the result returns. In chatbot answers, email addresses, phone numbers, and resident registration numbers are masked, and requests through the Responses API are sent with provider-side storage turned off.
- Detailed documentation: [AI services (architecture, data flow, reliability, data model)](docs/ai-services.md)

---

### 4. Research Direction: Validity-Aware Hybrid Retrieval for Regulatory Audit
In a regulatory audit, the evidence presented by the AI must be "documents that are currently valid and approved," not "documents similar to the question." This section describes a research direction that follows from the data model in Section 1, the de-identified corpus in Section 2, and the chatbot in Section 3; it was not built in this project.

- **Problem:** Retired earlier versions, unapproved drafts, and replaced risk assessments are semantically very close to a question. If evidence is selected by semantic similarity alone, evidence that cannot be used in an audit rises to the top.
- **Current Baseline:** The audit response chatbot built in this project has the LLM select and call 14 predefined lookup tools over the relational database. It is accurate for structured questions, such as which designs and tests are linked to a requirement, but it has two limits.
  - **Search scope:** Keyword search covers only requirement, risk assessment, and test items; document bodies must be opened and read one section at a time. Lookups cover the platform records of the current project, and the de-identified corpus from Section 2 is not searchable.
  - **Validity:** Lookups return the latest revision together with its approval status, and linked designs and tests are shown at their latest revision rather than the revision that was linked. No step restricts evidence to approved revisions.
- **Approach:** Embed the de-identified documents chunk by chunk in the same PostgreSQL database (pgvector), find candidates by semantic search, and filter out invalid evidence with the revision-pinned trace links and approval states of the relational schema before it reaches the AI. Because no separate store is added, the evidence keeps a single source of truth.
- **Lineage Model:** The path from requirement → risk assessment → test → approval is already stored as relational data (trace links and approval records). Compare whether a lineage model that traverses this path as a graph answers multi-hop and impact-analysis questions better than SQL lookups, and consider a separate graph store only if that benefit is shown.
- **Evaluation Plan:** Using real audit-question scenarios, compare the current approach (lookup tools), semantic search alone, and the approach combined with validity constraints. The metrics are evidence accuracy and the "invalid-evidence citation rate."
