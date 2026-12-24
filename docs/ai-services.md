# AI Services: Architecture and Data Design

This document describes the AI services of the validation management platform: what they produce, how a request flows through the system, how the output is checked, and how it enters regulated records. I led this work with two external AI engineers, setting the direction, reviewing their work, and designing the data the services read and write ([Section 8](#8-data-model-how-ai-output-enters-regulated-records)).

> The source code, prompts, and configuration values are company assets and are not published. This document describes structure and design only. Examples are illustrative.

## Contents
1. [Overview](#1-overview)
2. [Common Architecture: Asynchronous Jobs with Callbacks](#2-common-architecture-asynchronous-jobs-with-callbacks)
3. [Document Generation](#3-document-generation)
4. [Item Generation](#4-item-generation)
5. [Translation](#5-translation)
6. [Audit Response Chatbot](#6-audit-response-chatbot)
7. [Reliability and Versioning](#7-reliability-and-versioning)
8. [Data Model: How AI Output Enters Regulated Records](#8-data-model-how-ai-output-enters-regulated-records)
9. [Limitations and Next Steps](#9-limitations-and-next-steps)

---

## 1. Overview

The AI services run in a separate Python service (FastAPI, LangGraph) behind the backend (Java, Spring Boot). The web client does not call the AI service directly. There are four services with 18 functions in total.

[![AI services overview: the backend submits document, item, and translation jobs to the AI service and receives callbacks; chatbot questions and streamed answers also pass through the backend](../images/ai/ai-overview.png)](../images/ai/ai-overview.png)

| Service | What it produces | Main inputs | Stored as |
|---|---|---|---|
| Document generation (10) | Section text of VP, VA, QIA, URS, FDS, FRA, DQ, IQ, OQ, PQ | Table of contents, project and system information, regulatory clauses, confirmed items of the stage | `DOCUMENT_SECTION` result items |
| Item generation (6) | Draft URS requirements, FRA risk scenarios, IQ/OQ/PQ tests, QIA answers | Project and system information, stage inputs chosen on the screen, the user's request | `REQUIREMENT`, `FRA_SCENARIO`, `IQ_TEST`, `OQ_TEST`, `PQ_TEST`, `QIA_ANSWER` result items |
| Translation (1) | Translated section titles and bodies | Sections of a document | `SECTION_TRANSLATION` result items |
| Audit response chatbot (1) | A streamed answer with citations | Question, earlier turns of the conversation, project | Chat messages and citations |

Two principles shape all four services:
- **The model proposes; people decide.** Every output is a draft or an answer with evidence. Adoption, application, approval, and the GxP decision stay with users.
- **The relational database is the source of truth.** The AI reads platform data through the backend and writes nothing directly; the backend stores every result with its provenance.

---

## 2. Common Architecture: Asynchronous Jobs with Callbacks

Document generation, item generation, and translation follow the same path. Generating a document can take minutes, so the backend does not wait on an open request: it submits a job, receives an immediate acknowledgment, and gets the result later through a callback.

[![Asynchronous job sequence: the backend masks names and creates the job; the AI service checks the token and input, accepts or rejects at once, calls the LLM under code checks, and returns a COMPLETED or FAILED callback](../images/ai/async-job-flow.png)](../images/ai/async-job-flow.png)

- **Before a job exists:** The AI service checks the service token and the input format. A request that fails is rejected immediately, and no job or callback is created.
- **While a job runs:** A job runner executes a limited number of jobs at once, each with a time limit. A job that exceeds the time limit, or that is still running when the service shuts down normally, is reported back as FAILED with an error code.
- **The callback:** It carries the one-time token received with the job, so the backend can confirm that the result belongs to the job it created. Delivery is retried at increasing intervals and stops when a client error is returned.

---

## 3. Document Generation

Ten deliverable types are generated section by section: VP, VA, QIA, URS, FDS, FRA, DQ, IQ, OQ, and PQ. VP, VA, FDS, and DQ have no item-generation step, so their documents are written from project, system, and regulatory information alone.

[![Document generation: the table of contents, project and system information, regulatory clauses, and confirmed items feed section writing; a section that fails the code checks is generated again, and confirmed items are inserted unchanged](../images/ai/document-generation.png)](../images/ai/document-generation.png)

- **Only the requested sections:** The service writes only the sections in the table of contents it receives, in that order, and does not add default sections.
- **Confirmed items stay unchanged:** Items that users have already confirmed in the stage (for example, the URS requirements) are inserted into the document tables as they are. The model writes the surrounding text and does not rewrite confirmed content.
- **Masking tokens are preserved:** If the output contains a masking token that was not in the input, or a changed form of one, the section is generated again.

---

## 4. Item Generation

Six stages have item generation. Each returns drafts in a versioned JSON envelope that the backend stores as is.

[![Item generation by stage: the steps for URS, FRA, IQ/PQ, OQ, and QIA, and whether each step is a model call or code](../images/ai/item-generation.png)](../images/ai/item-generation.png)

| Stage | Draft produced | Notes |
|---|---|---|
| URS | Requirement sentences under the selected system category | Sentence-level checks (for example, the expected sentence ending in Korean requirements) raise warnings |
| FRA | Risk scenarios with severity, occurrence, and detectability | Scenario generation and scoring are separate calls. The model is not asked for risk class, risk priority, or the related values; code computes them from the scores using the risk assessment calculation rules in the data dictionary |
| IQ / PQ | Test items with step-by-step procedures | The number of procedures per test is capped |
| OQ | Test items with step-by-step procedures | The service first chooses the test type, then generates the test using reference examples of that type, under the same cap |
| QIA | O/X answers to the 10 GxP impact questions for one process | One call to the provider's decision API answers all ten questions and returns a probability for each. A missing or refused answer is an error, not a default X. The GxP decision itself is computed by the platform's judgment rule from the answers the user applies, not by the model |

---

## 5. Translation

Translation works on document sections (title and body). Because the input contains masking tokens, the output must contain the same number of tokens; if it does not, the section is requested again, with at most three attempts in total.

[![Translation loop: a translation is accepted only if it has the same number of masking tokens as the source, with at most 3 attempts](../images/ai/translation-check.png)](../images/ai/translation-check.png)

---

## 6. Audit Response Chatbot

The chatbot answers an auditor's or a user's question about one project. Unlike the other services, it streams its answer (Server-Sent Events) instead of using a callback, because the user is waiting for it.

[![Chatbot agent loop: the agent uses 14 lookup tools that call backend APIs over PostgreSQL; citation candidates are recorded from tool results and selected by number, and the answer passes a privacy filter before streaming](../images/ai/chatbot-agent.png)](../images/ai/chatbot-agent.png)

- **Retrieval happens in the database:** Each tool calls one lookup API of the backend (requirements, risk assessments, tests, phase documents, change history, and so on). Filtering, search, and joins are done in SQL; the tools only validate inputs, batch calls, and trim large results.
- **Authorization per question:** The backend issues a token that is valid for one question only. The AI service uses it to call the lookup APIs and never passes it to the model.
- **Bounded agent loop:** The number of tool calls per question is limited. When the limit is reached, the agent must answer from the evidence it has already found.
- **Grounded citations:** Citation candidates (type, identifier, name, version, location) are recorded from tool results as returned. After the answer is written, the model only selects which candidates it used, by number. The values come from the recorded candidates, so the model cannot invent an identifier or a name.
- **Privacy filter:** Email addresses, phone numbers, and resident registration numbers are masked in the answer before it leaves the AI service.

---

## 7. Reliability and Versioning

[![One model call: code checks the response; a correctable failure is sent back with the reason, a transient failure is retried after the suggested delay, with up to 3 attempts](../images/ai/model-call-checks.png)](../images/ai/model-call-checks.png)

- **Structured output contract:** Every model response must be a JSON object that has the required keys and satisfies the function-specific rules, and code checks it. A correctable failure (for example, a malformed response or an output that hit the length limit) is sent back to the model with the reason; a transient failure is retried after the delay the provider suggests. Each call has at most three attempts.
- **Reasoning effort per function:** Steps that write text use a higher reasoning effort than simpler steps such as risk scoring, translation, and citation selection. The settings are kept in one place so they can be changed together.
- **Prompt versioning:** Every result carries the version of the prompt that produced it, and the platform stores it with the job or chat message. A changed prompt is not deployed under an existing version name, so any draft can be traced to the exact prompt behind it.
- **Automated quality checks:** The repository includes LLM-as-judge tests for generated documents and items, and load tests for concurrent jobs.

---

## 8. Data Model: How AI Output Enters Regulated Records

Within the AI services, I designed this data model myself. In a GxP system, an AI draft must never silently become an official record, and an auditor must be able to reconstruct which draft, from which job and prompt version, was adopted by whom and applied to which revision.

| Table | What one row records |
|---|---|
| [`ai_generation_job`](data-dictionary.md#table-ai_generation_job) | One AI request from the screen (generation, translation, or automatic evaluation): inputs, status, model, prompt version, error |
| [`ai_generation_result`](data-dictionary.md#table-ai_generation_result) | The result set of a job and whether a user adopted and applied it |
| [`ai_result_item`](data-dictionary.md#table-ai_result_item) | One generated item, section, translation, or QIA answer: the content as the user first saw it, adoption, application, and the business revision it was applied to |
| [`ai_sensitive_detection`](data-dictionary.md#table-ai_sensitive_detection) | The number of sensitive values masked, by type, before data was sent to the AI service (counts only, no values) |
| [`ai_chat_session`](data-dictionary.md#table-ai_chat_session) | One chatbot conversation in a project and how it ended |
| [`ai_chat_message`](data-dictionary.md#table-ai_chat_message) | One question or one answer, with the model and prompt version for answers |
| [`ai_chat_citation`](data-dictionary.md#table-ai_chat_citation) | A business record cited by an answer, pinned to its revision, version, and location |

[![AI data model: job, result, and result item lead to a business record revision marked AI_DRAFT; chat session, message, and citation lead to the cited record pinned to its revision](../images/ai/ai-data-model.png)](../images/ai/ai-data-model.png)

- **Three separate states:** Generated, adopted (by whom and when), and applied (to which revision) are recorded separately, so a draft that was shown but never used is still part of the record.
- **Origin on the business record:** Requirements, risk scenarios, and test items carry a source type (manual entry, library, system package, or AI draft), so AI-originated content stays identifiable after users edit it.
- **The first draft is kept:** The content of each result item is the proposal the user first saw, which serves as the baseline for the edit history. The raw response, still masked, is kept separately with the job.
- **Citations are pinned:** A chatbot citation points to the revision and version that existed when the answer was given, so an old answer can be checked against the evidence it actually used.
- **Shared rules with the AI code:** The AI service computes FRA risk values with the same calculation rules as the data dictionary, so that for the same scores a draft shows the same risk class and priority as the platform computes.

---

## 9. Limitations and Next Steps

- The chatbot retrieves only what its predefined lookup tools expose. It cannot search the content of unstructured documents and handles multi-hop questions only as far as the tools allow.
- The de-identified document corpus prepared in this project (README, Section 2) is not yet indexed for semantic search.
- These limits motivate the research direction in the README, Section 4: retrieval that combines semantic search with the validity and approval constraints of the relational model.
