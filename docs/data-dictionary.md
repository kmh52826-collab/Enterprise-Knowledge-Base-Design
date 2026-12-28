<a id="top"></a>

# Data Dictionary

> Validation Management Platform data model document  
> **Example values**: personal and sensitive information is shown as de-identified sample values

For table relationships by business area, see **[ERD Specifications](./erd-specifications.md)**; for the overall structure across areas, see **[Overall Data Structure](./erd-overview.md)**.

## Contents

- [1. Document Overview](#1-document-overview)
- [2. Notation](#2-notation)
- [3. Table List](#3-table-list)
- [4. Shortcuts by Domain](#4-shortcuts-by-domain)
- [5. Table and Column Details](#5-table-and-column-details)

## 1. Document Overview

- Total tables: **87**
- Total columns: **1,402**
- Domains: **27**
- Naming convention: tables and columns use `snake_case`; the PK is an identifier column per entity
- Date/time convention: stored in UTC in the DB; the user's or site's Timezone is applied on screens
- GxP principle: approved records are not modified directly but are managed through Revisions and status history, and key changes are recorded in the Audit Trail

## 2. Notation

| Notation | Meaning |
|---|---|
| `Y` | Applied or required |
| `N` | Not applied or optional |
| `-` | Not applicable or unspecified |
| PK | Primary Key |
| FK | Foreign Key |
| Not Null | The inverse of whether NULL is allowed |
| Audit | Whether the column is subject to Audit Trail recording |
| UQ | Whether the individual column is unique. Composite/conditional uniqueness is defined separately in the constraints of the table |
| IDX | Whether an index is defined. Indexes created by the PK or an individual UNIQUE are also marked Y; for composite/conditional indexes, also check the constraints |
| Sensitive | Personal / sensitive information classification |
| Default | SQL expression. Strings are written in single quotes, Booleans as TRUE/FALSE, and functions as the function expression itself; `-` means no default value |

`date` examples are written as `YYYY-MM-DD`, and `timestamptz` examples as `YYYY-MM-DDTHH:mm:ssZ` in UTC.

The component columns of a composite/conditional uniqueness are not individually marked `UQ=Y`. Which data counts as active is determined by the `WHERE` condition of the corresponding constraint.

Values with Sensitive=Y are viewed and exported only by permitted users and for permitted processing purposes. Real names, email addresses, IP addresses, names of auditors and approvers, and Audit JSON that may contain personal information are included in this classification. password_hash/previous_password_hash and user_signature_credential.signature_password_hash/previous_signature_password_hash are excluded from responses, general exports, and Audit JSON, and keep Audit=N.

NN=N does not mean that the value is always optional, even at approval or completion. Conditionally required values follow the constraints and business rules of the table. Type+ID pairs that point to multiple tables and references inside JSON are distinguished from actual FKs.

PK, FK, CHECK, and UNIQUE in the DB are constraints enforced on save. Each row of a constraint table defines one DB constraint or business validation. A conditional UNIQUE applies only to rows that meet its WHERE condition. Business validation is performed on the server and is not replaced solely by selection restrictions in the UI.

When a reference is saved, submitted, or approved, the existence of the target, the match of the parent, project, and protocol revision, and the current usable/approvable status are checked. For polymorphic references and references inside JSON, the allowed actual table, PK, and version and the object format are checked. Links between project business records require the same owning project, and for non-project materials such as shared regulations and libraries, the view and use permissions on that material are checked. New business links may not point to deleted targets or to business records of another project. Viewing a past approved reference keeps the original content of that time and distinguishes it from any later disposal or loss-of-validity status.

Concurrent requests are controlled by server transactions together with target row locks or saved-version comparison. For duplicate approval, number issuance, switching the current revision, and creating an in-progress closure request, checking and saving are not separated. A request whose saved version has changed is treated as a conflict, and the latest data is not overwritten with values from an earlier screen. Status transitions, signatures, and audit trail records are committed together or rolled back together, and audit change fields are not arbitrarily omitted.

Versioned question and judgment rule definitions (QIA Part 11/GxP questions, FRA risk judgment, meaning of activity dependency judgments) are not kept in a separate master table but are managed as server deployment settings identified by version name. A different definition is never deployed under the same version name, and the original content copied into each assessment, document, and project (question_set_snapshot, rule_snapshot, evaluation_definition_snapshot, dependency_snapshot) serves as the audit basis.

For business revisions that have an approval status, the body, sub-steps, composition, and attachments are locked after submission (REVIEW). Saving a DRAFT before submission updates the same row and records the before and after values in the Audit Trail. Rejection (REJECTED) and cancellation (CANCELLED) are terminal states of the revision and do not revert to DRAFT. Edits after rejection or cancellation and changes after approval are handled as a new revision (DRAFT) of the same logical key, and the terminated revision and its Workflow and electronic signatures are retained (for inventory, revision_number is incremented and a change after approval is marked REAPPROVAL_REQUIRED; for test execution results, record_revision is incremented under the same attempt_no). Screens may show this as 'edit', but a new revision row is created in the DB. The display version (version) is incremented only on final approval. A revision before approval shows the next planned approval version, which is fixed on approval; a rejected or cancelled revision and the revision written after it have the same display version and are distinguished by PK and revision_number.

## 3. Table List

| No | Domain | Logical Table Name | Physical Table Name | PK | Main References (FK) | GxP | Audit |
|---:|---|---|---|---|---|:---:|:---:|
| 1 | Organization | Organization / Customer | [`organization`](#table-organization) | `organization_id` | - | High | Y |
| 2 | Security | User | [`app_user`](#table-app_user) | `user_id` | `organization_id` | High | Y |
| 3 | Security | Role | [`role`](#table-role) | `role_id` | - | High | Y |
| 4 | Security | User Role | [`user_role`](#table-user_role) | `user_role_id` | `user_id, role_id, created_by, updated_by` | High | Y |
| 5 | Security | User Group | [`user_group`](#table-user_group) | `user_group_id` | `organization_id, created_by, updated_by` | High | Y |
| 6 | Security | User Group Member | [`user_group_member`](#table-user_group_member) | `user_group_member_id` | `user_group_id, user_id, created_by, updated_by` | High | Y |
| 7 | Security | User Group Role | [`group_role`](#table-group_role) | `group_role_id` | `user_group_id, role_id, project_id, created_by, updated_by` | High | Y |
| 8 | Security | Menu/Project Access Permission | [`access_permission_grant`](#table-access_permission_grant) | `grant_id` | `user_id, user_group_id, project_id, created_by, updated_by` | High | Y |
| 9 | Security | Inventory Business Role | [`inventory_role_grant`](#table-inventory_role_grant) | `grant_id` | `user_id, user_group_id, created_by, updated_by` | High | Y |
| 10 | Security | Electronic Signature Password | [`user_signature_credential`](#table-user_signature_credential) | `credential_id` | `user_id, reset_requested_by, created_by, updated_by` | High | Y |
| 11 | Security | Login Session | [`login_session`](#table-login_session) | `session_id` | `user_id` | High | Y |
| 12 | Security | Email Link Token | [`email_link_token`](#table-email_link_token) | `link_token_id` | `user_id, created_by` | High | Y |
| 13 | Security | SSO Login Request | [`sso_login_request`](#table-sso_login_request) | `request_id` | `link_token_id` | High | N |
| 14 | Compliance | Electronic Signature | [`electronic_signature`](#table-electronic_signature) | `signature_id` | `signer_id` | Critical | Y |
| 15 | Compliance | Audit Trail | [`audit_trail`](#table-audit_trail) | `audit_id` | `actor_id` | Critical | Y |
| 16 | File | File Asset | [`file_asset`](#table-file_asset) | `file_id` | `uploader_id` | High | Y |
| 17 | File | File Malware Scan Job | [`file_scan_job`](#table-file_scan_job) | `scan_job_id` | `previous_scan_job_id, project_id, uploaded_by, requested_by, result_file_id` | High | Y |
| 18 | File | Evidence File Link | [`evidence_link`](#table-evidence_link) | `evidence_link_id` | `project_id, file_id, created_by, updated_by` | High | Y |
| 19 | File | File Link Request | [`file_link_request`](#table-file_link_request) | `link_request_id` | `project_id, file_id, evidence_link_id, created_by, updated_by` | High | Y |
| 20 | System | System/Equipment Identification | [`system_asset`](#table-system_asset) | `system_id` | `organization_id` | High | Y |
| 21 | System | System Inventory Revision History | [`system_asset_revision`](#table-system_asset_revision) | `system_revision_id` | `system_id, processed_by, signature_id` | High | Y |
| 22 | Library | Library Item Master | [`library_item`](#table-library_item) | `library_id` | `category_id` | High | Y |
| 23 | Library | Validation Category | [`validation_category`](#table-validation_category) | `category_id` | `parent_category_id, created_by, updated_by` | High | Y |
| 24 | Validation | Validation Project | [`validation_project`](#table-validation_project) | `project_id` | `system_id, created_by, updated_by, closure_requested_by, current_closure_request_id, current_system_baseline_id` | High | Y |
| 25 | Validation | Project Validation Target Revision | [`project_system_baseline`](#table-project_system_baseline) | `baseline_id` | `project_id, system_revision_id, adopted_by` | Critical | Y |
| 26 | Validation | Project Member | [`project_member`](#table-project_member) | `project_member_id` | `project_id, user_id, role_id, created_by, updated_by` | High | Y |
| 27 | Validation | Validation Activity Master | [`validation_activity`](#table-validation_activity) | `activity_id` | `created_by, updated_by` | High | Y |
| 28 | Validation | Project Activity | [`project_activity`](#table-project_activity) | `project_activity_id` | `project_id, activity_id, created_by, updated_by` | Critical | Y |
| 29 | Validation | Project Performing Organization | [`project_party`](#table-project_party) | `party_id` | `project_id, created_by, updated_by` | High | Y |
| 30 | Validation | Responsibility Assignment by Activity | [`project_activity_assignment`](#table-project_activity_assignment) | `activity_assignment_id` | `project_activity_id, party_id, created_by, updated_by` | High | Y |
| 31 | Validation | Activity Dependency Condition | [`activity_dependency`](#table-activity_dependency) | `activity_dependency_id` | `successor_activity_id, predecessor_activity_id, created_by, updated_by` | Critical | Y |
| 32 | Validation | Project Closure Request | [`project_closure_request`](#table-project_closure_request) | `closure_request_id` | `project_id, requested_by, workflow_instance_id, created_by, updated_by` | High | Y |
| 33 | VP | Validation Plan | [`vp_plan`](#table-vp_plan) | `vp_id` | `project_id, workflow_instance_id, created_by, updated_by, disposal_workflow_id` | High | Y |
| 34 | VP | Validation Plan Section | [`vp_section`](#table-vp_section) | `vp_section_id` | `vp_id, created_by, updated_by` | High | Y |
| 35 | QIA | Quality Impact Assessment Header | [`qia_assessment`](#table-qia_assessment) | `qia_id` | `project_id, created_by, updated_by` | High | Y |
| 36 | QIA | QIA Module Detailed Assessment | [`qia_module_item`](#table-qia_module_item) | `qia_module_item_id` | `qia_id, workflow_instance_id, created_by, updated_by, disposal_workflow_id` | High | Y |
| 37 | QIA | QIA Process Assessment | [`qia_process`](#table-qia_process) | `qia_process_id` | `qia_module_item_id, created_by, updated_by` | High | Y |
| 38 | VA | Vendor Audit Assessment | [`vendor_audit`](#table-vendor_audit) | `audit_id` | `project_id, auditor_user_id, workflow_instance_id, created_by, updated_by, disposal_workflow_id` | High | Y |
| 39 | URS | User Requirements Specification | [`requirement`](#table-requirement) | `requirement_id` | `project_id, created_by, workflow_instance_id, updated_by, disposal_workflow_id, source_library_id` | High | Y |
| 40 | FDS | Functional Design Specification | [`fds_spec`](#table-fds_spec) | `fds_id` | `project_id, created_by, updated_by, workflow_instance_id, disposal_workflow_id, file_id, uploaded_by` | High | Y |
| 41 | DDS | Detailed Design Specification | [`dds_spec`](#table-dds_spec) | `dds_id` | `project_id, created_by, updated_by, workflow_instance_id, disposal_workflow_id, file_id, uploaded_by` | High | Y |
| 42 | DQ | Design Qualification Assessment | [`dq_assessment`](#table-dq_assessment) | `dq_id` | `project_id, created_by, updated_by` | High | Y |
| 43 | DQ | DQ Detailed Assessment Item | [`dq_item`](#table-dq_item) | `dq_item_id` | `dq_id, requirement_id, created_by, updated_by, fds_revision_id, dds_revision_id, executed_by, workflow_instance_id, disposal_workflow_id` | High | Y |
| 44 | FRA | Functional Risk Assessment | [`fra_assessment`](#table-fra_assessment) | `fra_id` | `project_id, created_by, updated_by` | High | Y |
| 45 | FRA | FRA Risk Detail Item | [`fra_item`](#table-fra_item) | `fra_item_id` | `fra_id, requirement_id, created_by, updated_by, sop_clause_id, workflow_instance_id, disposal_workflow_id, source_library_id` | High | Y |
| 46 | IQ | Installation Qualification Assessment | [`iq_assessment`](#table-iq_assessment) | `iq_id` | `project_id, created_by, updated_by` | High | Y |
| 47 | IQ | IQ Detailed Test Item | [`iq_item`](#table-iq_item) | `iq_item_id` | `iq_id, created_by, updated_by, source_library_id, protocol_workflow_id, disposal_workflow_id, disposal_signature_id, disposed_by` | High | Y |
| 48 | IQ | IQ Test Step | [`iq_step`](#table-iq_step) | `step_id` | `iq_item_id, created_by, updated_by` | High | Y |
| 49 | IQ | IQ Test Execution | [`iq_execution`](#table-iq_execution) | `execution_id` | `iq_item_id, executed_by, execution_signature_id, abort_signature_id, result_workflow_id, created_by, updated_by, system_baseline_id` | High | Y |
| 50 | IQ | IQ Step Execution | [`iq_step_execution`](#table-iq_step_execution) | `step_execution_id` | `execution_id, step_id, confirmed_by, created_by, updated_by` | High | Y |
| 51 | OQ | Operational Qualification Assessment | [`oq_assessment`](#table-oq_assessment) | `oq_id` | `project_id, created_by, updated_by` | High | Y |
| 52 | OQ | OQ Detailed Test Item | [`oq_item`](#table-oq_item) | `oq_item_id` | `oq_id, created_by, updated_by, source_library_id, protocol_workflow_id, disposal_workflow_id, disposal_signature_id, disposed_by` | High | Y |
| 53 | OQ | OQ Test Step | [`oq_step`](#table-oq_step) | `step_id` | `oq_item_id, created_by, updated_by` | High | Y |
| 54 | OQ | OQ Test Execution | [`oq_execution`](#table-oq_execution) | `execution_id` | `oq_item_id, executed_by, execution_signature_id, abort_signature_id, result_workflow_id, created_by, updated_by, system_baseline_id` | High | Y |
| 55 | OQ | OQ Step Execution | [`oq_step_execution`](#table-oq_step_execution) | `step_execution_id` | `execution_id, step_id, confirmed_by, created_by, updated_by` | High | Y |
| 56 | PQ | Performance Qualification Assessment | [`pq_assessment`](#table-pq_assessment) | `pq_id` | `project_id, created_by, updated_by` | High | Y |
| 57 | PQ | PQ Detailed Test Item | [`pq_item`](#table-pq_item) | `pq_item_id` | `pq_id, created_by, updated_by, source_library_id, protocol_workflow_id, disposal_workflow_id, disposal_signature_id, disposed_by` | High | Y |
| 58 | PQ | PQ Test Step | [`pq_step`](#table-pq_step) | `step_id` | `pq_item_id, created_by, updated_by` | High | Y |
| 59 | PQ | PQ Test Execution | [`pq_execution`](#table-pq_execution) | `execution_id` | `pq_item_id, executed_by, execution_signature_id, abort_signature_id, result_workflow_id, created_by, updated_by, system_baseline_id` | High | Y |
| 60 | PQ | PQ Step Execution | [`pq_step_execution`](#table-pq_step_execution) | `step_execution_id` | `execution_id, step_id, confirmed_by, created_by, updated_by` | High | Y |
| 61 | VSR | Validation Summary Report | [`vsr_assessment`](#table-vsr_assessment) | `vsr_id` | `project_id, created_by, updated_by, workflow_instance_id, approval_signature_id` | Critical | Y |
| 62 | VSR | VSR Activity Summary Item | [`vsr_item`](#table-vsr_item) | `vsr_item_id` | `vsr_id, created_by, updated_by, project_activity_id, document_revision_id` | Critical | Y |
| 63 | Workflow | Workflow Instance | [`workflow_instance`](#table-workflow_instance) | `workflow_instance_id` | `requested_by, created_by, updated_by, project_id, workflow_config_id` | Critical | Y |
| 64 | Workflow | Workflow Step | [`workflow_step`](#table-workflow_step) | `workflow_step_id` | `workflow_instance_id, created_by, updated_by` | Critical | Y |
| 65 | Workflow | Approval Workflow Step Assignee | [`workflow_step_assignee`](#table-workflow_step_assignee) | `assignment_id` | `workflow_step_id, assignee_id, substitute_user_id, created_by, updated_by` | Critical | Y |
| 66 | Workflow | Approval Action History | [`approval_action`](#table-approval_action) | `approval_action_id` | `workflow_step_id, workflow_step_assignee_id, actor_id, signature_id` | Critical | Y |
| 67 | Workflow | Project Approval Route Configuration | [`project_workflow_config`](#table-project_workflow_config) | `config_id` | `project_id, project_activity_id, applied_signature_id, created_by, updated_by` | Critical | Y |
| 68 | Traceability | Common Traceability Link | [`traceability_link`](#table-traceability_link) | `traceability_link_id` | `project_id, created_by, updated_by` | Critical | Y |
| 69 | Deviation | Deviation Management | [`deviation`](#table-deviation) | `deviation_id` | `project_id, approved_by, created_by, updated_by, action_workflow_id, action_signature_id, completion_signature_id, closure_signature_id, current_action_round_id, current_completion_revision_id` | Critical | Y |
| 70 | Deviation | Deviation Action Round | [`deviation_action_round`](#table-deviation_action_round) | `action_round_id` | `deviation_id, workflow_instance_id, signature_id, created_by, updated_by` | Critical | Y |
| 71 | Deviation | Deviation Closure Report Revision | [`deviation_completion_revision`](#table-deviation_completion_revision) | `completion_revision_id` | `deviation_id, action_round_id, workflow_instance_id, signature_id, created_by, updated_by` | Critical | Y |
| 72 | Document | Deliverable Document | [`deliverable_document`](#table-deliverable_document) | `document_id` | `project_id, project_activity_id, created_by, updated_by` | Critical | Y |
| 73 | Document | Deliverable Revision | [`deliverable_revision`](#table-deliverable_revision) | `document_revision_id` | `document_id, workflow_instance_id, approved_by, file_id, created_by, updated_by, system_baseline_id` | Critical | Y |
| 74 | Document | Deliverable Section/Body | [`deliverable_section`](#table-deliverable_section) | `section_id` | `document_revision_id, created_by, updated_by` | Critical | Y |
| 75 | Report | Report Generation Job | [`report_generation`](#table-report_generation) | `report_generation_id` | `project_id, requested_by, result_file_id, created_by, updated_by, document_revision_id, vp_id, deviation_id` | High | Y |
| 76 | AI | AI Generation Job | [`ai_generation_job`](#table-ai_generation_job) | `ai_job_id` | `project_id, requested_by, created_by, updated_by` | High | Y |
| 77 | AI | AI Generation Result | [`ai_generation_result`](#table-ai_generation_result) | `ai_result_id` | `ai_job_id, selected_by, created_by, updated_by` | High | Y |
| 78 | AI | AI Generation Result Item | [`ai_result_item`](#table-ai_result_item) | `ai_result_item_id` | `ai_result_id, created_by, updated_by` | High | Y |
| 79 | AI | AI Outbound Data Sensitive-Information Detection Result | [`ai_sensitive_detection`](#table-ai_sensitive_detection) | `detection_id` | `ai_job_id, chat_message_id, created_by` | High | Y |
| 80 | AI | AI Audit-Response Chatbot Conversation | [`ai_chat_session`](#table-ai_chat_session) | `chat_session_id` | `project_id, user_id, login_session_id, created_by, updated_by` | High | Y |
| 81 | AI | AI Audit-Response Chatbot Message | [`ai_chat_message`](#table-ai_chat_message) | `chat_message_id` | `chat_session_id, question_message_id, created_by` | High | Y |
| 82 | AI | AI Audit-Response Chatbot Answer Citation | [`ai_chat_citation`](#table-ai_chat_citation) | `chat_citation_id` | `chat_message_id, created_by` | High | Y |
| 83 | Regulation | Regulatory Basis Document | [`regulatory_source`](#table-regulatory_source) | `regulatory_source_id` | `file_id, verified_by, created_by, updated_by` | High | Y |
| 84 | Regulation | Regulatory Clause | [`regulatory_clause`](#table-regulatory_clause) | `regulatory_clause_id` | `regulatory_source_id, created_by, updated_by` | High | Y |
| 85 | Regulation | Requirement Regulatory Basis | [`requirement_regulation`](#table-requirement_regulation) | `requirement_regulation_id` | `requirement_id, regulatory_clause_id, created_by, updated_by` | High | Y |
| 86 | Regulation | Library Regulatory Basis | [`library_item_regulation`](#table-library_item_regulation) | `library_item_regulation_id` | `library_id, regulatory_clause_id, created_by, updated_by` | High | Y |
| 87 | Operation | Maintenance Mode History | [`maintenance_window`](#table-maintenance_window) | `maintenance_window_id` | `created_by, started_by, ended_by` | High | Y |

## 4. Shortcuts by Domain

- **Organization**: [`organization`](#table-organization)
- **Security**: [`app_user`](#table-app_user), [`role`](#table-role), [`user_role`](#table-user_role), [`user_group`](#table-user_group), [`user_group_member`](#table-user_group_member), [`group_role`](#table-group_role), [`access_permission_grant`](#table-access_permission_grant), [`inventory_role_grant`](#table-inventory_role_grant), [`user_signature_credential`](#table-user_signature_credential), [`login_session`](#table-login_session), [`email_link_token`](#table-email_link_token), [`sso_login_request`](#table-sso_login_request)
- **Compliance**: [`electronic_signature`](#table-electronic_signature), [`audit_trail`](#table-audit_trail)
- **File**: [`file_asset`](#table-file_asset), [`file_scan_job`](#table-file_scan_job), [`evidence_link`](#table-evidence_link), [`file_link_request`](#table-file_link_request)
- **System**: [`system_asset`](#table-system_asset), [`system_asset_revision`](#table-system_asset_revision)
- **Library**: [`library_item`](#table-library_item), [`validation_category`](#table-validation_category)
- **Validation**: [`validation_project`](#table-validation_project), [`project_system_baseline`](#table-project_system_baseline), [`project_member`](#table-project_member), [`validation_activity`](#table-validation_activity), [`project_activity`](#table-project_activity), [`project_party`](#table-project_party), [`project_activity_assignment`](#table-project_activity_assignment), [`activity_dependency`](#table-activity_dependency), [`project_closure_request`](#table-project_closure_request)
- **VP**: [`vp_plan`](#table-vp_plan), [`vp_section`](#table-vp_section)
- **QIA**: [`qia_assessment`](#table-qia_assessment), [`qia_module_item`](#table-qia_module_item), [`qia_process`](#table-qia_process)
- **VA**: [`vendor_audit`](#table-vendor_audit)
- **URS**: [`requirement`](#table-requirement)
- **FDS**: [`fds_spec`](#table-fds_spec)
- **DDS**: [`dds_spec`](#table-dds_spec)
- **DQ**: [`dq_assessment`](#table-dq_assessment), [`dq_item`](#table-dq_item)
- **FRA**: [`fra_assessment`](#table-fra_assessment), [`fra_item`](#table-fra_item)
- **IQ**: [`iq_assessment`](#table-iq_assessment), [`iq_item`](#table-iq_item), [`iq_step`](#table-iq_step), [`iq_execution`](#table-iq_execution), [`iq_step_execution`](#table-iq_step_execution)
- **OQ**: [`oq_assessment`](#table-oq_assessment), [`oq_item`](#table-oq_item), [`oq_step`](#table-oq_step), [`oq_execution`](#table-oq_execution), [`oq_step_execution`](#table-oq_step_execution)
- **PQ**: [`pq_assessment`](#table-pq_assessment), [`pq_item`](#table-pq_item), [`pq_step`](#table-pq_step), [`pq_execution`](#table-pq_execution), [`pq_step_execution`](#table-pq_step_execution)
- **VSR**: [`vsr_assessment`](#table-vsr_assessment), [`vsr_item`](#table-vsr_item)
- **Workflow**: [`workflow_instance`](#table-workflow_instance), [`workflow_step`](#table-workflow_step), [`workflow_step_assignee`](#table-workflow_step_assignee), [`approval_action`](#table-approval_action), [`project_workflow_config`](#table-project_workflow_config)
- **Traceability**: [`traceability_link`](#table-traceability_link)
- **Deviation**: [`deviation`](#table-deviation), [`deviation_action_round`](#table-deviation_action_round), [`deviation_completion_revision`](#table-deviation_completion_revision)
- **Document**: [`deliverable_document`](#table-deliverable_document), [`deliverable_revision`](#table-deliverable_revision), [`deliverable_section`](#table-deliverable_section)
- **Report**: [`report_generation`](#table-report_generation)
- **AI**: [`ai_generation_job`](#table-ai_generation_job), [`ai_generation_result`](#table-ai_generation_result), [`ai_result_item`](#table-ai_result_item), [`ai_sensitive_detection`](#table-ai_sensitive_detection), [`ai_chat_session`](#table-ai_chat_session), [`ai_chat_message`](#table-ai_chat_message), [`ai_chat_citation`](#table-ai_chat_citation)
- **Regulation**: [`regulatory_source`](#table-regulatory_source), [`regulatory_clause`](#table-regulatory_clause), [`requirement_regulation`](#table-requirement_regulation), [`library_item_regulation`](#table-library_item_regulation)
- **Operation**: [`maintenance_window`](#table-maintenance_window)

---

# 5. Table and Column Details

## Organization

<a id="table-organization"></a>
### 1. Organization / Customer (`organization`)

| Item | Definition |
|---|---|
| Description | Basic information on a customer or operating organization |
| Primary Key | `organization_id` |
| Main References (FK) | - |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period. Rows are not physically deleted and are managed only by status |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 1 | Organization ID | `organization_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Unique organization identifier | `00000000-0000-0000-0000-000000000001` |
| 2 | Organization Code | `organization_code` | `varchar(50)` | N | N | - | Y | - | Y | Y | N | Y | Organization/company identification code | `ORG-SAMPLE-01` |
| 3 | Organization Name | `organization_name` | `varchar(100)` | N | N | - | Y | - | N | Y | N | Y | Company/site name | `Sample Co., Ltd.` |
| 4 | Organization Type | `organization_type` | `varchar(50)` | N | N | - | Y | `'HEADQUARTERS'` | N | N | N | Y | HEADQUARTERS=headquarters, PLANT=plant, LAB=laboratory, OVERSEAS=overseas subsidiary, SYSTEM=system-only organization, VENDOR=platform developer operations organization. SYSTEM is an internal-only organization to which the SYSTEM account belongs; there is 1 per DB, and it is excluded from organization lists and selection options on screens. Screen display names are mapped to a Korean label per code | `HEADQUARTERS` |
| 5 | Status | `status` | `varchar(20)` | N | N | - | Y | `'ACTIVE'` | N | N | N | Y | ACTIVE \| INACTIVE | `ACTIVE` |
| 6 | AI Features Enabled | `ai_enabled` | `boolean` | N | N | - | Y | `FALSE` | N | N | N | Y | Organization-level switch that turns the AI features (those processed as ai_generation_job) and the audit-response bot on or off together. The default is OFF (FALSE), and the AI ON/OFF switch on the screen is shown only to users with an administrator level. If FALSE, AI-related buttons are not shown on screens, and the server rejects new AI job creation and bot queries. Fixed to FALSE for the SYSTEM organization | `TRUE` |
| 7 | SSO Enabled | `sso_enabled` | `boolean` | N | N | - | Y | `FALSE` | N | N | N | Y | Login method of the organization. If TRUE, HUMAN accounts belonging to it log in through the company IdP (SSO); if FALSE, they log in with the platform's own password (LOCAL). Because SSO adoption differs by customer, it is set per organization. IdP connection information (issuer, certificate, client settings) is managed in server settings, not in this table. FALSE for the SYSTEM organization. It is set when the customer DB is created and is not changed during operation (rule_organization_6) | `TRUE` |
| 8 | Description | `description` | `text` | N | N | - | N | - | N | N | N | Y | Organization description | `Corporate IT and data operations organization` |
| 9 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Record creation time (UTC) | `2026-08-01T00:00:00Z` |
| 10 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Record last update time (UTC) | `2026-08-26T16:00:00Z` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `ck_organization_1` | CHECK | `status` | CHECK (status IN ('ACTIVE','INACTIVE')) |
| `ck_organization_2` | CHECK | `organization_type` | CHECK (organization_type IN ('HEADQUARTERS','PLANT','LAB','OVERSEAS','SYSTEM','VENDOR')) |
| `ck_organization_3` | CHECK | `organization_type, ai_enabled` | CHECK (organization_type <> 'SYSTEM' OR ai_enabled = FALSE) |
| `rule_organization_4` | Business validation | `organization_type` | There is 1 organization with organization_type='SYSTEM' per DB, and only account_type=SYSTEM accounts belong to it. It cannot own projects, system assets, or user groups, and it is not shown in organization lists, selection options, or reports on screens. It is not deleted, and an inactive (INACTIVE) organization also counts toward the limit of 1 per DB (uq_organization_system_vendor). When it is needed again, a new one is not created; the same row is reactivated. |
| `rule_organization_5` | Business validation | `ai_enabled` | Only users with an administrator level (SYSTEM_ADMIN or ADMIN of that organization) may change ai_enabled, and the before and after values are recorded in the Audit Trail (menu_code=ACCOUNTS). |
| `rule_organization_6` | Business validation | `sso_enabled` | sso_enabled is fixed together with the organization when the customer DB is created and is not changed during operation. There is no function to change sso_enabled and no function to switch the login method of the organization's accounts in bulk. |
| `ck_organization_7` | CHECK | `organization_type, sso_enabled` | CHECK (organization_type <> 'SYSTEM' OR sso_enabled = FALSE) |
| `rule_organization_8` | Business validation | `organization_type` | There is 1 organization with organization_type='VENDOR' per DB, and only the platform developer's operations staff (permission_level=SYSTEM_ADMIN) belong to it. It cannot own projects, system assets, or user groups, and it is excluded from organization lists, selection options, and statistics on customer screens. sso_enabled is set according to whether the developer's IdP is used. It is not deleted, and an inactive (INACTIVE) organization also counts toward the limit of 1 per DB (uq_organization_system_vendor). When it is needed again, a new one is not created; the same row is reactivated. |
| `uq_organization_system_vendor` | UNIQUE | `organization_type` | UNIQUE (organization_type) WHERE organization_type IN ('SYSTEM','VENDOR') |

#### Business Rules

Manages the organization to which users, groups, and systems belong.

ai_enabled is the organization-level AI usage policy, and a new organization starts with FALSE (OFF). If TRUE, both the AI features (ai_generation_job) and the audit-response bot can be used; if FALSE, all of them are blocked together and AI-related buttons are not shown on screens. There are no separate per-feature switches. After switching to FALSE, no new AI jobs are created, but jobs already PENDING/PROCESSING at the time of the switch are allowed to run to completion. For the audit-response bot, in-progress conversations are ended as AI_DISABLED at the next request after the switch, and answers already being processed are allowed to complete (rule_ai_chat_session_1, rule_ai_chat_message_4).

The SYSTEM organization is an internal organization that represents the affiliation of the SYSTEM account used for batch/automated processing. It does not own business data and is excluded from customer screens and statistics.

The VENDOR organization is the organization to which the platform developer's operations staff (SYSTEM_ADMIN) belong. It is kept separate from customer organizations, and its staff connect through the developer's IdP (SSO) or emergency access (LOCAL) regardless of any customer IdP failure. It does not own business data and is excluded from customer screens and statistics.

sso_enabled determines the login method of the organization. Human accounts in an organization where it is TRUE log in only through SSO; as the only exception, emergency (break-glass) access accounts kept for IdP failures use LOCAL. All human accounts in an organization where it is FALSE log in with LOCAL. Under both methods, electronic signatures re-authenticate with the signature-only password in user_signature_credential.

[↑ Back to top](#top)

---

## Security

<a id="table-app_user"></a>
### 2. User (`app_user`)

| Item | Definition |
|---|---|
| Description | User account and basic profile information |
| Primary Key | `user_id` |
| Main References (FK) | `organization_id` |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period. Rows are not physically deleted and are managed only by status. Exception: when the invitation of an account that has not entered yet (INVITED) is canceled, the account row is deleted (rule_app_user_13) |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 11 | User ID | `user_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Unique user account identifier | `00000000-0000-0000-0000-000000000001` |
| 12 | Organization ID | `organization_id` | `uuid` | N | Y | `organization.organization_id` | Y | - | N | Y | N | Y | References organization.organization_id | `00000000-0000-0000-0000-000000000001` |
| 13 | Password Hash | `password_hash` | `varchar(255)` | N | N | - | N | - | N | N | Y | N | Hash value used to verify the password for the platform's own login (auth_provider=LOCAL). Required for auth_provider=LOCAL accounts (users of organizations not using SSO, and emergency (break-glass) access accounts of organizations using SSO), except that it is NULL in the invited status until it is set at the first entry through the invitation link (ck_app_user_6); SSO accounts and the SYSTEM account keep it NULL. Not used for electronic signature re-authentication (the signature password is in user_signature_credential). The raw hash is not included in responses, general exports, or audit logs. Audit=N is maintained. | `[REDACTED_PASSWORD_HASH]` |
| 14 | Previous Password Hash | `previous_password_hash` | `varchar(255)` | N | N | - | N | - | N | N | Y | N | Hash of the immediately previous login password (password_hash). Used to reject the same value as the previous password when a LOCAL account changes or resets its password (requirement 1.3). NULL for SSO and SYSTEM accounts. Not included in responses, general exports, or audit logs; Audit=N is maintained. | `[REDACTED_PASSWORD_HASH]` |
| 15 | User Full Name | `full_name` | `varchar(100)` | N | N | - | N | - | N | Y | Y | Y | User name. May be NULL in the invited (INVITED) status; a LOCAL account enters it at its first entry through the invitation link, and an SSO account is filled from the IdP information. Required unless INVITED (ck_app_user_full_name) | `Gildong Hong` |
| 16 | Email | `email` | `varchar(254)` | N | N | - | Y | - | Y | Y | Y | Y | Email used for account invitation and login. Stored as a value normalized by trimming leading/trailing whitespace and converting to lowercase. It is the account value shown on screens; no separate login ID is kept. | `user@example.com` |
| 17 | Authentication Method | `auth_provider` | `varchar(20)` | N | N | - | Y | - | N | Y | N | Y | How this account logs in. SSO=the company IdP verifies identity, LOCAL=login with the password_hash stored by the platform. The server sets it according to the sso_enabled of the account's organization: SSO for organizations using SSO (exception: only SYSTEM_ADMIN accounts for emergency access in case of IdP failure are LOCAL), LOCAL for organizations not using SSO. The SYSTEM account does not log in, so the value is irrelevant | `SSO` |
| 18 | SSO Identifier | `sso_subject` | `varchar(255)` | N | N | - | N | - | N | Y | Y | Y | User identifier issued by the IdP: the ID token's sub for OIDC, oid for Microsoft Entra ID (Entra's sub differs per app and changes if the app is registered again, while oid stays the same within the tenant), and NameID for SAML. Which value is used is not changed after accounts are linked. Because it is unique only within its issuer (sso_issuer), accounts are matched by the (sso_issuer, sso_subject) combination, and email is used only for secondary confirmation. Required for HUMAN accounts with auth_provider=SSO (NULL in the invited status until the first SSO login); NULL for LOCAL and SYSTEM accounts | `[REDACTED_SSO_SUBJECT]` |
| 19 | SSO Issuer | `sso_issuer` | `varchar(255)` | N | N | - | N | - | N | Y | N | Y | Identifier of the IdP that issued sso_subject (OIDC issuer URL / SAML entityID). Even within the same customer, different legal entities or sites may use different IdPs, so it is stored together with sso_subject to distinguish accounts. Required for HUMAN accounts with auth_provider=SSO (NULL in the invited status until the first SSO login); NULL for LOCAL and SYSTEM accounts | `https://login.example.com/tenant-sample` |
| 20 | Account Type | `account_type` | `varchar(20)` | N | N | - | Y | `'HUMAN'` | N | Y | N | Y | HUMAN=human user, SYSTEM=account that acts as the performer of batch/automated processing. There is 1 SYSTEM account per DB; it is not used for login, electronic signatures, or approval workflow assignments, and is used only as an FK value such as created_by/updated_by/requested_by in seed and batch processing | `HUMAN` |
| 21 | Permission Level | `permission_level` | `varchar(20)` | N | N | - | Y | `'USER'` | N | N | N | Y | SYSTEM_ADMIN=platform developer administrator (manages all customers, organizations, and operating settings), ADMIN=customer administrator (manages accounts, permissions, and settings of its own organization; formerly GLOBAL_ADMIN), USER=general user. The former PROJECT_ADMIN is removed because the screens have no such concept, and project-level roles are managed in project_member. Distinct from business roles (role) such as author and reviewer; administrator levels are not stored in role | `USER` |
| 22 | All Projects Access | `all_projects_access` | `boolean` | N | N | - | Y | `FALSE` | N | N | N | Y | Whether access to all projects is granted by default. Set by the inviting user when the account is created (rule_app_user_13). If TRUE, an access_permission_grant (scope_type=PROJECT) row for this account is created automatically for every project created afterwards (rule_app_user_14). FALSE for the SYSTEM account (ck_app_user_all_projects) | `FALSE` |
| 23 | Department Name | `department_name` | `varchar(100)` | N | N | - | N | - | N | N | N | Y | Name of the department the user belongs to. A LOCAL account enters it at its first entry through the invitation link; for an SSO account, a user with an administrator level enters it through account editing (rule_app_user_13) | `Information Strategy Team` |
| 24 | Rank/Position | `position_title` | `varchar(50)` | N | N | - | N | - | N | N | N | Y | Rank information | `Senior` |
| 25 | Account Status | `status` | `varchar(20)` | N | N | - | Y | `'ACTIVE'` | N | N | N | Y | ACTIVE \| INACTIVE \| LOCKED \| INVITED. INVITED=invited, before account setup (rule_app_user_13) | `ACTIVE` |
| 26 | Last Login At | `last_login_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Timestamp of the last system access | `2026-08-26T16:00:00Z` |
| 27 | Consecutive Login Failure Count | `failed_login_count` | `integer` | N | N | - | Y | `0` | N | N | N | Y | Number of consecutive LOCAL login password failures. Reset to 0 on success; after 5 consecutive failures, status switches to LOCKED (requirement 1.3). The lock is not released automatically over time; reset to 0 when the login password is reset through an email link (rule_email_link_token_6). Not used for SSO accounts because the IdP manages failures | `0` |
| 28 | Password Change Date | `password_changed_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Time the login password (password_hash) was last changed. Used only for LOCAL accounts; NULL for SSO and SYSTEM accounts. The signature password change time is user_signature_credential.changed_at | `2026-08-01T09:00:00Z` |
| 29 | Password Change Required | `password_change_required` | `boolean` | N | N | - | Y | `FALSE` | N | N | N | Y | Whether a LOCAL account is on a temporary password. Invitations and login password resets both let the users set the password themselves through an email link without a temporary password (rule_app_user_13, rule_email_link_token_6), so there is currently no procedure that sets it to TRUE; it is set to FALSE on a reset through an email link. While TRUE, only the account setup screen (login password change) can be used after login. FALSE for SSO and SYSTEM accounts | `FALSE` |
| 30 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Record creation time (UTC) | `2026-08-01T00:00:00Z` |
| 31 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Record last update time (UTC) | `2026-08-26T16:00:00Z` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `rule_app_user_1` | Business validation | `email` | Email is stored as a value normalized by trimming leading/trailing whitespace and converting to lowercase (ck_app_user_email), and duplicates are not allowed based on the normalized value (email UQ). |
| `ck_app_user_2` | CHECK | `permission_level` | CHECK (permission_level IN ('SYSTEM_ADMIN','ADMIN','USER')) |
| `ck_app_user_3` | CHECK | `status` | CHECK (status IN ('ACTIVE','INACTIVE','LOCKED','INVITED')) |
| `ck_app_user_4` | CHECK | `auth_provider` | CHECK (auth_provider IN ('SSO','LOCAL')) |
| `ck_app_user_5` | CHECK | `account_type` | CHECK (account_type IN ('HUMAN','SYSTEM')) |
| `ck_app_user_6` | CHECK | `account_type, auth_provider, sso_issuer, sso_subject, password_hash, status` | CHECK ((account_type='SYSTEM' AND password_hash IS NULL AND sso_issuer IS NULL AND sso_subject IS NULL) OR (account_type='HUMAN' AND auth_provider='SSO' AND password_hash IS NULL AND ((sso_issuer IS NOT NULL AND sso_subject IS NOT NULL) OR (status='INVITED' AND sso_issuer IS NULL AND sso_subject IS NULL))) OR (account_type='HUMAN' AND auth_provider='LOCAL' AND (password_hash IS NOT NULL OR status='INVITED') AND sso_issuer IS NULL AND sso_subject IS NULL)) |
| `uq_app_user_7` | UNIQUE | `sso_issuer, sso_subject` | UNIQUE (sso_issuer, sso_subject) WHERE sso_subject IS NOT NULL |
| `rule_app_user_8` | Business validation | `auth_provider, organization_id, permission_level` | The auth_provider of a HUMAN account must match the sso_enabled of its organization (SSO if TRUE, LOCAL if FALSE). As an exception, in organizations with sso_enabled=TRUE, LOCAL is allowed only for emergency (break-glass) access accounts with permission_level=SYSTEM_ADMIN. |
| `rule_app_user_9` | Business validation | `account_type` | There is 1 account_type=SYSTEM account per DB, and it belongs to the organization_type=SYSTEM organization. It keeps permission_level=USER and status=ACTIVE and is excluded from login, electronic signatures, approval workflow assignments, and user_signature_credential creation. It is not deleted or deactivated. The limit of 1 per DB is enforced by uq_app_user_system_account. |
| `uq_app_user_system_account` | UNIQUE | `account_type` | UNIQUE (account_type) WHERE account_type = 'SYSTEM' |
| `rule_app_user_10` | Business validation | `permission_level` | SYSTEM_ADMIN is granted only to the platform developer's operations staff; customer administrators use ADMIN. SYSTEM_ADMIN accounts belong only to the organization_type=VENDOR organization, and all HUMAN accounts of the VENDOR organization are SYSTEM_ADMIN. Users with an administrator level also do not bypass the rules for electronic signature identity verification, assignment, and author/reviewer/approver separation. |
| `rule_app_user_11` | Business validation | `auth_provider` | Emergency (break-glass) access accounts (LOCAL accounts in organizations with sso_enabled=TRUE) cannot be used for electronic signatures or approval workflow assignments, and their login and usage history is recorded in the Audit Trail. The allowed number and the custody/usage procedures are defined by operating policy (SOP) (pending decision). LOCAL accounts in organizations not using SSO can sign and perform approval workflow actions as general users. |
| `rule_app_user_12` | Business validation | `password_hash, previous_password_hash, status, failed_login_count` | For LOCAL accounts, 5 consecutive login password failures switch status to LOCKED; the lock is not released automatically over time and is released only when a new password is set through a login password reset email link (rule_email_link_token_6, requested by the users themselves or sent by an administrator). When the password is changed or reset, the same value as the immediately previous password (previous_password_hash) is not allowed (requirement 1.3). The password must be at least 10 characters long and contain at least 1 each of letters, digits, and special characters, and it must be changed once 180 days have passed since password_changed_at (requirement 1.3). The length, composition, and expiry days are managed as operating settings. Consecutive failures are counted in failed_login_count; when the account is locked, ACCOUNT_LOCKED is recorded in the Audit Trail, and when the password is changed, PASSWORD_CHANGE is recorded in the Audit Trail. |
| `ck_app_user_failed_login` | CHECK | `failed_login_count` | CHECK (failed_login_count >= 0) |
| `ck_app_user_previous_password` | CHECK | `auth_provider, previous_password_hash` | CHECK (previous_password_hash IS NULL OR auth_provider = 'LOCAL') |
| `ck_app_user_email` | CHECK | `email` | CHECK (email = lower(trim(email))) |
| `ck_app_user_full_name` | CHECK | `status, full_name` | CHECK (status = 'INVITED' OR full_name IS NOT NULL) |
| `ck_app_user_password_change` | CHECK | `auth_provider, password_change_required` | CHECK (password_change_required = FALSE OR auth_provider = 'LOCAL') |
| `rule_app_user_13` | Business validation | `status, full_name, department_name, sso_issuer, sso_subject, password_hash` | A user with edit permission on the Accounts and Permissions (ACCOUNTS) menu can invite several accounts at once by specifying emails, permission levels, and roles; SYSTEM_ADMIN and ADMIN have this permission through their level. An invitation creates an account row with status=INVITED and immediately grants the selected roles (including VIEWER, rule_user_role_2) and the selected permission level. The levels that can be invited depend on the inviting user's level. A system administrator (SYSTEM_ADMIN) invites system administrators and customer admins (ADMIN), a customer admin (ADMIN) invites customer admins and general users (USER), and a general user (USER) with edit permission on the ACCOUNTS menu invites general users only. SYSTEM_ADMIN accounts belong to the developer (VENDOR) organization, and other accounts belong to customer organizations (rule_app_user_10). The invitation email does not contain a password; it carries an invitation link (email_link_token, purpose=INVITATION), which is valid for 7 days (an operating setting), and a resend revokes the previous link. For an organization that uses SSO, when the user enters through the link and logs in with SSO, if the email confirmed by the IdP matches the invited email, the account stores sso_issuer and sso_subject, fills the name from the IdP information, and switches to ACTIVE. The department is entered by a user with an administrator level through account editing. For an organization that does not use SSO, the account switches to ACTIVE once the name and department are entered and the login password is set at the first entry through the link. The electronic signature password can be set at the first entry or later. An INVITED account cannot be used for approval assignment or electronic signatures. A user who can invite can resend the invitation email to, or cancel the invitation of, an account that has not entered yet (INVITED) at a level the user can manage (SYSTEM_ADMIN: all levels; ADMIN: all levels except SYSTEM_ADMIN; USER: USER); the invitation of an account that has entered even once cannot be canceled (accounts are not deleted and are managed by status). Invitations (CREATE, target app_user), resends (CREATE, target email_link_token), and invitation cancellations (DELETE, target app_user) are recorded in the Audit Trail (menu_code=ACCOUNTS). Canceling an invitation deletes, in the same transaction, the account row and that account's invitation links (email_link_token), business roles (user_role), access permissions (access_permission_grant), inventory business roles (inventory_role_grant), and group memberships (user_group_member), and the single DELETE in the Audit Trail keeps the reason "초대 취소" (invitation canceled) and, as old values, the email, organization, permission level, roles, login method, status, and the numbers of deleted rows. The role and permission rows deleted with it are not recorded separately as PERMISSION_CHANGE per row. If other data references the account, nothing is deleted and the whole operation is rolled back. Inviting the same email again creates a new account row. |
| `ck_app_user_all_projects` | CHECK | `account_type, all_projects_access` | CHECK (all_projects_access = FALSE OR account_type = 'HUMAN') |
| `rule_app_user_14` | Business validation | `all_projects_access` | For accounts with all_projects_access=TRUE, an access_permission_grant row (scope_type=PROJECT, individual) for the project is created in the same transaction when a project is created. Administrators can remove the permission per project by setting that row to is_active=FALSE, and a removed project is not granted again automatically. The permissions of the automatically created rows (view, edit, dispose) and whether rows are also created for projects that already exist when the account is created are pending decision. |

#### Business Rules

Multiple business roles are managed in user_role, and membership in multiple groups in user_group_member. Active/inactive on screens corresponds to ACTIVE/INACTIVE. Manages account lock status, password information, and access times.

The login method is determined by the sso_enabled of the account's organization. HUMAN accounts in organizations using SSO have auth_provider=SSO, and the account is matched by comparing the (issuer, identifier) of the IdP authentication result with (sso_issuer, sso_subject). The platform does not hold login passwords for SSO accounts, and password_hash stays NULL. HUMAN accounts in organizations not using SSO have auth_provider=LOCAL and log in with email and password_hash. The identifier for screen display and invitations is the email; in SSO matching, email is used only for secondary confirmation. If there is no matching account, the password does not match, the account is INACTIVE or LOCKED, or it is the SYSTEM account, login is rejected and recorded in audit_trail as LOGIN_FAILED.

In organizations using SSO, auth_provider=LOCAL is allowed only for SYSTEM_ADMIN accounts for emergency access (break-glass), such as during an IdP failure. Emergency (break-glass) access accounts log in with password_hash and cannot be used for electronic signatures or approval workflow assignments, and all of their login and usage history is recorded in the Audit Trail. They are not used in normal operation, and their existence is reviewed periodically. LOCAL accounts in organizations not using SSO are not emergency (break-glass) access accounts and are used for regular business work and signatures.

Electronic signature re-authentication uses the signature-only password in user_signature_credential, regardless of the login method. The signature password is managed separately from the login password, and it is not rejected even if it is the same as the login password.

account_type=SYSTEM is the account that represents the performer of batch/automated processing. Only 1 exists per DB, it belongs to the SYSTEM organization, and it is used as an FK value such as created_by/updated_by/requested_by in seed and batch processing. In the Audit Trail, this account's user_id is recorded as actor_id together with actor_type=SYSTEM or BATCH.

Permission levels (SYSTEM_ADMIN=platform developer administrator, ADMIN=customer administrator, USER=general user) and per-menu/per-project access permissions are managed separately. Administrator levels are managed only in permission_level, not in the role table.

[↑ Back to top](#top)

---

<a id="table-role"></a>
### 3. Role (`role`)

| Item | Definition |
|---|---|
| Description | Master of permission roles such as author, reviewer, and approver |
| Primary Key | `role_id` |
| Main References (FK) | - |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 32 | Role ID | `role_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Unique role/permission identifier | `00000000-0000-0000-0000-000000000001` |
| 33 | Role Code | `role_code` | `varchar(50)` | N | N | - | Y | - | Y | Y | N | Y | AUTHOR=author, REVIEWER=reviewer, APPROVER=approver, VIEWER=viewer. Administrator levels (SYSTEM_ADMIN/ADMIN) are not business roles, so they are not stored in role but managed in app_user.permission_level | `AUTHOR` |
| 34 | Role Name | `role_name` | `varchar(100)` | N | N | - | Y | - | N | Y | N | Y | Display name of the business role on the account screen. Multiple roles can be granted to 1 user. | `Author` |
| 35 | Description | `description` | `text` | N | N | - | N | - | N | N | N | Y | Description of the detailed permission scope of the role | `Permission to author and submit business items` |
| 36 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Record creation time (UTC) | `2026-08-01T00:00:00Z` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `ck_role_1` | CHECK | `role_code` | CHECK (role_code IN ('AUTHOR','REVIEWER','APPROVER','VIEWER')) |

#### Business Rules

Menu/project view, edit, and dispose permissions are stored in access_permission_grant, and inventory business roles in inventory_role_grant.

[↑ Back to top](#top)

---

<a id="table-user_role"></a>
### 4. User Role (`user_role`)

| Item | Definition |
|---|---|
| Description | User-role mapping information |
| Primary Key | `user_role_id` |
| Main References (FK) | `user_id, role_id, created_by, updated_by` |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period. Exception: rows of an INVITED account whose invitation is canceled are deleted (rule_app_user_13) |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 37 | Mapping ID | `user_role_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Unique user-role mapping identifier. Duplicate (user_id, role_id) is not allowed among active (is_active=TRUE) rows. Role revocation is handled with is_active=FALSE, and the row is not deleted (exception: invitation cancellation, rule_app_user_13). | `00000000-0000-0000-0000-000000000001` |
| 38 | User ID | `user_id` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |
| 39 | Role ID | `role_id` | `uuid` | N | Y | `role.role_id` | Y | - | N | Y | N | Y | References role.role_id | `00000000-0000-0000-0000-000000000001` |
| 40 | Active | `is_active` | `boolean` | N | N | - | Y | `TRUE` | N | Y | N | Y | Whether the role grant is active. Changed to FALSE when the role is revoked; the row is not deleted (exception: invitation cancellation, rule_app_user_13) | `TRUE` |
| 41 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Record creation time (UTC) | `2026-08-01T00:00:00Z` |
| 42 | Created By ID | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | User who granted the role | `00000000-0000-0000-0000-000000000001` |
| 43 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Record last update time (UTC) | `2026-08-01T00:00:00Z` |
| 44 | Updated By ID | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | User who last modified or revoked the role grant | `00000000-0000-0000-0000-000000000001` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `uq_user_role_1` | UNIQUE | `user_id, role_id, is_active` | UNIQUE (user_id, role_id) WHERE is_active=TRUE |
| `rule_user_role_2` | Business validation | `user_id, role_id, is_active` | An account_type=HUMAN account always holds the VIEWER role in active status. VIEWER is granted together when the account is created (including by invitation); it is included automatically even when other roles are selected, and it cannot be revoked (is_active=FALSE). |

[↑ Back to top](#top)

---

<a id="table-user_group"></a>
### 5. User Group (`user_group`)

| Item | Definition |
|---|---|
| Description | Manages basic information and active status of user groups per organization |
| Primary Key | `user_group_id` |
| Main References (FK) | `organization_id, created_by, updated_by` |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 45 | User Group ID | `user_group_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Unique user group identifier | `00000000-0000-0000-0000-000000000001` |
| 46 | Organization ID | `organization_id` | `uuid` | N | Y | `organization.organization_id` | Y | - | N | Y | N | Y | Organization to which the user group belongs | `00000000-0000-0000-0000-000000000001` |
| 47 | Group Code | `group_code` | `varchar(50)` | N | N | - | Y | - | N | Y | N | Y | Code identifying the user group within the organization. Duplicate (organization_id, group_code) is not allowed among rows where deleted_at IS NULL and is_active is TRUE. | `QA_REVIEWER_GROUP` |
| 48 | Group Name | `group_name` | `varchar(100)` | N | N | - | Y | - | N | Y | N | Y | Group name displayed to users | `QA Reviewer Group` |
| 49 | Group Description | `description` | `text` | N | N | - | N | - | N | N | N | Y | Description of the purpose and permission scope of the group | `Group of QA review assignees for Validation documents` |
| 50 | In Use | `is_active` | `boolean` | N | N | - | Y | `TRUE` | N | Y | N | Y | Whether the user group is active | `TRUE` |
| 51 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | User group creation time (UTC) | `2026-09-14T09:00:00Z` |
| 52 | Created By ID | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | User who created the user group | `00000000-0000-0000-0000-000000000001` |
| 53 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | User group last update time (UTC) | `2026-09-14T09:00:00Z` |
| 54 | Updated By ID | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | User who last updated the user group | `00000000-0000-0000-0000-000000000001` |
| 55 | Deleted At | `deleted_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | User group soft-deletion time | `2026-09-15T09:00:00Z` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `uq_user_group_1` | UNIQUE | `organization_id, group_code, deleted_at, is_active` | UNIQUE (organization_id, group_code) WHERE deleted_at IS NULL AND is_active=TRUE |

[↑ Back to top](#top)

---

<a id="table-user_group_member"></a>
### 6. User Group Member (`user_group_member`)

| Item | Definition |
|---|---|
| Description | Manages the N:M relationship between users and user groups, and the status and period of group membership |
| Primary Key | `user_group_member_id` |
| Main References (FK) | `user_group_id, user_id, created_by, updated_by` |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period. Exception: rows of an INVITED account whose invitation is canceled are deleted (rule_app_user_13) |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 56 | Group Member ID | `user_group_member_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Unique user group member mapping identifier | `00000000-0000-0000-0000-000000000001` |
| 57 | User Group ID | `user_group_id` | `uuid` | N | Y | `user_group.user_group_id` | Y | - | N | Y | N | Y | User group to which the member belongs | `00000000-0000-0000-0000-000000000001` |
| 58 | User ID | `user_id` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | User included in the group. Duplicate (user_group_id, user_id) is not allowed among rows where deleted_at IS NULL and member_status is ACTIVE. | `00000000-0000-0000-0000-000000000001` |
| 59 | Member Status | `member_status` | `varchar(20)` | N | N | - | Y | `'ACTIVE'` | N | Y | N | Y | Group member status. ACTIVE, INACTIVE, WITHDRAWN | `ACTIVE` |
| 60 | Joined At | `joined_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Time the user was added to the group | `2026-09-14T09:00:00Z` |
| 61 | Left At | `left_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Time the user's group membership ended. NULL if the user is currently a member | `2026-09-15T09:00:00Z` |
| 62 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Group member mapping creation time (UTC) | `2026-09-14T09:00:00Z` |
| 63 | Created By ID | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | User who registered the group member | `00000000-0000-0000-0000-000000000001` |
| 64 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Group member mapping last update time (UTC) | `2026-09-14T09:00:00Z` |
| 65 | Updated By ID | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | User who last updated the group member mapping | `00000000-0000-0000-0000-000000000001` |
| 66 | Deleted At | `deleted_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Group member mapping soft-deletion time | `2026-09-15T09:00:00Z` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `uq_user_group_member_1` | UNIQUE | `user_group_id, user_id, deleted_at, member_status` | UNIQUE (user_group_id, user_id) WHERE deleted_at IS NULL AND member_status='ACTIVE' |
| `ck_user_group_member_status` | CHECK | `member_status` | CHECK (member_status IN ('ACTIVE','INACTIVE','WITHDRAWN')) |

#### Business Rules

A user may join multiple groups. Group-based permissions are aggregated from the active groups the user belongs to.

[↑ Back to top](#top)

---

<a id="table-group_role"></a>
### 7. User Group Role (`group_role`)

| Item | Definition |
|---|---|
| Description | Grants roles to user groups and manages their global or per-project scope |
| Primary Key | `group_role_id` |
| Main References (FK) | `user_group_id, role_id, project_id, created_by, updated_by` |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 67 | Group Role ID | `group_role_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Unique identifier of the permission mapping between a user group and a role | `00000000-0000-0000-0000-000000000001` |
| 68 | User Group ID | `user_group_id` | `uuid` | N | Y | `user_group.user_group_id` | Y | - | N | Y | N | Y | User group that receives the role | `00000000-0000-0000-0000-000000000001` |
| 69 | Role ID | `role_id` | `uuid` | N | Y | `role.role_id` | Y | - | N | Y | N | Y | Role granted to the group | `00000000-0000-0000-0000-000000000001` |
| 70 | Permission Scope Type | `scope_type` | `varchar(20)` | N | N | - | Y | `'GLOBAL'` | N | Y | N | Y | Scope of the group role. GLOBAL, PROJECT | `PROJECT` |
| 71 | Project ID | `project_id` | `uuid` | N | Y | `validation_project.project_id` | N | - | N | Y | N | Y | Required when scope_type is PROJECT. NULL when GLOBAL. The correspondence between scope and NULL is validated by a CHECK constraint | `00000000-0000-0000-0000-000000000001` |
| 72 | In Use | `is_active` | `boolean` | N | N | - | Y | `TRUE` | N | Y | N | Y | Whether the group role mapping is in use. The per-scope duplicate prohibition applies to rows where deleted_at IS NULL and is_active is TRUE. GLOBAL is based on (user_group_id, role_id), and PROJECT on (user_group_id, role_id, project_id). | `TRUE` |
| 73 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Group role mapping creation time (UTC) | `2026-09-14T09:00:00Z` |
| 74 | Created By ID | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | User who granted the group role | `00000000-0000-0000-0000-000000000001` |
| 75 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Group role mapping last update time (UTC) | `2026-09-14T09:00:00Z` |
| 76 | Updated By ID | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | User who last updated the group role mapping | `00000000-0000-0000-0000-000000000001` |
| 77 | Deleted At | `deleted_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Group role mapping soft-deletion time | `2026-09-15T09:00:00Z` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `ck_group_role_1` | CHECK | `scope_type, project_id` | CHECK ((scope_type='GLOBAL' AND project_id IS NULL) OR (scope_type='PROJECT' AND project_id IS NOT NULL)) |
| `uq_group_role_global` | UNIQUE | `user_group_id, role_id, scope_type, is_active, deleted_at` | UNIQUE (user_group_id, role_id) WHERE scope_type='GLOBAL' AND is_active=TRUE AND deleted_at IS NULL |
| `uq_group_role_project` | UNIQUE | `user_group_id, role_id, project_id, scope_type, is_active, deleted_at` | UNIQUE (user_group_id, role_id, project_id) WHERE scope_type='PROJECT' AND is_active=TRUE AND deleted_at IS NULL |

#### Business Rules

Business role mapping for groups. The per-menu and per-project permission checkboxes on screens are managed in access_permission_grant.

[↑ Back to top](#top)

---

<a id="table-access_permission_grant"></a>
### 8. Menu/Project Access Permission (`access_permission_grant`)

| Item | Definition |
|---|---|
| Description | Screen view/edit/dispose permissions granted to an individual or a group |
| Primary Key | `grant_id` |
| Main References (FK) | `user_id, user_group_id, project_id, created_by, updated_by` |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period. Exception: rows of an INVITED account whose invitation is canceled are deleted (rule_app_user_13) |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 78 | Permission ID | `grant_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Unique identifier of this row | `00000000-0000-0000-0000-000000000001` |
| 79 | Individual User ID | `user_id` | `uuid` | N | Y | `app_user.user_id` | N | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |
| 80 | User Group ID | `user_group_id` | `uuid` | N | Y | `user_group.user_group_id` | N | - | N | Y | N | Y | References user_group.user_group_id | `00000000-0000-0000-0000-000000000001` |
| 81 | Permission Scope | `scope_type` | `varchar(20)` | N | N | - | Y | - | N | N | N | Y | MENU=menu, PROJECT=project | `MENU` |
| 82 | Menu Code | `menu_code` | `varchar(40)` | N | N | - | N | - | N | N | N | Y | INVENTORY / PROJECT / LIBRARY / AUDIT_TRAIL / ACCOUNTS. A subset of the same code system as audit_trail.menu_code, used only for screen menu-level permissions. Regulatory basis management is included in the LIBRARY menu. Required for MENU scope | `LIBRARY` |
| 83 | Project ID | `project_id` | `uuid` | N | Y | `validation_project.project_id` | N | - | N | Y | N | Y | Required for PROJECT scope. NULL for MENU scope | `00000000-0000-0000-0000-000000000001` |
| 84 | Can View | `can_view` | `boolean` | N | N | - | Y | `FALSE` | N | N | N | Y | View checkbox on the screen | `FALSE` |
| 85 | Can Edit | `can_edit` | `boolean` | N | N | - | Y | `FALSE` | N | N | N | Y | Edit checkbox on the screen | `FALSE` |
| 86 | Can Dispose | `can_dispose` | `boolean` | N | N | - | Y | `FALSE` | N | N | N | Y | Dispose checkbox on the project permission screen. FALSE for menu scope | `FALSE` |
| 87 | Active | `is_active` | `boolean` | N | N | - | Y | `TRUE` | N | N | N | Y | Changed to FALSE when the permission is revoked | `TRUE` |
| 88 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Creation time value | `2026-09-01T00:00:00Z` |
| 89 | Created By | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |
| 90 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Update time value | `2026-09-01T00:00:00Z` |
| 91 | Updated By | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `ck_access_permission_grant_1` | CHECK | `user_id, user_group_id` | CHECK ((user_id IS NOT NULL AND user_group_id IS NULL) OR (user_id IS NULL AND user_group_id IS NOT NULL)) |
| `ck_access_permission_grant_2` | CHECK | `scope_type, menu_code, project_id, can_dispose` | CHECK ((scope_type='MENU' AND menu_code IS NOT NULL AND project_id IS NULL AND can_dispose=FALSE) OR (scope_type='PROJECT' AND project_id IS NOT NULL AND menu_code IS NULL)) |
| `rule_access_permission_grant_3` | Business validation | `can_edit` | If can_edit or can_dispose is TRUE, can_view must also be TRUE. can_edit for the Audit Trail menu (menu_code=AUDIT_TRAIL) is FALSE. |
| `rule_access_permission_grant_4` | Business validation | - | Duplicate active permissions are not allowed within each combination: individual+menu, group+menu, individual+project, and group+project. |
| `uq_access_user_id_menu` | UNIQUE | `user_id, menu_code, is_active, scope_type` | UNIQUE (user_id, menu_code) WHERE is_active=TRUE AND user_id IS NOT NULL AND scope_type='MENU' |
| `uq_access_user_id_project` | UNIQUE | `user_id, project_id, is_active, scope_type` | UNIQUE (user_id, project_id) WHERE is_active=TRUE AND user_id IS NOT NULL AND scope_type='PROJECT' |
| `uq_access_user_group_id_menu` | UNIQUE | `user_group_id, menu_code, is_active, scope_type` | UNIQUE (user_group_id, menu_code) WHERE is_active=TRUE AND user_group_id IS NOT NULL AND scope_type='MENU' |
| `uq_access_user_group_id_project` | UNIQUE | `user_group_id, project_id, is_active, scope_type` | UNIQUE (user_group_id, project_id) WHERE is_active=TRUE AND user_group_id IS NOT NULL AND scope_type='PROJECT' |
| `ck_access_view_required` | CHECK | `can_edit, can_dispose, can_view` | CHECK ((NOT can_edit AND NOT can_dispose) OR can_view) |
| `ck_access_permission_grant_menu` | CHECK | `menu_code` | CHECK (menu_code IS NULL OR menu_code IN ('INVENTORY','PROJECT','LIBRARY','AUDIT_TRAIL','ACCOUNTS')) |

#### Business Rules

Effective permissions on screens are calculated by combining direct individual grants with grants from the active groups the user belongs to. Results inherited from groups are not stored again as direct per-user permissions. Accounts with app_user.all_projects_access=TRUE automatically receive an individual PROJECT row for each project when it is created (rule_app_user_14), and removal per project is handled by setting that row to is_active=FALSE.

Final permissions are computed by first confirming that the account is active, then combining with OR, per function, the direct individual permissions in the relevant menu/project scope and the permissions granted to active groups through the user's active memberships. Anything not granted is not allowed. Edit and dispose require both the corresponding access permission and the business role, and review and approval additionally check for an assignment in the current Workflow or a valid substitute assignment. Access permissions do not automatically grant approval roles, and business roles do not automatically grant access permissions either.

The permission level determines the scope of administrative functions; global roles are computed from user_role and GLOBAL group_role, and project roles from project_member and the PROJECT group_role of the relevant project. For inventory work, inventory_role_grant applies. Administrators also do not bypass the rules for electronic signature identity verification, assignment, author/reviewer/approver separation, and locking of approved original content. Permission changes and group withdrawal/deactivation are reflected in effective permissions from the next request onward, and the server makes the final determination.

[↑ Back to top](#top)

---

<a id="table-inventory_role_grant"></a>
### 9. Inventory Business Role (`inventory_role_grant`)

| Item | Definition |
|---|---|
| Description | Inventory author / reviewer / approver / disposal authority holder selections for individuals and groups |
| Primary Key | `grant_id` |
| Main References (FK) | `user_id, user_group_id, created_by, updated_by` |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period. Exception: rows of an INVITED account whose invitation is canceled are deleted (rule_app_user_13) |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 92 | Inventory Role ID | `grant_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Unique identifier of this row | `00000000-0000-0000-0000-000000000001` |
| 93 | Individual User ID | `user_id` | `uuid` | N | Y | `app_user.user_id` | N | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |
| 94 | User Group ID | `user_group_id` | `uuid` | N | Y | `user_group.user_group_id` | N | - | N | Y | N | Y | References user_group.user_group_id | `00000000-0000-0000-0000-000000000001` |
| 95 | Inventory Role | `role_code` | `varchar(20)` | N | N | - | Y | - | N | N | N | Y | AUTHOR=author, REVIEWER=reviewer, APPROVER=approver, DISPOSER=disposal authority holder | `APPROVER` |
| 96 | Active | `is_active` | `boolean` | N | N | - | Y | `TRUE` | N | N | N | Y | Active flag value | `TRUE` |
| 97 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Creation time value | `2026-09-01T00:00:00Z` |
| 98 | Created By | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |
| 99 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Update time value | `2026-09-01T00:00:00Z` |
| 100 | Updated By | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `ck_inventory_role_grant_1` | CHECK | `user_id, user_group_id` | CHECK ((user_id IS NOT NULL AND user_group_id IS NULL) OR (user_id IS NULL AND user_group_id IS NOT NULL)) |
| `ck_inventory_role_grant_2` | CHECK | `role_code` | CHECK (role_code IN ('AUTHOR','REVIEWER','APPROVER','DISPOSER')) |
| `rule_inventory_role_grant_3` | Business validation | - | Duplicates are not allowed for each combination of active individual + role and active group + role. |
| `uq_inventory_user_id` | UNIQUE | `user_id, role_code, is_active` | UNIQUE (user_id, role_code) WHERE is_active=TRUE AND user_id IS NOT NULL |
| `uq_inventory_user_group_id` | UNIQUE | `user_group_id, role_code, is_active` | UNIQUE (user_group_id, role_code) WHERE is_active=TRUE AND user_group_id IS NOT NULL |

#### Business Rules

These are inventory permissions assigned on screen, separate from the account's general business roles. Individual grants and inheritance from active groups are combined.

[↑ Back to top](#top)

---

<a id="table-user_signature_credential"></a>
### 10. Electronic Signature Password (`user_signature_credential`)

| Item | Definition |
|---|---|
| Description | Manages the hash, status, expiry, and lock of the password dedicated to electronic signature re-authentication. Kept separate from the login password so that identity verification at signing is performed even in SSO environments |
| Primary Key | `credential_id` |
| Main References (FK) | `user_id, reset_requested_by, created_by, updated_by` |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period. The row is not deleted even after the account is deactivated. |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 101 | Signature Credential ID | `credential_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Unique identifier of this row | `00000000-0000-0000-0000-000000000001` |
| 102 | User ID | `user_id` | `uuid` | N | Y | `app_user.user_id` | Y | - | Y | Y | N | Y | User who owns the signature password. 1 row per user (1:1); only account_type=HUMAN accounts are allowed | `00000000-0000-0000-0000-000000000001` |
| 103 | Signature Password Hash | `signature_password_hash` | `varchar(255)` | N | N | - | N | - | N | N | Y | N | Hash of the password dedicated to electronic signature re-authentication. Managed separately from the login password (app_user.password_hash); it is not rejected even if it is the same as the login password. NULL in NOT_SET status. Not included in responses, exports, Audit JSON, or signed_payload; Audit=N is maintained | `[REDACTED_PASSWORD_HASH]` |
| 104 | Previous Signature Password Hash | `previous_signature_password_hash` | `varchar(255)` | N | N | - | N | - | N | N | Y | N | Hash of the immediately previous signature password. Used to reject the same value as the previous password when changing or resetting it (requirement 1.3). NULL if it has never been changed or reset. Not included in responses, exports, Audit JSON, or signed_payload; Audit=N is maintained | `[REDACTED_PASSWORD_HASH]` |
| 105 | Credential Status | `credential_status` | `varchar(20)` | N | N | - | Y | `'NOT_SET'` | N | Y | N | Y | NOT_SET=not set (cannot sign), ACTIVE=usable, LOCKED=locked after 5 consecutive failures (released by a self-service email reset or an administrator reset), RESET_REQUIRED=awaiting reset by the user after an administrator reset request | `ACTIVE` |
| 106 | Initial Set At | `set_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Time the user first set the signature password | `2026-09-01T09:00:00Z` |
| 107 | Signing Means Acknowledged At | `acknowledged_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Time the user checked 'I confirm that this password becomes my means of signing once I receive electronic signature permission' on the signature password setup screen. Setting is possible only after checking it; NULL while NOT_SET | `2026-09-01T09:00:00Z` |
| 108 | Last Changed At | `changed_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Time the signature password was last changed. Basis for expiry calculation | `2026-09-01T09:00:00Z` |
| 109 | Expires At | `expires_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | changed_at plus the expiry period (180 days, requirement 1.3, an operating setting). Once passed, signing is not possible even if ACTIVE; recalculated after a change | `2026-12-01T09:00:00Z` |
| 110 | Consecutive Failure Count | `failed_attempt_count` | `integer` | N | N | - | Y | `0` | N | N | N | Y | Number of consecutive signature password re-authentication failures. Reset to 0 on success; after 5 consecutive failures, switches to LOCKED (requirement 1.3). Reset to 0 when a new signature password is set through a self-service email reset or after an administrator reset | `0` |
| 111 | Reset Requested By ID | `reset_requested_by` | `uuid` | N | Y | `app_user.user_id` | N | - | N | Y | N | Y | Administrator who switched the status to RESET_REQUIRED. Administrators can only request a reset and cannot set the password value | `00000000-0000-0000-0000-000000000001` |
| 112 | Reset Requested At | `reset_requested_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Time the status was switched to RESET_REQUIRED | `2026-09-01T09:00:00Z` |
| 113 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Created At | `2026-09-01T00:00:00Z` |
| 114 | Created By | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |
| 115 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Updated At | `2026-09-01T00:00:00Z` |
| 116 | Updated By | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `uq_user_signature_credential_1` | UNIQUE | `user_id` | UNIQUE (user_id) |
| `ck_user_signature_credential_2` | CHECK | `credential_status` | CHECK (credential_status IN ('NOT_SET','ACTIVE','LOCKED','RESET_REQUIRED')) |
| `ck_user_signature_credential_3` | CHECK | `credential_status, signature_password_hash` | CHECK ((credential_status='NOT_SET' AND signature_password_hash IS NULL) OR (credential_status<>'NOT_SET' AND signature_password_hash IS NOT NULL)) |
| `ck_user_signature_credential_4` | CHECK | `failed_attempt_count` | CHECK (failed_attempt_count >= 0) |
| `ck_user_signature_credential_6` | CHECK | `credential_status, reset_requested_by, reset_requested_at` | CHECK (credential_status <> 'RESET_REQUIRED' OR (reset_requested_by IS NOT NULL AND reset_requested_at IS NOT NULL)) |
| `rule_user_signature_credential_7` | Business validation | `user_id` | user_id allows only account_type=HUMAN accounts. No row is created for SYSTEM accounts or emergency (break-glass) access accounts (LOCAL accounts in organizations that use SSO). A row is created for LOCAL accounts in organizations that do not use SSO. |
| `rule_user_signature_credential_8` | Business validation | `signature_password_hash, previous_signature_password_hash` | Setting and changing are performed only by the users themselves, who verify their identity with the current signature password. For initial setup (NOT_SET) and reset (RESET_REQUIRED), the current signature password cannot be used, so identity is verified by login re-authentication (SSO for SSO accounts, the login password for LOCAL accounts). For a self-service email reset, identity is verified by a valid email link together with a logged-in session of the same account (email_link_token). Administrators can only switch the status to RESET_REQUIRED; a NOT_SET status is not switched and remains as is. Administrators cannot set or view the value. The new password cannot be the same as the immediately previous password (previous_signature_password_hash) (requirement 1.3). The new password must be at least 10 characters long and contain at least 1 each of letters, digits, and special characters (requirement 1.3; the same criteria as the login password in rule_app_user_12). The length and composition are managed as operating settings. |
| `rule_user_signature_credential_9` | Business validation | `credential_status, failed_attempt_count, expires_at` | On re-authentication failure, failed_attempt_count is incremented, and after 5 consecutive failures the status switches to LOCKED (requirement 1.3). The lock is not released automatically over time. When the user resets the password directly through an email link (email_link_token), or sets a new signature password after login re-authentication following an administrator reset (switch to RESET_REQUIRED), the status returns to ACTIVE and failed_attempt_count is reset to 0. On success, it is reset to 0. When expires_at passes, signing is refused and a change is required. The expiry period is 180 days (requirement 1.3) and is managed as an operating setting. The user is notified to change it 7, 3, and 1 days before expiry. |
| `rule_user_signature_credential_10` | Business validation | - | Setting/changing is recorded as SIGNATURE_PASSWORD_SET, administrator reset requests and self-service reset email requests as SIGNATURE_PASSWORD_RESET, re-authentication failures as SIGNATURE_FAILED, and locking/unlocking as an UPDATE that changes credential_status, in the Audit Trail (menu_code=AUTH). Hashes, plaintext, and input values are not recorded. |
| `ck_user_signature_credential_11` | CHECK | `credential_status, acknowledged_at` | CHECK (credential_status = 'NOT_SET' OR acknowledged_at IS NOT NULL) |

#### Business Rules

Electronic signature re-authentication is performed only with the signature-only password in this table. In organizations that use SSO, the platform does not hold the login password, so identity verification for electronic signatures (the two components of identification code + password under 21 CFR Part 11 §11.200(a)) is satisfied with a signature password separate from login. Organizations that do not use SSO also apply the same procedure and keep the login password and the signature password separate. The same procedure applies regardless of the login method (SSO/LOCAL).

Users whose credential_status is NOT_SET, LOCKED, or RESET_REQUIRED, or whose expires_at has passed, cannot perform submission, review, approval, rejection, withdrawal, disposal, test execution confirmation, or abort that requires an electronic signature. The screen requires setting or changing the password first, before signing.

Re-authentication processing order: on a signature request, lock the row for the signer's user_id, confirm that it is ACTIVE, not expired, and not locked, and then compare the input value with the hash. On success, reset failed_attempt_count to 0 and, in the same transaction, commit the electronic_signature row (authentication_method=SIGNATURE_PASSWORD, authentication_result=SUCCESS) together with the target status transition and audit trail record. On failure, no signature row is created; only the failure count increment and the SIGNATURE_FAILED audit trail record are saved.

The plaintext password, hash, and input values are not included in electronic_signature.signed_payload, the old_values/new_values of audit_trail, or API response bodies. When the account becomes INACTIVE or LOCKED, this row is kept but signing is refused. On account reactivation, if credential_status is NOT_SET, it remains NOT_SET (initial setup required); any other status is switched to RESET_REQUIRED to require a reset. In this case, reset_requested_by and reset_requested_at record the administrator who performed the reactivation and the time.

[↑ Back to top](#top)

---

<a id="table-login_session"></a>
### 11. Login Session (`login_session`)

| Item | Definition |
|---|---|
| Description | Access session and its end history, kept as 1 row per user login. Only the hash of the cookie token is stored |
| Primary Key | `session_id` |
| Main References (FK) | `user_id` |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period. Because it also serves as the login history, rows are not physically deleted and are ended with ended_at |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 117 | Session ID | `session_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Session identifier. The same value is recorded in audit_trail.session_id | `00000000-0000-0000-0000-000000000001` |
| 118 | User ID | `user_id` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | Logged-in user. Only account_type=HUMAN accounts are allowed | `00000000-0000-0000-0000-000000000001` |
| 119 | Token Hash | `token_hash` | `varchar(64)` | N | N | - | Y | - | Y | Y | Y | N | SHA-256 of the cookie session token as 64 lowercase characters. The raw token is not stored; this hash is not included in responses, exports, or Audit JSON, and Audit=N is kept | `[REDACTED_TOKEN_HASH]` |
| 120 | Authentication Method | `auth_provider` | `varchar(20)` | N | N | - | Y | - | N | N | N | Y | Login method of this session. SSO / LOCAL. The value of app_user.auth_provider at login time | `SSO` |
| 121 | Login Time | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Session creation (login) time | `2026-10-23T00:00:00Z` |
| 122 | Last Activity Time | `last_seen_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | N | Time the last request with this session was processed. Used to determine the idle timeout. Excluded from Audit because it is updated on every request. Chatbot answer-check (polling) and stream keep-alive requests do not update it (rule_ai_chat_message_9) | `2026-10-23T00:25:00Z` |
| 123 | Expiry Time | `expires_at` | `timestamptz` | N | N | - | Y | - | N | N | N | N | Session expiry time. Excluded from Audit because it may be updated on every request | `2026-10-23T08:00:00Z` |
| 124 | End Time | `ended_at` | `timestamptz` | N | N | - | N | - | N | Y | N | Y | Session end time. NULL while in progress | `2026-10-23T00:55:00Z` |
| 125 | End Reason | `end_reason` | `varchar(20)` | N | N | - | N | - | N | N | N | Y | LOGOUT=user logout, IDLE_TIMEOUT=idle time exceeded, EXPIRED=maximum session time expired, FORCED=forced termination due to account deactivation or lock or a login method change, PASSWORD_CHANGED=ended due to a login password change, DUPLICATE_LOGIN=ended due to a new login of the same account. NULL while in progress | `IDLE_TIMEOUT` |
| 126 | Client IP Address | `client_ip` | `varchar(45)` | N | N | - | N | - | N | N | Y | Y | IP of the client that logged in | `192.0.2.10` |
| 127 | Client Information | `user_agent` | `varchar(500)` | N | N | - | N | - | N | N | Y | Y | Browser and operating system information used to log in | `Sample-Client/1.0` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `uq_login_session_token` | UNIQUE | `token_hash` | UNIQUE (token_hash) |
| `ck_login_session_token_hash` | CHECK | `token_hash` | CHECK (token_hash ~ '^[0-9a-f]{64}$') |
| `ck_login_session_auth_provider` | CHECK | `auth_provider` | CHECK (auth_provider IN ('SSO','LOCAL')) |
| `ck_login_session_end_reason` | CHECK | `end_reason` | CHECK (end_reason IS NULL OR end_reason IN ('LOGOUT','IDLE_TIMEOUT','EXPIRED','FORCED','PASSWORD_CHANGED','DUPLICATE_LOGIN')) |
| `ck_login_session_end_state` | CHECK | `ended_at, end_reason` | CHECK ((ended_at IS NULL) = (end_reason IS NULL)) |
| `ck_login_session_time` | CHECK | `created_at, last_seen_at, expires_at, ended_at` | CHECK (last_seen_at >= created_at AND expires_at > created_at AND (ended_at IS NULL OR ended_at >= created_at)) |
| `rule_login_session_1` | Business validation | `user_id, auth_provider` | Sessions are created only for account_type=HUMAN accounts. SYSTEM accounts and INACTIVE/LOCKED accounts are refused at the login step, so no session is created. auth_provider stores app_user.auth_provider at login time. |
| `rule_login_session_2` | Business validation | `ended_at, end_reason` | When an account changes to INACTIVE/LOCKED or its auth_provider changes, the account's in-progress sessions are ended with FORCED. A session ended because of a login password change is recorded as PASSWORD_CHANGED. |
| `rule_login_session_3` | Business validation | `expires_at, last_seen_at, ended_at` | Even if ended_at is NULL, a session whose expires_at has passed or that exceeded the idle time limit is not treated as in progress. Expiry is checked at the next request, and the session is ended with IDLE_TIMEOUT/EXPIRED. |
| `rule_login_session_4` | Business validation | - | Rows are not physically deleted. token_hash is excluded from responses, exports, and Audit JSON, and last_seen_at/expires_at are excluded from Audit because they are updated on every request. |
| `rule_login_session_5` | Business validation | `user_id, end_reason` | An account has only 1 in-progress session. When it logs in again, its previous in-progress session is ended with DUPLICATE_LOGIN. A session that has already expired or exceeded the idle time limit is not in progress (rule_login_session_3), so it is ended with IDLE_TIMEOUT/EXPIRED rather than DUPLICATE_LOGIN. |

#### Business Rules

When a login succeeds, a session row is created and LOGIN is recorded, and when the user logs out, LOGOUT is recorded in the Audit Trail (menu_code=AUTH, session_id=the session_id of this row). For IDLE_TIMEOUT/EXPIRED, where expiry is checked at the next request and the session is ended, no separate audit record is created and ended_at/end_reason of this row serve as the history; if a cleanup batch is added later, sessions ended by the batch are recorded as SYSTEM_PROCESS. FORCED endings are traced through the audit records of the account status or login method change that caused them. When a new login of the same account ends a previous session (DUPLICATE_LOGIN), no separate audit event is created; ended_previous_sessions (the number of in-progress sessions ended) is recorded in new_values of the new LOGIN record, and the actor is the user who logged in.

For looking up in-progress sessions and for forced termination, a conditional index (user_id) WHERE ended_at IS NULL is kept. The idle time limit and the maximum session time are managed as operating settings.

In the transaction that ends a session, the in-progress audit-response chatbot conversations opened with that session are also ended as LOGIN_ENDED (rule_ai_chat_session_2).

[↑ Back to top](#top)

---

<a id="table-email_link_token"></a>
### 12. Email Link Token (`email_link_token`)

| Item | Definition |
|---|---|
| Description | Token hash of one-time links sent by email for identity verification, with expiry and usage status. Used for account invitations, login password resets, and self-service resets of the electronic signature password |
| Primary Key | `link_token_id` |
| Main References (FK) | `user_id, created_by` |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period. Rows are not physically deleted and are ended with used_at/revoked_at. Exception: links of an INVITED account whose invitation is canceled are deleted (rule_app_user_13) |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 128 | Link ID | `link_token_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Unique identifier of this row | `00000000-0000-0000-0000-000000000001` |
| 129 | User ID | `user_id` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | User who receives the link. Only account_type=HUMAN accounts are allowed | `00000000-0000-0000-0000-000000000001` |
| 130 | Purpose | `purpose` | `varchar(30)` | N | N | - | Y | - | N | N | N | Y | SIGNATURE_PASSWORD_RESET=self-service reset of the electronic signature password, INVITATION=account invitation (rule_app_user_13), LOGIN_PASSWORD_RESET=login password reset (rule_email_link_token_6) | `SIGNATURE_PASSWORD_RESET` |
| 131 | Token Hash | `token_hash` | `varchar(64)` | N | N | - | Y | - | Y | Y | Y | N | SHA-256 of the email link token as 64 lowercase characters. The raw token is not stored; this hash is not included in responses, exports, or Audit JSON, and Audit=N is kept | `[REDACTED_TOKEN_HASH]` |
| 132 | Sent At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Time the link was created and the email was sent | `2026-11-04T00:00:00Z` |
| 133 | Requested By ID | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | User who requested the link. For an invitation, the administrator who invited or resent; for a signature password reset, the users themselves; for a login password reset, the users themselves if they requested it, or the administrator who sent it | `00000000-0000-0000-0000-000000000001` |
| 134 | Expires At | `expires_at` | `timestamptz` | N | N | - | Y | - | N | N | N | Y | created_at plus the validity period, which is 7 days for an invitation and 1 hour for a login or signature password reset (operating settings). The link cannot be used after this time | `2026-11-04T01:00:00Z` |
| 135 | Used At | `used_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Time the account setup (invitation), the new login password setting (login password reset) or the new signature password setting (signature password reset) was completed through the link. Once used, the link cannot be used again; NULL if unused | `2026-11-04T00:10:00Z` |
| 136 | Revoked At | `revoked_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Time the link was revoked by a resend or by account deactivation or lock. NULL while valid | - |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `uq_email_link_token_hash` | UNIQUE | `token_hash` | UNIQUE (token_hash) |
| `uq_email_link_token_active` | UNIQUE | `user_id, purpose, used_at, revoked_at` | UNIQUE (user_id, purpose) WHERE used_at IS NULL AND revoked_at IS NULL |
| `ck_email_link_token_hash` | CHECK | `token_hash` | CHECK (token_hash ~ '^[0-9a-f]{64}$') |
| `ck_email_link_token_purpose` | CHECK | `purpose` | CHECK (purpose IN ('SIGNATURE_PASSWORD_RESET','INVITATION','LOGIN_PASSWORD_RESET')) |
| `ck_email_link_token_state` | CHECK | `used_at, revoked_at` | CHECK (used_at IS NULL OR revoked_at IS NULL) |
| `ck_email_link_token_time` | CHECK | `created_at, expires_at, used_at, revoked_at` | CHECK (expires_at > created_at AND (used_at IS NULL OR (used_at >= created_at AND used_at <= expires_at)) AND (revoked_at IS NULL OR revoked_at >= created_at)) |
| `rule_email_link_token_1` | Business validation | `user_id, purpose, revoked_at` | A SIGNATURE_PASSWORD_RESET link is requested by the logged-in users themselves and sent to app_user.email. It can be requested only when credential_status is ACTIVE or LOCKED (including an expired password); NOT_SET and RESET_REQUIRED follow the existing procedure (setting after login re-authentication). When a new link is sent, the previous links of the same user and purpose that are neither used nor revoked (including expired ones) are revoked in the same transaction. |
| `rule_email_link_token_2` | Business validation | `purpose, used_at, expires_at` | A link can be used only when used_at and revoked_at are NULL and before expires_at. For a SIGNATURE_PASSWORD_RESET link, the user who opens the link must be logged in with the same user_id; the email link alone does not allow a reset. Saving the new signature password, switching user_signature_credential to ACTIVE and resetting failed_attempt_count to 0, recording used_at, and the SIGNATURE_PASSWORD_SET audit trail record are committed in the same transaction. |
| `rule_email_link_token_3` | Business validation | `revoked_at` | Requesting a reset email does not change credential_status, and LOCKED is kept until a new password is set. The request is recorded in the Audit Trail (menu_code=AUTH) as SIGNATURE_PASSWORD_RESET (actor=the requesting user). When the account (app_user.status) becomes INACTIVE or LOCKED, the account's valid links are revoked in the same transaction. |
| `rule_email_link_token_4` | Business validation | - | Rows are not physically deleted (exception: invitation cancellation, rule_app_user_13). token_hash is excluded from responses, exports, and Audit JSON. |
| `rule_email_link_token_5` | Business validation | `user_id, purpose, used_at, revoked_at` | An INVITATION link is sent to app_user.email when an account is invited or the invitation email is resent (permission: rule_app_user_13), and the target account must have status=INVITED. A resend revokes the previous invitation links of the same account in the same transaction. An invitation link is used without login (rule_app_user_13); once a LOCAL account has set its name, department and login password, or an SSO account has completed the SSO login and the email match check, the switch to ACTIVE and the used_at record are committed in the same transaction. For an SSO account, the invitation link is checked for validity when the SSO login starts and is kept in sso_login_request.link_token_id (rule_sso_login_request_2). An expired invitation is resent by a user who can invite. |
| `rule_email_link_token_6` | Business validation | `user_id, purpose, created_by, used_at, revoked_at` | A LOGIN_PASSWORD_RESET link is used when a LOCAL account whose login password is forgotten or locked sets a new password, and it is sent to app_user.email. It is requested by the users themselves on the login screen by entering their name and email without login, or sent by a user with an administrator level (ADMIN cannot send one to a SYSTEM_ADMIN account). For a self-service request, the screen does not tell whether the input matched or an email was sent and always shows the same notice, so that whether an account exists is not revealed. The target must be an account with auth_provider=LOCAL and status ACTIVE or LOCKED; no temporary password is issued. When a new link is sent, the previous LOGIN_PASSWORD_RESET links of the same account are revoked in the same transaction. A repeated request for the same account within 1 minute (an operating setting) does not create a new link. The link is used without login; saving the new login password (under rule_app_user_12, and not the same as the current or previous password), switching to ACTIVE if the account was LOCKED, resetting failed_login_count to 0, recording used_at, ending the account's active sessions (PASSWORD_CHANGED), and the PASSWORD_CHANGE audit trail record are committed in the same transaction. Sending a link is recorded as CREATE on email_link_token, with actor_type=ANONYMOUS and menu_code=AUTH for a self-service request and with USER and ACCOUNTS for an administrator send. A PASSWORD_CHANGE made through the link is recorded on app_user with actor_type=ANONYMOUS and menu_code=AUTH; when the lock is released, the status change is recorded with it, and the password value is not recorded. |

#### Business Rules

Manages the links in account invitation emails and the links sent when users who forgot their login password or electronic signature password, or whose password is locked, reset it themselves by email. Invitation emails do not contain a password. The email link carries the original token and the DB stores only its hash; the validity period (by default 7 days for an invitation and 1 hour for a password reset) is managed as an operating setting. Administrator reset requests for the electronic signature password (switch to RESET_REQUIRED) are handled in user_signature_credential and do not use this table. For the login password, administrators also send a reset link from this table (rule_email_link_token_6).

[↑ Back to top](#top)

---

<a id="table-sso_login_request"></a>
### 13. SSO Login Request (`sso_login_request`)

| Item | Definition |
|---|---|
| Description | Temporary values created when an SSO login starts and used once to check the request returning from the IdP. Holds the hashes of the state and the browser check value, plus the nonce and the PKCE code_verifier. Because there are several WAS servers, they are stored in the customer DB rather than in server memory |
| Primary Key | `request_id` |
| Main References (FK) | `link_token_id` |
| GxP Criticality | High |
| Audit Target | N |
| Retention / Deletion | Temporary values used during login, not business records, so rows are physically deleted 1 day after expiry. The login history is kept in login_session and audit_trail |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 137 | Request ID | `request_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | N | Unique identifier of this row | `00000000-0000-0000-0000-000000000001` |
| 138 | State Hash | `state_hash` | `varchar(64)` | N | N | - | Y | - | Y | Y | Y | N | Lowercase 64-character SHA-256 of the state value sent to the IdP. Used to confirm that a request returning from the IdP belongs to a login this platform started. The original is not stored and is not included in responses or exports | `[REDACTED_TOKEN_HASH]` |
| 139 | Browser Check Hash | `browser_hash` | `varchar(64)` | N | N | - | Y | - | N | N | Y | N | Lowercase 64-character SHA-256 of the check value given as a cookie to the browser that started the login. Confirms that the returning request comes from the same browser, so that a login started by someone else cannot be finished in another person's browser. The original is not stored | `[REDACTED_TOKEN_HASH]` |
| 140 | Nonce | `nonce` | `varchar(64)` | N | N | - | Y | - | N | N | Y | N | One-time value checked against the same value in the ID token issued by the IdP. Stored as the original because the check needs it, and not included in responses or exports | `[REDACTED_NONCE]` |
| 141 | PKCE Verifier | `code_verifier` | `varchar(128)` | N | N | - | Y | - | N | N | Y | N | PKCE code_verifier sent to the IdP when exchanging the authorization code for tokens. Stored as the original because the exchange needs it, and not included in responses or exports. It cannot be used without the authorization code and the app secret | `[REDACTED_CODE_VERIFIER]` |
| 142 | Invitation Link ID | `link_token_id` | `uuid` | N | Y | `email_link_token.link_token_id` | N | - | N | N | N | N | The invitation link (purpose=INVITATION, rule_sso_login_request_2) if the SSO login was started on a first entry through an invitation link. NULL for a normal login | `00000000-0000-0000-0000-000000000001` |
| 143 | Started At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | N | Time the SSO login started and this row was created | `2026-12-24T00:00:00Z` |
| 144 | Expires At | `expires_at` | `timestamptz` | N | N | - | Y | - | N | Y | N | N | Start time plus 10 minutes (by DB time). Cannot be used after this time | `2026-12-24T00:10:00Z` |
| 145 | Used At | `used_at` | `timestamptz` | N | N | - | N | - | N | N | N | N | Time this row was used to check the request returning from the IdP. Once used, it cannot be used again; NULL if unused | `2026-12-24T00:01:00Z` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `uq_sso_login_request_state_hash` | UNIQUE | `state_hash` | UNIQUE (state_hash) |
| `ck_sso_login_request_hash` | CHECK | `state_hash, browser_hash` | CHECK (state_hash ~ '^[0-9a-f]{64}$' AND browser_hash ~ '^[0-9a-f]{64}$') |
| `ck_sso_login_request_time` | CHECK | `created_at, expires_at` | CHECK (expires_at > created_at) |
| `rule_sso_login_request_1` | Business validation | `state_hash, browser_hash, used_at, expires_at` | A request returning from the IdP is processed only with a row whose state and browser check value hashes both match, whose used_at is NULL, and whose expires_at has not passed. The check and the used_at record are not separated, so even if the same request arrives concurrently, only one succeeds. If no row matches (a request that was not started, a different browser, already used, or expired), the login is rejected, and because the address can be called by anyone, this case is not recorded in the Audit Trail. IdP errors, cancellations and response verification failures after the row is used are recorded as LOGIN_FAILED. |
| `rule_sso_login_request_2` | Business validation | `link_token_id` | For an SSO login started through an invitation link, the link is checked at the start to be valid and to target an SSO account, and is then stored in link_token_id. On the returning request, the account is linked only if the email confirmed by the IdP matches the invited email, and the account link, the used_at record of the invitation link, the session creation and the audit record are committed in the same transaction (rule_email_link_token_5). |
| `rule_sso_login_request_3` | Business validation | `expires_at` | Rows are not recorded in the Audit Trail. When a new SSO login starts, rows whose expires_at passed more than 1 day ago are physically deleted in the same transaction. The state and the browser check value are stored only as hashes, and the nonce and code_verifier are stored as originals, but none of them is included in responses or exports. |

#### Business Rules

When an SSO login starts, this row is created and the user is sent to the IdP. A request returning from the IdP is checked against this row to confirm that this platform started the login, and the IdP response is then verified. Because the start and the returning request may be handled by different WAS servers, the row is stored in the customer DB. An (expires_at) index is kept for cleaning up expired rows.

[↑ Back to top](#top)

---

## Compliance

<a id="table-electronic_signature"></a>
### 14. Electronic Signature (`electronic_signature`)

| Item | Definition |
|---|---|
| Description | Electronic signature records for submission, review, approval, rejection, withdrawal, disposal, execution confirmation, abort, approval route application, and closure requests |
| Primary Key | `signature_id` |
| Main References (FK) | `signer_id` |
| GxP Criticality | Critical |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 146 | Electronic Signature ID | `signature_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Unique identifier of the electronic signature record | `00000000-0000-0000-0000-000000000001` |
| 147 | Signer ID | `signer_id` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |
| 148 | Target Table Name | `target_table_name` | `varchar(100)` | N | N | - | Y | - | N | Y | N | Y | Actual target table name. Distinguishes business item revisions, deliverable revisions, and closure requests. Inventory is identified by the system_asset PK and revision_number | `requirement` |
| 149 | Target Record ID | `target_record_id` | `uuid` | N | N | - | Y | - | N | Y | N | Y | PK value of the record to which the signature was applied | `00000000-0000-0000-0000-000000000001` |
| 150 | Signature Step | `signature_action` | `varchar(50)` | N | N | - | Y | - | N | N | N | Y | SUBMIT / REVIEW / APPROVE / REJECT / CANCEL / DISPOSE / CONFIG_APPLY / EXECUTE / ABORT. Records the signature meaning together with the target task. CANCEL is the withdrawal of an approval request, and ABORT is an abort of IQ/OQ/PQ test execution or the cancellation of an in-progress result correction | `APPROVE` |
| 151 | Signature Purpose | `signature_meaning` | `varchar(200)` | N | N | - | Y | - | N | N | N | Y | Business meaning of submission / review / approval / disposal / test execution confirmation / test abort or correction cancellation. For closure requests, PROJECT_CLOSE_NORMAL or PROJECT_CLOSE_FORCED | `Final document approval` |
| 152 | Signature Timestamp | `signed_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Timestamp at which the electronic signature was performed | `2026-08-26T16:30:00Z` |
| 153 | Target Version | `target_version` | `varchar(100)` | N | N | - | Y | - | N | N | N | Y | Revision display version or revision number. Closure request: CLOSE-{request_version}; deviation action: ACTION-{round_number}-{revision_number}; completion report: COMPLETE-{action round}-{revision_number}; closure without re-execution: CLOSE-{action round}-{revision_number} (deviation_completion_revision). For test execution, the attempt and the result revision are identified together. | `v1.0` |
| 154 | Signed Content Hash | `content_hash` | `varchar(64)` | N | N | - | Y | - | N | N | N | Y | Lowercase 64-character SHA-256 of the entire normalized UTF-8 JSON of signed_payload, including payload_schema_version. Must be recalculable identically from the stored original content. | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| 155 | Re-authentication Method | `authentication_method` | `varchar(50)` | N | N | - | Y | `'SIGNATURE_PASSWORD'` | N | N | N | Y | Re-authentication method used to verify the signer's identity when performing the electronic signature. Fixed to SIGNATURE_PASSWORD (the signature-only password in user_signature_credential), regardless of the login method (SSO/LOCAL) | `SIGNATURE_PASSWORD` |
| 156 | Re-authentication Result | `authentication_result` | `varchar(20)` | N | N | - | Y | `'SUCCESS'` | N | N | N | Y | Result of re-authentication processing when performing the electronic signature. Fixed to SUCCESS because only successful signatures are stored in this table; failures are recorded only in audit_trail (SIGNATURE_FAILED) and user_signature_credential.failed_attempt_count | `SUCCESS` |
| 157 | Signer Display Name | `signer_name_snapshot` | `varchar(100)` | N | N | - | Y | - | N | N | Y | Y | User name displayed on screen at the time of signing | `Gildong Hong` |
| 158 | Signer Role | `signer_role_snapshot` | `varchar(100)` | N | N | - | Y | - | N | N | Y | Y | Role at the time of signing, such as author/reviewer/approver | `Approver` |
| 159 | Signed Original Content Format Version | `payload_schema_version` | `varchar(50)` | N | N | - | Y | - | N | N | N | Y | Version identifying the included fields and normalization rules per target type and signature purpose | `SIGN-1` |
| 160 | Signed Original Content | `signed_payload` | `jsonb` | N | N | - | Y | - | N | N | Y | Y | {schema_version,target,baseline_id,body,children,source_refs,files,context} as finalized by the server. Areas that do not exist for a given target are included as an empty array or NULL. Passwords and authentication secrets are excluded. | - |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `rule_electronic_signature_1` | Business validation | - | target_table_name and target_record_id must together point to the actual PK and revision of the target. This is a polymorphic reference to multiple tables, not a physical FK. |
| `rule_electronic_signature_2` | Business validation | - | The signer and the processor must be the same person, and a signature row is created only when signature password re-authentication succeeds while the signer's user_signature_credential is ACTIVE, not expired, and not locked. Failed re-authentication is not stored in this table but is recorded in audit_trail as SIGNATURE_FAILED. |
| `rule_electronic_signature_3` | Business validation | - | Content is not modified after signing. Modification of the target is handled with a new revision and a new signature. |
| `ck_signature_hash` | CHECK | `content_hash` | CHECK (content_hash ~ '^[0-9a-f]{64}$') |
| `ck_signature_auth_method` | CHECK | `authentication_method` | CHECK (authentication_method = 'SIGNATURE_PASSWORD') |
| `ck_signature_auth_result` | CHECK | `authentication_result` | CHECK (authentication_result = 'SUCCESS') |
| `rule_electronic_signature_4` | Business validation | `signer_id` | signer_id must be an active account with account_type=HUMAN and must not be an emergency (break-glass) access account (a LOCAL account in an organization that uses SSO). SYSTEM accounts and emergency access accounts cannot sign; LOCAL accounts in organizations that do not use SSO can sign. |
| `ck_signature_action` | CHECK | `signature_action` | CHECK (signature_action IN ('SUBMIT','REVIEW','APPROVE','REJECT','CANCEL','DISPOSE','CONFIG_APPLY','EXECUTE','ABORT')) |

#### Business Rules

Inventory disposal, test execution confirmation and abort, and approval route application are linked via the signature FK of the corresponding business record without a workflow. Other disposals and general approval workflow processing use workflow and approval_action, and columns that also keep the final approval signature on the business record (such as disposal_signature_id of IQ/OQ/PQ test items) point to the signature of that approval.

Identity verification at signing is performed every time, independently of the login session; regardless of SSO login, the signature-only password from user_signature_credential is entered for re-authentication. Re-authentication and signature row creation, target status transition, and the audit trail record are committed in the same transaction.

Closure signatures are identified by the project_closure_request PK and CLOSE-{request_version}. Past signed original content and hashes are retained.

signed_payload includes the body confirmed by the signer, ordered child steps, the table, PK, version, and content hash of the source targets, the file_id, content_hash, and size of the original attachments that already exist at signing, and the project validation baseline baseline_id. PDF output files generated later from the approved original content are not retroactively added to this original attachment list. context includes the signature purpose and processing reason; in addition, for a completion report it includes the corrective and preventive actions and the completion report original content; for closure without re-execution, the closure reason; for disposal, the disposal reason and the identifier of the originally approved target; and for test abort or correction cancellation (ABORT), the abort reason, the attempt_no and record_revision of the target execution, and the step completion and result values entered up to the point of the abort. source_refs reference only targets whose exact revision original content has been preserved. Original content changed by resubmission after rejection is also kept separately in the signed_payload of each signature.

Normalization sorts object keys by character code and serializes JSON without whitespace in UTF-8. Arrays with a business order keep their order, and set-type references and file lists are sorted by identifier. Dates are standard UTC strings, UUIDs are lowercase, and NULL is kept explicitly. Number and string conversion rules preserve the definition for each payload_schema_version. After the server re-reads and verifies the target, its child data, and the file hashes, it commits the storage of the signed original content, the status transition, and the audit trail record in the same transaction.

Management fields such as approval status, current revision flag, updated_at, approval workflow progress summary, subsequent disposal status, and invalidated_at are excluded from the original business approval body. Changes to management fields are also recorded in the audit trail, and the original signed_payload and content_hash are not updated. For separate signatures such as disposal or closure, the corresponding processing reason is included in context. The final approved original content for the same target, purpose, and version is not overwritten or re-approved; when the business original content changes, a new version or a new action revision is created.

[↑ Back to top](#top)

---

<a id="table-audit_trail"></a>
### 15. Audit Trail (`audit_trail`)

| Item | Definition |
|---|---|
| Description | Audit trail records of before/after values of key data changes and of the actor |
| Primary Key | `audit_id` |
| Main References (FK) | `actor_id` |
| GxP Criticality | Critical |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 161 | Audit Trail ID | `audit_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Unique identifier of the audit trail record | `00000000-0000-0000-0000-000000000001` |
| 162 | Actor ID | `actor_id` | `uuid` | N | Y | `app_user.user_id` | N | - | N | Y | N | Y | Required for USER actors. For SYSTEM/BATCH actors, stores the user_id of the SYSTEM account (account_type=SYSTEM); NULL is allowed only for the initial seed before the SYSTEM account is created. NULL for ANONYMOUS | `00000000-0000-0000-0000-000000000001` |
| 163 | Action Type | `action_type` | `varchar(40)` | N | N | - | Y | - | N | Y | N | Y | CREATE, UPDATE, DELETE, EXPORT, LOGIN, LOGOUT, LOGIN_FAILED, ACCOUNT_LOCKED, PASSWORD_CHANGE, SIGNATURE_PASSWORD_SET, SIGNATURE_PASSWORD_RESET, SIGNATURE_FAILED, REPORT_GENERATE, REPORT_DOWNLOAD, REPORT_CANCEL, PROJECT_CLOSE, PROJECT_FORCE_CLOSE, SUBMIT, REVIEW, APPROVE, REJECT, CANCEL, DISPOSE, PERMISSION_CHANGE, FILE_DOWNLOAD. The recording criteria for approval workflow, disposal, and permission changes are in rule_audit_trail_11, and those for file downloads are in rule_audit_trail_12 | `REPORT_GENERATE` |
| 164 | Target Table Name | `target_table_name` | `varchar(100)` | N | N | - | N | - | N | Y | N | Y | Actual table name of the target. NULL for events without a target row | `requirement` |
| 165 | Target Record ID | `target_record_id` | `uuid` | N | N | - | N | - | N | Y | N | Y | Target PK. NULL for events without a target row, such as login and logout | `00000000-0000-0000-0000-000000000001` |
| 166 | Data Before Change | `old_values` | `jsonb` | N | N | - | N | - | N | N | Y | Y | Business values before/after the change. Excludes passwords, tokens, and password_hash | `{"status": "draft"}` |
| 167 | Data After Change | `new_values` | `jsonb` | N | N | - | N | - | N | N | Y | Y | Business values before/after the change. Excludes passwords, tokens, and password_hash | `{"status": "approved"}` |
| 168 | Reason for Change | `reason_for_change` | `text` | N | N | - | N | - | N | N | N | Y | Reason for data change under 21 CFR Part 11 | `Corrected typos in requirement and supplemented regulation items` |
| 169 | Client IP Address | `client_ip` | `varchar(45)` | N | N | - | N | - | N | N | Y | Y | User client IP | `192.0.2.10` |
| 170 | Occurred At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Audit trail log creation time (UTC) | `2026-08-26T16:30:00Z` |
| 171 | Actor Type | `actor_type` | `varchar(20)` | N | N | - | Y | `'USER'` | N | Y | N | Y | Type of actor that performed the change. Classified as USER, SYSTEM, BATCH, or ANONYMOUS; for USER, actor_id must be stored. ANONYMOUS is for events in which the actor cannot be identified, such as a login failure where the IdP identifier or the entered email matches no account | `USER` |
| 172 | Request ID | `request_id` | `uuid` | N | N | - | N | - | N | Y | N | Y | Identifier for grouping multiple audit trail records generated by a single screen/API request as the same request | `00000000-0000-0000-0000-000000000001` |
| 173 | Session ID | `session_id` | `uuid` | N | N | - | N | - | N | Y | N | Y | Identifier of the user login session in which the change occurred (login_session.session_id). NULL allowed for system/batch processing or requests without a session | `00000000-0000-0000-0000-000000000001` |
| 174 | Target Document Version | `target_version` | `varchar(100)` | N | N | - | N | - | N | N | N | Y | For revision-managed documents, stores the display version at the time of the change; NULL allowed for general tables. For project closure requests and closure records, stores the same CLOSE-n version as the electronic signature | `v1.0` |
| 175 | Target Revision Number | `target_revision_number` | `integer` | N | N | - | N | - | N | N | N | Y | For revision-managed documents, stores the numeric revision number at the time of the change; NULL allowed for general tables | `1` |
| 176 | Request Path | `request_uri` | `varchar(500)` | N | N | - | N | - | N | N | N | Y | Screen or API request path that triggered the change. NULL allowed when there is no path, such as system/batch processing | `/api/fds/approve` |
| 177 | Client Information | `user_agent` | `text` | N | N | - | N | - | N | N | Y | Y | Browser, operating system, or client application information used for the change request | `Sample-Client/1.0` |
| 178 | Menu Code | `menu_code` | `varchar(50)` | N | N | - | Y | - | N | N | N | Y | INVENTORY / PROJECT / LIBRARY / ACCOUNTS / AUDIT_TRAIL / VP / VA / QIA / URS / FDS_GROUP / FRA / DQ / IQ / OQ / PQ / VSR / DASHBOARD / AUTH / SYSTEM_PROCESS. Same code system as menu permissions (access_permission_grant.menu_code); the code recorded for each table follows the area mapping in the business rules. AUDIT_TRAIL is the audit trail record view/export screen. SYSTEM_PROCESS is used only for records by non-human actors (actor_type=SYSTEM/BATCH) and covers the initial seed, scheduled batches, the file scan Worker, file link request processing, and system maintenance. The target business area is identified by target_table_name | `URS` |
| 179 | Actor Role | `actor_role_snapshot` | `varchar(100)` | N | N | - | N | - | N | N | Y | Y | For the role filter on the audit screen and display of the role at the time | `Author` |
| 180 | Actor Display Name | `actor_display_snapshot` | `varchar(100)` | N | N | - | N | - | N | N | Y | Y | User name at the time, displayed on the audit screen | `Gildong Hong` |
| 181 | Changed Field | `field_path` | `text` | N | N | - | N | - | N | N | N | Y | Column/item path to display on the per-field change screen. NULL for whole-record events | `requirement_text` |
| 182 | Project ID | `project_id` | `uuid` | N | N | - | N | - | N | Y | N | Y | Project to which the recorded target belongs. The server looks it up from the target when recording; it is not determined by request values. NULL for records that do not belong to a project, shown as "Common" on the Audit Trail screen. Like target_record_id, the audit trail does not reference business rows with a foreign key. Index (project_id, created_at) for newest-first queries by project. Value criteria are in rule_audit_trail_13 | `00000000-0000-0000-0000-000000000001` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `rule_audit_trail_1` | Business validation | - | The target table and ID are either both present or both NULL. |
| `rule_audit_trail_2` | Business validation | `actor_id, actor_type` | actor_id is required for USER actors. SYSTEM/BATCH actors store the user_id of the SYSTEM account; NULL is allowed only for the initial seed before the SYSTEM account is created. ANONYMOUS has actor_id NULL and is used only for events in which the actor cannot be identified, such as LOGIN_FAILED. |
| `rule_audit_trail_3` | Business validation | - | Audit records are append-only and are not modified or deleted on screen. |
| `ck_audit_trail_4` | CHECK | `action_type` | CHECK (action_type IN ('CREATE','UPDATE','DELETE','EXPORT','LOGIN','LOGOUT','LOGIN_FAILED','ACCOUNT_LOCKED','PASSWORD_CHANGE','SIGNATURE_PASSWORD_SET','SIGNATURE_PASSWORD_RESET','SIGNATURE_FAILED','REPORT_GENERATE','REPORT_DOWNLOAD','REPORT_CANCEL','PROJECT_CLOSE','PROJECT_FORCE_CLOSE','SUBMIT','REVIEW','APPROVE','REJECT','CANCEL','DISPOSE','PERMISSION_CHANGE','FILE_DOWNLOAD')) |
| `ck_audit_trail_5` | CHECK | `actor_type` | CHECK (actor_type IN ('USER','SYSTEM','BATCH','ANONYMOUS')) |
| `ck_audit_trail_6` | CHECK | `menu_code` | CHECK (menu_code IN ('INVENTORY','PROJECT','LIBRARY','ACCOUNTS','AUDIT_TRAIL','VP','VA','QIA','URS','FDS_GROUP','FRA','DQ','IQ','OQ','PQ','VSR','DASHBOARD','AUTH','SYSTEM_PROCESS')) |
| `ck_audit_trail_7` | CHECK | `actor_type, actor_id` | CHECK ((actor_type='USER' AND actor_id IS NOT NULL) OR (actor_type='ANONYMOUS' AND actor_id IS NULL) OR actor_type IN ('SYSTEM','BATCH')) |
| `rule_audit_trail_8` | Business validation | `action_type, menu_code` | LOGIN/LOGOUT/LOGIN_FAILED/ACCOUNT_LOCKED/PASSWORD_CHANGE/SIGNATURE_PASSWORD_SET/SIGNATURE_PASSWORD_RESET/SIGNATURE_FAILED are recorded with menu_code=AUTH. However, automatic processing performed by SYSTEM/BATCH actors is recorded as SYSTEM_PROCESS (ck_audit_trail_10). LOGIN_FAILED stores the attempted identifier (sso_issuer/sso_subject or email) and the rejection reason code in new_values, and does not store the plaintext password or hash. |
| `rule_audit_trail_9` | Business validation | `menu_code` | The server assigns menu_code according to the area mapping in the business rules for USER/ANONYMOUS actions and as SYSTEM_PROCESS for SYSTEM/BATCH actions; it is not determined by request values. When adding a table that is not in the mapping, define its mapping as well. |
| `ck_audit_trail_10` | CHECK | `actor_type, menu_code` | CHECK ((actor_type IN ('SYSTEM','BATCH')) = (menu_code = 'SYSTEM_PROCESS')) |
| `rule_audit_trail_11` | Business validation | `action_type, target_table_name, target_record_id` | When an approval workflow action (approval_action) occurs, the action_type of the same name (SUBMIT/REVIEW/APPROVE/REJECT/CANCEL; recall is CANCEL) is recorded with the business row subject to approval as the target. When disposal is completed (transition to lifecycle_status=DISPOSED or is_disposed=TRUE), DISPOSE is recorded on the target row. Grants, changes, and revocations of roles and permissions (user_role, group_role, user_group_member, access_permission_grant, inventory_role_grant) are recorded as PERMISSION_CHANGE instead of CREATE/UPDATE. Role and permission rows deleted together by an invitation cancellation are recorded as the account's single DELETE (rule_app_user_13). |
| `rule_audit_trail_12` | Business validation | `action_type, target_table_name, target_record_id, menu_code` | When a user downloads a stored file (file_asset, such as attachments, evidence, FDS/DDS files, VA attachments, or regulation originals), FILE_DOWNLOAD is recorded with target_table_name=file_asset and target_record_id=file_id. menu_code follows the area mapping (for files, the code of the linked business area). Generating a PDF is recorded as REPORT_GENERATE and downloading the generation result (report_generation) as REPORT_DOWNLOAD, so downloading right after generation leaves two rows. Data exports are recorded as EXPORT; previews are not recorded. |
| `rule_audit_trail_13` | Business validation | `project_id` | The server looks up the project to which the recorded target belongs and stores it in project_id. Records of validation_project itself store that project's ID, and records of business rows that belong to a project store that row's project. Electronic signatures follow the signed target, links (traceability_link, evidence_link, etc.) follow the linked target, and AI jobs and results follow the job's project. Permission grants (access_permission_grant, group_role) store the project when scope_type=PROJECT and NULL for menu (MENU) or global (GLOBAL) permissions. Records that do not belong to a project, such as accounts, organizations, groups, authentication, system inventory, the library and file assets, are NULL. However, file downloads (FILE_DOWNLOAD) store the project of the linked business area, as menu_code does (rule_audit_trail_12). Delete records written after the target row is deleted also store the project the row had before deletion. Existing records from before the column was added are not backfilled and stay NULL. |
| `ck_audit_trail_target_pair` | CHECK | `target_table_name, target_record_id` | CHECK ((target_table_name IS NULL AND target_record_id IS NULL) OR (target_table_name IS NOT NULL AND target_record_id IS NOT NULL)) |

#### Business Rules

LOGIN_FAILED is an event in which the platform rejected a login. For SSO, it is the case where IdP authentication passed but the platform rejected the login; for LOCAL, it is a password mismatch or a rejection by the platform. If no account matches, it is recorded with actor_type=ANONYMOUS and actor_id NULL; if the account exists but there is a password mismatch or the account is INACTIVE, LOCKED, or a SYSTEM account, it is recorded with actor_type=USER and the corresponding actor_id. ACCOUNT_LOCKED is recorded when app_user.status changes to LOCKED, and PASSWORD_CHANGE is recorded when the login password (password_hash) of a LOCAL account is changed. ACCOUNT_LOCKED is recorded under menu_code=AUTH with the same actor as the login failure that caused the lock (actor_type=USER, actor_id=the locked account).

menu_code=SYSTEM_PROCESS is used for all records left by non-human actors (actor_type=SYSTEM/BATCH). This covers the initial data seed, scheduled batches, scan status transitions by the file scan Worker, automatic linking based on file link requests (file_link_request), and automatic retries. In this case, the business area is identified by target_table_name/target_record_id, and the original screen the user started from is traced through the user audit record for the same target (e.g., the upload completion record). SYSTEM_PROCESS is not used for changes performed by users on screen (USER) or for ANONYMOUS events (ck_audit_trail_10).

Area mapping (for USER/ANONYMOUS actions; SYSTEM/BATCH actions use SYSTEM_PROCESS): accounts, groups, and permissions (app_user, role, user_role, user_group, user_group_member, group_role, access_permission_grant, inventory_role_grant), organization, invitation email links (email_link_token, purpose=INVITATION), login password reset email links sent by an administrator (email_link_token, purpose=LOGIN_PASSWORD_RESET) and maintenance mode history (maintenance_window) are recorded as ACCOUNTS; user_signature_credential, login_session, signature password reset email links (email_link_token, purpose=SIGNATURE_PASSWORD_RESET), login password reset email links requested by the users themselves (email_link_token, purpose=LOGIN_PASSWORD_RESET) and login/signature authentication events as AUTH; system_asset/system_asset_revision as INVENTORY; library_item/validation_category/regulatory_source/regulatory_clause/library_item_regulation as LIBRARY; and validation_project/project_system_baseline/project_member/project_activity/project_party/project_activity_assignment/project_closure_request/project_workflow_config and the activity master (validation_activity/activity_dependency) as PROJECT. Business items and documents use the corresponding activity code (VP/VA/QIA/URS/FDS_GROUP/FRA/DQ/IQ/OQ/PQ/VSR); requirement_regulation is URS, and fds_spec/dds_spec are FDS_GROUP. Approval workflow (workflow_instance/workflow_step/workflow_step_assignee/approval_action) follows the area code of the business subject to approval (INVENTORY for inventory, PROJECT for project closure requests). Deviations (deviation/deviation_action_round/deviation_completion_revision) use the IQ/OQ/PQ of the original execution; evidence (evidence_link) and files (file_asset/file_link_request) use the code of the linked business target (LIBRARY for uploads outside a project); upload completion records (file_scan_job), made before a link target is set, use PROJECT if file_scan_job.project_id is present and LIBRARY if it is not (uploads outside a project, such as regulation originals); and traceability_link uses the code of the screen where the link was saved (DASHBOARD for the RTM screen). deliverable_document/deliverable_revision/deliverable_section use the corresponding activity code; report_generation uses the activity code of the target deliverable if DELIVERABLE (VP for a VP PDF), the IQ/OQ/PQ of the deviation's original execution if DEVIATION, or AUDIT_TRAIL if AUDIT_TRAIL; AI jobs, results, and detections (ai_generation_job/ai_generation_result/ai_result_item/ai_sensitive_detection) use the activity code of the business for which content is generated; and the audit-response chatbot (ai_chat_session/ai_chat_message/ai_chat_citation) and the detection rows of chatbot questions (ai_sensitive_detection rows with chat_message_id) use PROJECT. electronic_signature follows the area code of the signature target (target_table_name) (e.g., PROJECT for approval route application, INVENTORY for inventory, and the IQ/OQ/PQ of the original execution for deviation completion/closure). Audit trail record view/export is AUDIT_TRAIL.

Events related to the electronic signature password are recorded with user_signature_credential as the target table and the corresponding credential_id as the target record, and the hash and plaintext are not included in old_values/new_values.

[↑ Back to top](#top)

---

## File

<a id="table-file_asset"></a>
### 16. File Asset (`file_asset`)

| Item | Definition |
|---|---|
| Description | Manages storage metadata for user attachments, evidence files, generated reports, and data export files |
| Primary Key | `file_id` |
| Main References (FK) | `uploader_id` |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period according to the retention policy of the file type and the linked target |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 183 | File ID | `file_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Unique identifier of the attachment metadata | `00000000-0000-0000-0000-000000000001` |
| 184 | Uploader ID | `uploader_id` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | Stores the uploader for user-uploaded files, the user who requested generation for server-generated files, and the user_id of the SYSTEM account for files generated by scheduled batches | `00000000-0000-0000-0000-000000000001` |
| 185 | Original File Name | `original_file_name` | `varchar(255)` | N | N | - | Y | - | N | N | N | Y | File name at the time of upload | `sample_document.pdf` |
| 186 | Stored File Path | `stored_file_path` | `text` | N | N | - | Y | - | N | N | N | Y | Storage path/S3 key | `documents/2026/08/sample_001.pdf` |
| 187 | File Category | `file_category` | `varchar(30)` | N | N | - | Y | `'ATTACHMENT'` | N | Y | N | Y | Business category of the file. ATTACHMENT, EVIDENCE, REPORT, EXPORT | `REPORT` |
| 188 | File Size | `file_size_bytes` | `bigint` | N | N | - | Y | `0` | N | N | N | Y | File size (bytes) | `1048576` |
| 189 | MIME Type | `mime_type` | `varchar(100)` | N | N | - | N | - | N | N | N | Y | Attachment file format. NULL allowed if unidentified | `application/pdf` |
| 190 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Record creation time (UTC) | `2026-08-26T16:30:00Z` |
| 191 | File Content Hash | `content_hash` | `varchar(64)` | N | N | - | Y | - | N | N | N | Y | Lowercase 64-character SHA-256 of the original bytes of the stored file. Calculated and verified by the server. | - |
| 192 | Storage Object Version | `storage_version_id` | `varchar(255)` | N | N | - | N | - | N | N | N | Y | Exact object version ID in versioned storage. NULL if versioning is not available, in which case overwriting stored_file_path is prohibited. | - |
| 193 | File Origin | `file_origin` | `varchar(20)` | N | N | - | Y | - | N | N | N | Y | UPLOAD / SYSTEM_GENERATED. Assigned by the server based on the actual generation path; user uploads must pass the scan and be linked to the scan job. Distinct from file_category | `UPLOAD` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `ck_file_hash` | CHECK | `content_hash` | CHECK (content_hash ~ '^[0-9a-f]{64}$') |
| `ck_file_size` | CHECK | `file_size_bytes` | CHECK (file_size_bytes >= 0) |
| `ck_file_origin` | CHECK | `file_origin` | CHECK (file_origin IN ('UPLOAD','SYSTEM_GENERATED')) |
| `rule_file_asset_scan` | Business validation | `file_origin, file_id` | UPLOAD files are registered by linking to the result_file_id of a file_scan_job completed with no threats found, and the hash, size, uploader, file name, and file category are verified to match. |
| `rule_file_asset_origin` | Business validation | `file_origin` | SYSTEM_GENERATED is allowed only when a server-internal generation path is confirmed; skipping the scan is not decided based on the origin or file category supplied by user input. |
| `ck_file_category` | CHECK | `file_category` | CHECK (file_category IN ('ATTACHMENT','EVIDENCE','REPORT','EXPORT')) |

#### Business Rules

VA/FDS/DDS attachments and test evidence are linked by file ID. File replacement history is retained in the revision/execution attempt of the linked target.

Attachments as of approval are not overwritten with other files.

A usable file_asset is created only when file storage and server hash verification are complete. User uploads are recorded as file_origin=UPLOAD, and in addition the latest attempt of file_scan_job must be COMPLETED and NO_THREATS_FOUND, and the bytes of the scanned original and the stored file must be identical. File asset creation and linking of the scan job's result_file_id are committed in the same transaction. Files that are pending scan, being scanned, failed, unscannable, or with threats found are not registered in this table as usable files.

file_origin is assigned by the server after confirming the actual file generation path. PDF and export files generated by trusted server-internal processing are recorded as SYSTEM_GENERATED and can be registered without a user upload scan job. Externally uploaded files used for generation must pass the scan first. User-uploaded files are UPLOAD and subject to scanning even if file_category is REPORT or EXPORT.

Uploads for which only metadata exists or whose scan/registration is not complete are not used for business attachments, download/preview, document parsing/AI input, or evidence/approval/report completion. File references for VA/FDS/DDS, original regulation content, evidence, and documents link only file_ids that meet these registration conditions.

Replacement is handled with a new file_id and a new storage object. During the retention period, the original bytes and the path, version, and hash are kept, and overwriting or deletion of the object is blocked. If a storage version exists, that version is specified when retrieving. Different attachments with the same content are allowed, so content_hash is not UNIQUE. File downloads check view permission on the linked business target, and being the uploader alone does not grant access permission to other business data.

[↑ Back to top](#top)

---

<a id="table-file_scan_job"></a>
### 17. File Malware Scan Job (`file_scan_job`)

| Item | Definition |
|---|---|
| Description | Quarantine storage information for user-uploaded files, malware scan attempts and results, and the link to file asset registration after passing the scan |
| Primary Key | `scan_job_id` |
| Main References (FK) | `previous_scan_job_id, project_id, uploaded_by, requested_by, result_file_id` |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Scan attempts, judgments, and file registration history are retained for the auditable period. Quarantined originals are managed under a quarantine file retention/deletion policy separate from the scan results |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 194 | Scan Job ID | `scan_job_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Unique identifier of one scan attempt. Basis for preventing duplicate processing of queue delivery and result receipt | `00000000-0000-0000-0000-000000000001` |
| 195 | Upload ID | `upload_id` | `uuid` | N | N | - | Y | - | N | Y | N | Y | Logical identifier of one upload, issued by the server. Retry attempts for the same original keep the same value; not an FK to a separate table | `00000000-0000-0000-0000-000000000001` |
| 196 | Scan Attempt | `attempt_no` | `integer` | N | N | - | Y | `1` | N | Y | N | Y | 1 for the initial scan. Retries and rescans are added as the next attempt of the same upload_id; not incremented merely by receiving a duplicate message | `1` |
| 197 | Previous Scan Job ID | `previous_scan_job_id` | `uuid` | N | Y | `file_scan_job.scan_job_id` | N | - | Y | Y | N | Y | Immediately preceding attempt for a retry or rescan. NULL for the first attempt; multiple subsequent attempts do not branch from the preceding job | `00000000-0000-0000-0000-000000000001` |
| 198 | Project ID | `project_id` | `uuid` | N | Y | `validation_project.project_id` | N | - | N | Y | N | Y | The project, if it is a project attachment. NULL is allowed for uploads outside a project, such as original regulation content, in which case separate menu/data access permissions are verified | `00000000-0000-0000-0000-000000000001` |
| 199 | Uploader ID | `uploaded_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | User who performed the original upload. The initial uploader is kept even on automatic retries | `00000000-0000-0000-0000-000000000001` |
| 200 | Original File Name | `original_file_name` | `varchar(255)` | N | N | - | Y | - | N | N | N | Y | File name at the time of upload. The same value is used when registering the file asset | `design_document.pdf` |
| 201 | Quarantine Storage Name | `storage_bucket` | `varchar(255)` | N | N | - | Y | - | N | Y | N | Y | Identifier of the bucket or storage where the original to be scanned is stored. Connection secrets and signed URLs are not stored | `upload-quarantine-example` |
| 202 | Quarantine File Path | `stored_file_path` | `text` | N | N | - | Y | - | N | Y | N | Y | Quarantine object path unique to the upload. Not exposed as a business download path | `uploads/sample-upload/design_document.pdf` |
| 203 | Quarantine Object Version | `storage_version_id` | `varchar(255)` | N | N | - | N | - | N | Y | N | Y | Exact object version that was scanned. NULL for storage without version support, in which case overwriting the original path is prohibited | - |
| 204 | Original Content Hash | `content_hash` | `varchar(64)` | N | N | - | N | - | N | N | N | Y | Lowercase 64-character SHA-256 of the original bytes as confirmed by the server or trusted scan processing. NULL before confirmation; required upon completion with no threats found | - |
| 205 | File Size | `file_size_bytes` | `bigint` | N | N | - | Y | - | N | N | N | Y | Actual byte size of the stored original | `1048576` |
| 206 | MIME Type | `mime_type` | `varchar(100)` | N | N | - | N | - | N | N | N | Y | Confirmed file format of the original. The file type is not trusted based on user input alone. application/octet-stream if the file was scanned but its format could not be determined; NULL if not yet checked | `application/pdf` |
| 207 | File Category | `file_category` | `varchar(30)` | N | N | - | Y | - | N | N | N | Y | ATTACHMENT / EVIDENCE / REPORT / EXPORT. Business purpose category; not used as grounds for skipping the scan | `ATTACHMENT` |
| 208 | Job Status | `job_status` | `varchar(20)` | N | N | - | Y | `'PENDING'` | N | Y | N | Y | PENDING / PROCESSING / COMPLETED / FAILED / CANCELLED. COMPLETED means the scan has finished; whether use is allowed is determined by scan_result | `PENDING` |
| 209 | Scan Result | `scan_result` | `varchar(30)` | N | N | - | N | - | N | Y | N | Y | NO_THREATS_FOUND / THREATS_FOUND / UNSCANNABLE. Distinguishes no threats found, threats found, and unscannable; NULL before completion or on technical failure or cancellation | `NO_THREATS_FOUND` |
| 210 | Scan Service/Engine Name | `scanner_name` | `varchar(100)` | N | N | - | Y | - | N | N | N | Y | Identifier of the scan service or engine designated for the attempt. Not tied to a specific product | `MALWARE_SCANNER` |
| 211 | Scan Engine Version | `scanner_version` | `varchar(100)` | N | N | - | N | - | N | N | N | Y | Engine version actually used. NULL is allowed if the scan service does not provide it | - |
| 212 | Detection Signature Version | `signature_version` | `varchar(100)` | N | N | - | N | - | N | N | N | Y | Version of the malware detection information used for the scan. NULL is allowed if not provided | - |
| 213 | Scan Service Request ID | `scanner_request_id` | `varchar(255)` | N | N | - | N | - | N | Y | N | Y | Execution/request identifier issued by the scan service. Used to match results against the job and the original object | - |
| 214 | Scan Details | `scan_details` | `jsonb` | N | N | - | N | - | N | N | Y | Y | Verifiable grounds for the scan, such as provider_result (the clamd raw response with the leading stream: label removed, e.g. OK, <malware name> FOUND, ERROR; the platform judgment is in scan_result), reason_code (detailed reason for UNSCANNABLE: FORMAT_MISMATCH, ENCRYPTED, UNSUPPORTED_EXTENSION, SOURCE_MISMATCH, ENGINE_UNSCANNABLE, SIZE_LIMIT_EXCEEDED, MACRO_FOUND; carried over as the block reason in file_link_request.failure_code), format_detail (description of the format mismatch), engine_reason_code (the original reason returned by the scan engine), threat_names, and report_reference. Excludes passwords, tokens, signed URLs, and file contents | `{"provider_result":"OK","threat_names":[]}` |
| 215 | Scan Requested By ID | `requested_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | Party that requested the scan attempt. Stores the uploader (uploaded_by) for the initial attempt automatically registered right after upload, the requesting user for manual rescans, and the user_id of the SYSTEM account for automatic retries | `00000000-0000-0000-0000-000000000001` |
| 216 | Scan Requested At | `requested_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | Y | N | Y | Time the scan attempt was registered | `2026-09-18T01:00:00Z` |
| 217 | Scan Started At | `started_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Time the scan for the attempt started. May be NULL on failure or cancellation before execution | `2026-09-18T01:00:05Z` |
| 218 | Scan Completed At | `completed_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Time completion, failure, or cancellation was finalized. Distinct from the file asset registration time | `2026-09-18T01:00:20Z` |
| 219 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Last change time of the job status, scan result, or result file link | `2026-09-18T01:00:21Z` |
| 220 | Error Code | `error_code` | `varchar(50)` | N | N | - | N | - | N | N | N | Y | Technical error code for FAILED. Values in use (a reference list, not restricted by a CHECK): SOURCE_NOT_FOUND (quarantined source not found), SOURCE_READ_FAILED (failed to read the source), SCANNER_UNAVAILABLE (could not connect to the scan engine), SCAN_TIMEOUT (scan response timed out), SCANNER_ERROR (the scan engine responded with an error), WORKER_IO_FAILED (Worker temporary file handling failed), PROCESSING_STALLED (an attempt that stayed in processing beyond the time limit (processing policy), recorded as failed by the check job). Retried automatically; if all attempts up to the maximum attempt count (processing policy) fail, the link request is blocked with file_link_request.failure_code=SCAN_FAILED. Threats found is not a technical error and is recorded in scan_result | `SCAN_TIMEOUT` |
| 221 | Error Message | `error_message` | `text` | N | N | - | N | - | N | N | Y | Y | Detailed reason for the technical failure. Does not include secrets, signed URLs, or file contents | `Scan response timeout` |
| 222 | Registered File ID | `result_file_id` | `uuid` | N | Y | `file_asset.file_id` | N | - | Y | Y | N | Y | File asset registered after no threats were found and the identity with the original was confirmed. NULL before registration; only one attempt is linked per upload | `00000000-0000-0000-0000-000000000001` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `uq_file_scan_attempt` | UNIQUE | `upload_id, attempt_no` | UNIQUE (upload_id, attempt_no) |
| `uq_file_scan_active` | UNIQUE | `upload_id` | UNIQUE (upload_id) WHERE job_status IN ('PENDING','PROCESSING') |
| `uq_file_scan_published` | UNIQUE | `upload_id` | UNIQUE (upload_id) WHERE result_file_id IS NOT NULL |
| `uq_file_scan_source` | UNIQUE | `storage_bucket, stored_file_path, storage_version_id` | UNIQUE (storage_bucket, stored_file_path, COALESCE(storage_version_id, '')) WHERE attempt_no=1 |
| `ck_file_scan_attempt` | CHECK | `attempt_no, previous_scan_job_id, scan_job_id` | CHECK ((attempt_no=1 AND previous_scan_job_id IS NULL) OR (attempt_no>1 AND previous_scan_job_id IS NOT NULL AND previous_scan_job_id<>scan_job_id)) |
| `ck_file_scan_status` | CHECK | `job_status` | CHECK (job_status IN ('PENDING','PROCESSING','COMPLETED','FAILED','CANCELLED')) |
| `ck_file_scan_result` | CHECK | `scan_result` | CHECK (scan_result IS NULL OR scan_result IN ('NO_THREATS_FOUND','THREATS_FOUND','UNSCANNABLE')) |
| `ck_file_scan_result_state` | CHECK | `job_status, scan_result, completed_at` | CHECK ((job_status IN ('PENDING','PROCESSING') AND scan_result IS NULL AND completed_at IS NULL) OR (job_status='COMPLETED' AND scan_result IS NOT NULL AND completed_at IS NOT NULL) OR (job_status IN ('FAILED','CANCELLED') AND scan_result IS NULL AND completed_at IS NOT NULL)) |
| `ck_file_scan_started` | CHECK | `job_status, started_at` | CHECK (job_status NOT IN ('PROCESSING','COMPLETED') OR started_at IS NOT NULL) |
| `ck_file_scan_time` | CHECK | `requested_at, started_at, completed_at` | CHECK ((started_at IS NULL OR started_at>=requested_at) AND (completed_at IS NULL OR completed_at>=requested_at) AND (started_at IS NULL OR completed_at IS NULL OR completed_at>=started_at)) |
| `ck_file_scan_size` | CHECK | `file_size_bytes` | CHECK (file_size_bytes>=0) |
| `ck_file_scan_hash` | CHECK | `content_hash` | CHECK (content_hash IS NULL OR content_hash ~ '^[0-9a-f]{64}$') |
| `ck_file_scan_clean_hash` | CHECK | `scan_result, content_hash` | CHECK (scan_result IS NULL OR scan_result<>'NO_THREATS_FOUND' OR content_hash IS NOT NULL) |
| `ck_file_scan_version` | CHECK | `storage_version_id` | CHECK (storage_version_id IS NULL OR length(storage_version_id)>0) |
| `ck_file_scan_category` | CHECK | `file_category` | CHECK (file_category IN ('ATTACHMENT','EVIDENCE','REPORT','EXPORT')) |
| `ck_file_scan_failed` | CHECK | `job_status, error_code` | CHECK (job_status<>'FAILED' OR error_code IS NOT NULL) |
| `ck_file_scan_publish` | CHECK | `result_file_id, job_status, scan_result, content_hash` | CHECK (result_file_id IS NULL OR (job_status='COMPLETED' AND scan_result IS NOT NULL AND scan_result='NO_THREATS_FOUND' AND content_hash IS NOT NULL)) |
| `rule_file_scan_chain` | Business validation | `upload_id, attempt_no, previous_scan_job_id` | The previous attempt must be a finished row of the same upload_id with attempt_no-1. The storage, path, version, size, uploader, project, and file category of the same upload are kept, and a confirmed hash is not changed. |
| `rule_file_scan_registration` | Business validation | `result_file_id, content_hash` | Registration is performed only when the latest attempt of the upload has no threats found and has not yet been registered. The file_asset must have file_origin=UPLOAD, and its uploader, file name, category, size, and hash must match the scanned original. |
| `rule_file_scan_access` | Business validation | `project_id, uploaded_by, requested_by` | Verifies the linkage of the DB, storage, user, and project belonging to the authenticated customer, and the file registration permission for the relevant business task. The customer DB or access permission is not determined solely by the organization ID or storage path passed in the request. |

#### Business Rules

**Scan targets and quarantine.** For user-uploaded files, the initial scan attempt is registered in this table after storage completes. The file type, size, and upload permission are checked, and read access to the quarantined original is allowed only to the scan processing party. Before passing the scan and being registered as a file asset, the file cannot be used for download/preview by general users, business attachments, document parsing/AI input, or approval/evidence/report completion. The scan is not skipped even if the file_category of a user-uploaded file is REPORT or EXPORT.

**Jobs and judgment.** One row is one scan attempt; it transitions from PENDING to PROCESSING and then ends as COMPLETED or FAILED. Failures and cancellations before start can also be recorded. Only NO_THREATS_FOUND under COMPLETED is a candidate for file registration; THREATS_FOUND and UNSCANNABLE remain blocked. If the entire original cannot be scanned due to encryption, an unsupported format, scan scope limits, or the like, it is recorded as UNSCANNABLE and the reason is left in scan_details. Access errors, timeouts, and scan service outages are recorded as FAILED. Unknown service responses or missing results are not converted to no threats found.

**Retries and concurrency.** Requests and results for the queue and the scan service use scan_job_id and verified customer connection information, and the original storage, path, and object version are cross-checked. Status transitions are updated conditionally on the current status, and duplicate deliveries or duplicate results do not cause repeated scans or duplicate file asset registration. The status, original, judgment, and scan grounds of a finished attempt are not overwritten. When re-running after a technical failure, the next attempt of the same upload_id is created. A rescan after unscannable or threats found records an authorized request and a reason; if the file content changes, it is registered with a new upload_id. A delayed response from a previous attempt does not revert a failure or cancellation to success, nor does it replace the judgment of the latest attempt.

**Job delivery and recovery.** Pending jobs registered in the DB must be redeliverable even after a queue send failure. In-progress jobs with no result within the time limit are recovered by confirming the actual scan execution and then finalizing the failure and registering the next attempt. The maximum number of attempts and the operational review procedure for failed jobs are managed by the processing policy, and unlimited retries are not allowed. If the service's internal retries are not provided as individual attempts, only the verifiable request identifier and the final result are recorded, and no execution history is created for executions that were not received.

**Scanned original and registered file.** A scan result is valid only for the specified object version or for an original protected from overwriting. When copying to business storage after completion with no threats found, confirm that the hash and size of the final stored object match the scanned original, and record the final path and version in file_asset. A file converted or edited after the scan is not registered as the same scanned original. The location and version of the initial scan target are kept in this table.

**File registration consistency.** file_asset creation, linking of this attempt's result_file_id, and the audit trail record are committed in the same DB transaction. Because external storage operations are separate from the DB transaction, the file is not exposed as usable before final storage is confirmed. Lock the first attempt of the same upload or apply equivalent concurrency control so that the creation of the next attempt and file registration are not committed at the same time. Even with no threats found, if file registration has not finished, result_file_id is NULL and use is not allowed. On a storage/registration failure, the identity with the original can be re-verified to resume registration of the same attempt; in this case, the finished scan result is not changed. For an upload whose registration is complete, no additional scan attempts are created in this table.

**Permissions and result trust.** The Worker or the result-receiving process selects the relevant DB and storage using customer connection information managed by the server. The sender, execution identification, and original object of a scan result are verified, and the judgment is not finalized based on user input. Passing the scan does not mean file access permission or completion of business approval; existing business permissions are checked again at actual linking or download.

**History and retention.** Scan requests, status transitions, final judgments, and file registrations are recorded in the Audit Trail. Scan results linked to a file subject to retention are kept for the auditable period of that file. Whether and when to delete unregistered, malicious, or unscannable originals is managed by the quarantine file policy, and even if an original is cleaned up, the scan result and processing reason are retained. The long-term lock policy for approval evidence is not applied wholesale to quarantined originals.

[↑ Back to top](#top)

---

<a id="table-evidence_link"></a>
### 18. Evidence File Link (`evidence_link`)

| Item | Definition |
|---|---|
| Description | Manages N:M links between documents/test items and evidence files |
| Primary Key | `evidence_link_id` |
| Main References (FK) | `project_id, file_id, created_by, updated_by` |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 223 | Evidence Link ID | `evidence_link_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Unique identifier of a link between a document/test item and an evidence file. Duplicates of (project_id, file_id, target_entity_type, target_entity_id, evidence_type) are not allowed among rows where deleted_at IS NULL. | `00000000-0000-0000-0000-000000000001` |
| 224 | Project ID | `project_id` | `uuid` | N | Y | `validation_project.project_id` | Y | - | N | Y | N | Y | ID of the project to which the evidence link belongs | `00000000-0000-0000-0000-000000000001` |
| 225 | File ID | `file_id` | `uuid` | N | Y | `file_asset.file_id` | Y | - | N | Y | N | Y | ID of the linked evidence file | `00000000-0000-0000-0000-000000000001` |
| 226 | Target Entity Type | `target_entity_type` | `varchar(50)` | N | N | - | Y | - | N | Y | N | Y | REQUIREMENT / FDS_SPEC / DDS_SPEC / VP_PLAN / QIA_MODULE_ITEM / VENDOR_AUDIT / DQ_ITEM / FRA_ITEM / IQ_ITEM / OQ_ITEM / PQ_ITEM / IQ_EXECUTION / OQ_EXECUTION / PQ_EXECUTION / IQ_STEP_EXECUTION / OQ_STEP_EXECUTION / PQ_STEP_EXECUTION / VSR_ASSESSMENT / DEVIATION / DELIVERABLE_REVISION | `IQ_STEP_EXECUTION` |
| 227 | Target Entity ID | `target_entity_id` | `uuid` | N | N | - | Y | - | N | Y | N | Y | PK value of the table corresponding to target_entity_type. No physical FK is set because this is a polymorphic reference | `00000000-0000-0000-0000-000000000001` |
| 228 | Evidence Type | `evidence_type` | `varchar(50)` | N | N | - | Y | `'TEST_RESULT'` | N | Y | N | Y | TEST_RESULT, SCREENSHOT, LOG, REPORT, APPROVAL_DOCUMENT | `TEST_RESULT` |
| 229 | Evidence Description | `description` | `text` | N | N | - | N | - | N | N | N | Y | Content of the evidence file and purpose of the link | `Screen capture of IQ execution results` |
| 230 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Evidence link creation time (UTC) | `2026-09-01T10:00:00Z` |
| 231 | Author ID | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | ID of the user who created the evidence link | `00000000-0000-0000-0000-000000000001` |
| 232 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Evidence link last update time (UTC) | `2026-09-01T10:00:00Z` |
| 233 | Updated By ID | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | ID of the user who last updated the evidence link | `00000000-0000-0000-0000-000000000001` |
| 234 | Deleted At | `deleted_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Soft-deletion time of the evidence link | `2026-09-02T10:00:00Z` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `uq_evidence_link_1` | UNIQUE | `project_id, file_id, target_entity_type, target_entity_id, evidence_type, deleted_at` | UNIQUE (project_id,file_id,target_entity_type,target_entity_id,evidence_type) WHERE deleted_at IS NULL |
| `rule_evidence_link_2` | Business validation | - | Checks the actual PK, same project, and exact revision for each target type. The polymorphic reference is not shown as a physical FK. |
| `rule_evidence_link_3` | Business validation | - | Per-step attachments are linked to each IQ/OQ/PQ_STEP_EXECUTION, and attachments for the whole attempt to each EXECUTION. VA attachments are linked, possibly several, to the vendor_audit revision row (audit_id) as VENDOR_AUDIT, with evidence_type REPORT. When a VA is revised, the links of the previous revision are copied to the new revision with the same file_id, and the links of the previous revision are left unchanged. Attachments of approved targets are not overwritten. |
| `rule_evidence_link_4` | Business validation | `file_id` | Only files that meet the file_asset registration conditions are linked. For UPLOAD, the no-threats-found scan and the identity of the registered file with the original are confirmed, and the quarantine path or scan job ID is not used in place of file_id. |
| `ck_evidence_link_target_type` | CHECK | `target_entity_type` | CHECK (target_entity_type IN ('REQUIREMENT','FDS_SPEC','DDS_SPEC','VP_PLAN','QIA_MODULE_ITEM','VENDOR_AUDIT','DQ_ITEM','FRA_ITEM','IQ_ITEM','OQ_ITEM','PQ_ITEM','IQ_EXECUTION','OQ_EXECUTION','PQ_EXECUTION','IQ_STEP_EXECUTION','OQ_STEP_EXECUTION','PQ_STEP_EXECUTION','VSR_ASSESSMENT','DEVIATION','DELIVERABLE_REVISION')) |
| `ck_evidence_link_type` | CHECK | `evidence_type` | CHECK (evidence_type IN ('TEST_RESULT','SCREENSHOT','LOG','REPORT','APPROVAL_DOCUMENT')) |

#### Business Rules

For the primary attachment of FDS/DDS, the file_id in the respective table is the original. The same primary attachment is not duplicated and edited here as a separate original.

When IQ/OQ/PQ step evidence or a VA attachment is newly uploaded, it is first requested via file_link_request (EVIDENCE), and once the file passes the scan, a row in this table is created according to that request. When carrying existing evidence over to a new revision during a revision, or attaching an already registered file to another target, link it directly with the existing file_id.

[↑ Back to top](#top)

---

<a id="table-file_link_request"></a>
### 19. File Link Request (`file_link_request`)

| Item | Definition |
|---|---|
| Description | A request that records in advance which business target an uploaded file will be linked to after it passes the scan. The file scan Worker links it automatically when it passes |
| Primary Key | `link_request_id` |
| Main References (FK) | `project_id, file_id, evidence_link_id, created_by, updated_by` |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 235 | Link Request ID | `link_request_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Unique identifier of the file link request | `00000000-0000-0000-0000-000000000001` |
| 236 | Upload ID | `upload_id` | `uuid` | N | N | - | Y | - | N | Y | N | Y | file_scan_job.upload_id. Because scan_job_id changes on rescan, the request is made per upload rather than per scan attempt. It is not a table key, so no physical FK is defined | `00000000-0000-0000-0000-000000000001` |
| 237 | Project ID | `project_id` | `uuid` | N | Y | `validation_project.project_id` | Y | - | N | Y | N | Y | Project to which the link target belongs | `00000000-0000-0000-0000-000000000001` |
| 238 | Link Kind | `link_kind` | `varchar(20)` | N | N | - | Y | - | N | N | N | Y | EVIDENCE=create an evidence_link row, PRIMARY_FILE=fill in the file_id of the target row | `EVIDENCE` |
| 239 | Target Entity Type | `target_entity_type` | `varchar(50)` | N | N | - | Y | - | N | Y | N | Y | EVIDENCE: IQ_STEP_EXECUTION / OQ_STEP_EXECUTION / PQ_STEP_EXECUTION / VENDOR_AUDIT. PRIMARY_FILE: FDS_SPEC / DDS_SPEC | `IQ_STEP_EXECUTION` |
| 240 | Target Entity ID | `target_entity_id` | `uuid` | N | N | - | Y | - | N | Y | N | Y | PK of the target row. No physical FK because this is a polymorphic reference (same approach as evidence_link) | `00000000-0000-0000-0000-000000000001` |
| 241 | Evidence Type | `evidence_type` | `varchar(50)` | N | N | - | N | - | N | N | N | Y | Required for EVIDENCE; same value as evidence_link.evidence_type (REPORT for VA attachments). NULL for PRIMARY_FILE | `TEST_RESULT` |
| 242 | Evidence Description | `description` | `text` | N | N | - | N | - | N | N | N | Y | Used only for EVIDENCE and moved to evidence_link.description when linked. NULL for PRIMARY_FILE | `Screen capture of IQ step 3 results` |
| 243 | Request Status | `request_status` | `varchar(20)` | N | N | - | Y | `'WAITING'` | N | Y | N | Y | WAITING=awaiting scan, LINKED=link completed, BLOCKED=blocked by the scan (no file_asset), FAILED=the file passed but linking failed (target locked, etc.), CANCELLED=cancelled by the user or target draft deleted | `WAITING` |
| 244 | Linked File ID | `file_id` | `uuid` | N | Y | `file_asset.file_id` | N | - | N | Y | N | Y | File that passed the scan and was linked. Required for LINKED | `00000000-0000-0000-0000-000000000001` |
| 245 | Created Evidence Link ID | `evidence_link_id` | `uuid` | N | Y | `evidence_link.evidence_link_id` | N | - | N | Y | N | Y | evidence_link row created by linking as EVIDENCE. Required when EVIDENCE and LINKED | `00000000-0000-0000-0000-000000000001` |
| 246 | Linked At | `linked_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Time the link to the business target was completed. Required for LINKED | `2026-09-01T10:05:00Z` |
| 247 | Failure Reason Code | `failure_code` | `varchar(50)` | N | N | - | N | - | N | N | N | Y | Block/failure reason code. BLOCKED (the file did not pass the scan and must be uploaded again): THREATS_FOUND, ENCRYPTED, FORMAT_MISMATCH, UNSUPPORTED_EXTENSION, SOURCE_MISMATCH, ENGINE_UNSCANNABLE, SIZE_LIMIT_EXCEEDED, MACRO_FOUND, SCAN_FAILED, SCAN_CANCELLED. FAILED (the file is valid but could not be linked to the business target): TARGET_NOT_FOUND, TARGET_LOCKED, FILE_NOT_FOUND, FILE_PROJECT_MISMATCH, FILE_CATEGORY_MISMATCH. Required for BLOCKED/FAILED and used as the reason shown to the user on screen (ck_file_link_failure_code) | - |
| 248 | Failure Reason | `failure_message` | `text` | N | N | - | N | - | N | N | N | Y | Description of the block/failure reason | - |
| 249 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Request creation time (UTC) | `2026-09-01T10:00:00Z` |
| 250 | Requester ID | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | User who made the request. Must be the same as the user who uploaded the file | `00000000-0000-0000-0000-000000000001` |
| 251 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Request last update time (UTC) | `2026-09-01T10:05:00Z` |
| 252 | Updated By ID | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | Party that last changed the request status. The user_id of the SYSTEM account if changed by the Worker | `00000000-0000-0000-0000-000000000001` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `uq_file_link_request_upload` | UNIQUE | `upload_id, request_status` | UNIQUE (upload_id) WHERE request_status <> 'CANCELLED' |
| `ck_file_link_kind` | CHECK | `link_kind` | CHECK (link_kind IN ('EVIDENCE','PRIMARY_FILE')) |
| `ck_file_link_target` | CHECK | `link_kind, target_entity_type` | CHECK ((link_kind='EVIDENCE' AND target_entity_type IN ('IQ_STEP_EXECUTION','OQ_STEP_EXECUTION','PQ_STEP_EXECUTION','VENDOR_AUDIT')) OR (link_kind='PRIMARY_FILE' AND target_entity_type IN ('FDS_SPEC','DDS_SPEC'))) |
| `ck_file_link_evidence_type` | CHECK | `link_kind, evidence_type, description` | CHECK ((link_kind='EVIDENCE' AND evidence_type IS NOT NULL AND evidence_type IN ('TEST_RESULT','SCREENSHOT','LOG','REPORT','APPROVAL_DOCUMENT')) OR (link_kind='PRIMARY_FILE' AND evidence_type IS NULL AND description IS NULL)) |
| `ck_file_link_status` | CHECK | `request_status` | CHECK (request_status IN ('WAITING','LINKED','BLOCKED','FAILED','CANCELLED')) |
| `ck_file_link_status_state` | CHECK | `request_status, link_kind, file_id, evidence_link_id, linked_at, failure_code` | CHECK ((request_status='WAITING' AND file_id IS NULL AND linked_at IS NULL AND failure_code IS NULL) OR (request_status='LINKED' AND file_id IS NOT NULL AND linked_at IS NOT NULL AND (link_kind<>'EVIDENCE' OR evidence_link_id IS NOT NULL)) OR (request_status='BLOCKED' AND file_id IS NULL AND failure_code IS NOT NULL) OR (request_status='FAILED' AND failure_code IS NOT NULL) OR (request_status='CANCELLED' AND linked_at IS NULL)) |
| `ck_file_link_evidence_link` | CHECK | `link_kind, evidence_link_id` | CHECK (evidence_link_id IS NULL OR link_kind='EVIDENCE') |
| `ck_file_link_failure_code` | CHECK | `request_status, failure_code` | CHECK ((failure_code IS NULL OR failure_code IN ('THREATS_FOUND','ENCRYPTED','FORMAT_MISMATCH','UNSUPPORTED_EXTENSION','SOURCE_MISMATCH','ENGINE_UNSCANNABLE','SIZE_LIMIT_EXCEEDED','MACRO_FOUND','SCAN_FAILED','SCAN_CANCELLED','TARGET_NOT_FOUND','TARGET_LOCKED','FILE_NOT_FOUND','FILE_PROJECT_MISMATCH','FILE_CATEGORY_MISMATCH')) AND (request_status <> 'BLOCKED' OR failure_code IN ('THREATS_FOUND','ENCRYPTED','FORMAT_MISMATCH','UNSUPPORTED_EXTENSION','SOURCE_MISMATCH','ENGINE_UNSCANNABLE','SIZE_LIMIT_EXCEEDED','MACRO_FOUND','SCAN_FAILED','SCAN_CANCELLED')) AND (request_status <> 'FAILED' OR failure_code IN ('TARGET_NOT_FOUND','TARGET_LOCKED','FILE_NOT_FOUND','FILE_PROJECT_MISMATCH','FILE_CATEGORY_MISMATCH'))) |
| `rule_file_link_request_1` | Business validation | `created_by, upload_id, target_entity_type, target_entity_id` | The requester must be the same as the user who uploaded the file (file_scan_job.uploaded_by). The link target must exist, belong to the same project, and be in an editable state, and the requester must have edit permission on the target. The editable state is: for FDS/DDS/VA, before submission (REVIEW); for IQ/OQ/PQ step executions, when the execution_status of the parent execution (*_execution) is IN_PROGRESS (before results are registered). |
| `rule_file_link_request_2` | Business validation | `request_status` | Link processing locks the request row and then changes its status. If the file has already passed the scan at the time of the request, it is linked immediately; otherwise, the Worker links it after the scan passes. File registration (file_asset) and business linking are in separate transactions, so even if linking fails, the file that passed the scan is kept, and FAILED and the reason are recorded. |
| `rule_file_link_request_3` | Business validation | `request_status` | When the user cancels, WAITING/BLOCKED/FAILED requests are changed to CANCELLED. When an FDS/DDS draft is deleted (deleted_at) or the parent execution of an IQ/OQ/PQ step execution is aborted (ABORTED), the unlinked (WAITING/BLOCKED/FAILED) requests for that target are changed to CANCELLED in the same transaction. When the user re-uploads the file of a BLOCKED/FAILED request, a new request is created and the previous request is changed to CANCELLED in the same transaction. LINKED requests are not cancelled. |
| `rule_file_link_request_4` | Business validation | `target_entity_type, target_entity_id, request_status` | Before submission or result registration for the target, check whether any WAITING/BLOCKED/FAILED requests exist; if so, proceeding is not allowed. BLOCKED/FAILED are resolved by the user cancelling or re-uploading. |

#### Business Rules

The user waits only until the file upload completes, and the Worker handles malware and format scanning separately. To uphold the principle that only files that passed the scan are registered as file_asset (rule_file_asset_scan), the upload and the link target are first recorded in this table, and when the scan passes, the Worker creates an evidence_link row for EVIDENCE (created_by is the requester) and fills in the file_id of fds_spec/dds_spec for PRIMARY_FILE.

Audit records for request registration and cancellation are recorded with the screen's menu_code (USER), and the Worker's status transitions and linking with SYSTEM_PROCESS (SYSTEM/BATCH). For VA attachments whose upload is not yet linked, 'scan in progress', blocked and failed are shown from the request status in this table.

When carrying existing evidence over to a new revision during a revision, or attaching an already registered file to another target (such as a deviation), there is no upload, so this table is not used and the link is made directly with the existing file_id. How to clean up files that were uploaded but not requested is determined separately.

[↑ Back to top](#top)

---

## System

<a id="table-system_asset"></a>
### 20. System/Equipment Identification (`system_asset`)

| Item | Definition |
|---|---|
| Description | Baseline information for systems/equipment subject to validation (management number, GAMP category) |
| Primary Key | `system_id` |
| Main References (FK) | `organization_id` |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 253 | System ID | `system_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Unique system identifier | `00000000-0000-0000-0000-000000000001` |
| 254 | Organization ID | `organization_id` | `uuid` | N | Y | `organization.organization_id` | Y | - | N | Y | N | Y | Customer company or operating organization to which the system/equipment belongs | `00000000-0000-0000-0000-000000000001` |
| 255 | Management Number | `management_number` | `varchar(100)` | N | N | - | Y | - | N | Y | N | Y | Asset/equipment management number | `EQ-MES-2024-001` |
| 256 | System Name | `system_name` | `varchar(200)` | N | N | - | Y | - | N | N | N | Y | System/equipment name | `Sample System` |
| 257 | Major Category | `major_category` | `varchar(100)` | N | N | - | Y | - | N | N | N | Y | Major category name from validation_category. Stores the name without linking to the category table | `Computerized systems` |
| 258 | Middle Category | `middle_category` | `varchar(100)` | N | N | - | Y | - | N | N | N | Y | Middle category name from validation_category, belonging to the middle category | `Laboratory analysis management` |
| 259 | Sub Category | `target_type` | `varchar(100)` | N | N | - | Y | - | N | N | N | Y | Sub category name from validation_category, belonging to the selected middle category | `LIMS` |
| 260 | Formal Name | `formal_name` | `varchar(300)` | N | N | - | N | - | N | N | N | Y | Full name of the system for the sub category. Optional, entered after choosing the sub category; NULL if not entered | `Laboratory Information Management System` |
| 261 | Responsible Department | `department_name` | `varchar(100)` | N | N | - | Y | - | N | N | N | Y | Department responsible for management/operation | `Production Engineering Team` |
| 262 | Installation Location | `location` | `varchar(200)` | N | N | - | Y | - | N | N | N | Y | Physical/logical installation location | `Server room, Building A, 3F` |
| 263 | Vendor | `vendor` | `varchar(100)` | N | N | - | Y | - | N | N | N | Y | Equipment/system vendor name | `Sample Vendor` |
| 264 | Model Name | `model_name` | `varchar(100)` | N | N | - | Y | - | N | N | N | Y | Equipment/system model name | `FillMaster 500` |
| 265 | Remarks | `remarks` | `text` | N | N | - | N | - | N | N | N | Y | Other notes entered in step 1 (basic information) of the creation screen. Optional | - |
| 266 | Purpose of Use | `description` | `text` | N | N | - | Y | - | N | N | N | Y | What the system is used for (e.g. a system that manages laboratory samples and raw data together). A required input on the creation screen | `Production process data collection and control` |
| 267 | Introduction Type | `introduction_type` | `varchar(50)` | N | N | - | Y | - | N | N | N | Y | How the system is introduced. COMMERCIAL_PACKAGE=commercial package, SAAS_SUBSCRIPTION=SaaS subscription, IN_HOUSE_DEVELOPMENT=in-house development, EXISTING_SYSTEM_EXTENSION=extension of an existing system | `COMMERCIAL_PACKAGE` |
| 268 | Build Structure | `build_structure` | `text` | N | N | - | N | - | N | N | N | Y | How the system is built, e.g. when the solution provider and the implementer differ | - |
| 269 | Existing System Status | `existing_system_status` | `text` | N | N | - | N | - | N | N | N | Y | Whether the existing system has already been validated, and the configuration added or changed this time | - |
| 270 | Components | `components` | `text` | N | N | - | N | - | N | N | N | Y | Servers, PCs, equipment and software, with their specifications and identification numbers | - |
| 271 | Functional Modules | `functional_modules` | `text` | N | N | - | N | - | N | N | N | Y | Business functions the system provides (e.g. sample receipt, test results, raw data management) | - |
| 272 | Interfaced Systems | `interfaces` | `text` | N | N | - | N | - | N | N | N | Y | Connected systems and equipment and the confirmed data exchanged with them (e.g. receiving ERP material masters, sending test results) | - |
| 273 | CS Included | `is_cs_included` | `boolean` | N | N | - | Y | `TRUE` | N | N | N | Y | Whether a computerized system is included | `TRUE` |
| 274 | Software Version | `software_version` | `varchar(100)` | N | N | - | N | - | N | N | N | Y | Software version of the computerized system. Distinct from the inventory revision number. | `4.8.2` |
| 275 | Inventory Revision Number | `revision_number` | `integer` | N | N | - | Y | `1` | N | N | N | Y | Integer version incremented by the revision function. Separate from the software version | `2` |
| 276 | GAMP Category | `gamp_category` | `varchar(50)` | N | N | - | N | - | N | N | N | Y | Screen selection value CATEGORY_1/CATEGORY_3/CATEGORY_4/CATEGORY_5 (GAMP 5 software categories: 1=infrastructure software, 3=non-configured products, 4=configured products, 5=custom applications). Category 2 was retired in GAMP 5 and is not used. NULL if not selected | `CATEGORY_4` |
| 277 | GxP Applicability | `gxp_applicability` | `varchar(20)` | N | N | - | N | - | N | N | N | Y | APPLICABLE=applicable, NOT_APPLICABLE=not applicable. NULL if not selected | `APPLICABLE` |
| 278 | Part 11 Applicability | `part11_applicability` | `varchar(20)` | N | N | - | N | - | N | N | N | Y | APPLICABLE=applicable, NOT_APPLICABLE=not applicable. NULL if not selected | `APPLICABLE` |
| 279 | Approval Status | `approval_status` | `varchar(30)` | N | N | - | Y | `'DRAFT'` | N | N | N | Y | DRAFT=being drafted, REVIEW=under review, APPROVAL=under approval, APPROVED=approved, REAPPROVAL_REQUIRED=re-approval required, REJECTED=rejected, CANCELLED=cancelled. Modifications after REJECTED or CANCELLED are handled as a new revision with an incremented revision_number | `DRAFT` |
| 280 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Record creation time (UTC) | `2026-08-25T00:00:00Z` |
| 281 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Record last update time (UTC) | `2026-08-25T00:00:00Z` |
| 282 | In-use/Disposal Status | `lifecycle_status` | `varchar(20)` | N | N | - | Y | `'ACTIVE'` | N | N | N | Y | ACTIVE=in use, DISPOSED=disposed. Separate from the approval status | `ACTIVE` |
| 283 | Disposed At | `disposed_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Time the disposal electronic signature was completed | `2026-09-01T00:00:00Z` |
| 284 | Disposal Reason | `disposal_reason` | `text` | N | N | - | N | - | N | N | N | Y | Reason entered on the disposal screen | - |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `uq_system_asset_1` | UNIQUE | `organization_id, management_number` | UNIQUE (organization_id, management_number) |
| `ck_system_asset_2` | CHECK | `revision_number` | CHECK (revision_number >= 1) |
| `ck_system_asset_3` | CHECK | `gxp_applicability` | CHECK (gxp_applicability IS NULL OR gxp_applicability IN ('APPLICABLE','NOT_APPLICABLE')) |
| `ck_system_asset_4` | CHECK | `part11_applicability` | CHECK (part11_applicability IS NULL OR part11_applicability IN ('APPLICABLE','NOT_APPLICABLE')) |
| `ck_system_asset_5` | CHECK | `lifecycle_status` | CHECK (lifecycle_status IN ('ACTIVE','DISPOSED')) |
| `ck_system_asset_6` | CHECK | `gamp_category` | CHECK (gamp_category IS NULL OR gamp_category IN ('CATEGORY_1','CATEGORY_3','CATEGORY_4','CATEGORY_5')) |
| `ck_system_asset_7` | CHECK | `approval_status` | CHECK (approval_status IN ('DRAFT','REVIEW','APPROVAL','APPROVED','REAPPROVAL_REQUIRED','REJECTED','CANCELLED')) |
| `ck_system_asset_8` | CHECK | `lifecycle_status, disposed_at, disposal_reason` | CHECK (lifecycle_status <> 'DISPOSED' OR (disposed_at IS NOT NULL AND disposal_reason IS NOT NULL AND length(trim(disposal_reason)) > 0)) |
| `rule_system_asset_9` | Business validation | `lifecycle_status` | The transition to DISPOSED is saved in the same transaction as the DISPOSE event of system_asset_revision (disposal electronic signature required, rule_system_asset_revision_4), and disposed_at is equal to that signature time. |
| `ck_system_asset_10` | CHECK | `introduction_type` | CHECK (introduction_type IN ('COMMERCIAL_PACKAGE','SAAS_SUBSCRIPTION','IN_HOUSE_DEVELOPMENT','EXISTING_SYSTEM_EXTENSION')) |
| `ck_system_asset_cs_fields` | CHECK | `is_cs_included, software_version, gamp_category, gxp_applicability, part11_applicability` | CHECK (is_cs_included = FALSE OR (software_version IS NOT NULL AND gamp_category IS NOT NULL AND gxp_applicability IS NOT NULL AND part11_applicability IS NOT NULL)) |

#### Business Rules

If CS is included (is_cs_included=TRUE), software version, GAMP, GxP and Part 11 are required (ck_system_asset_cs_fields). The major, middle and sub categories store category names from validation_category and are not linked to the category table by FK. The 3-level classification allows only selectable combinations, and the server checks on save that the combination exists in the category table.

The list of linked projects is retrieved via validation_project.system_id. Revision, approval and disposal history is linked through system_asset_revision and the electronic signature / audit trail records.

When approved information is changed, the revision number is incremented and approval_status is set to REAPPROVAL_REQUIRED (re-approval required). In this status the record can be edited like a draft (DRAFT), and it switches to REVIEW when submitted. Do not confuse a change to the software version itself with a revision of the inventory document.

Modifications to business fields that have been approved, rejected or cancelled are handled with a new revision_number and re-approval. Changes to the latest system information do not alter the original content of past system_asset_revision records or the approved revision adopted by a project.

[↑ Back to top](#top)

---

<a id="table-system_asset_revision"></a>
### 21. System Inventory Revision History (`system_asset_revision`)

| Item | Definition |
|---|---|
| Description | History of registration, modification, approval and disposal processing per inventory revision number |
| Primary Key | `system_revision_id` |
| Main References (FK) | `system_id, processed_by, signature_id` |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 285 | Inventory History ID | `system_revision_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Unique identifier of this row | `00000000-0000-0000-0000-000000000001` |
| 286 | System ID | `system_id` | `uuid` | N | Y | `system_asset.system_id` | Y | - | N | Y | N | Y | References system_asset.system_id | `00000000-0000-0000-0000-000000000001` |
| 287 | Revision Number | `revision_number` | `integer` | N | N | - | Y | - | N | N | N | Y | Inventory revision number at the time of processing | `2` |
| 288 | Action Type | `action_type` | `varchar(20)` | N | N | - | Y | - | N | N | N | Y | REGISTER=register, SAVE=save, REVISE=revise, APPROVE=approve, DISPOSE=dispose | `REVISE` |
| 289 | Change / Action Reason | `change_reason` | `text` | N | N | - | N | - | N | N | N | Y | Reason, required for revision or disposal | - |
| 290 | Approval Status After Processing | `approval_status` | `varchar(30)` | N | N | - | Y | - | N | N | N | Y | Same codes as system_asset.approval_status | `REVIEW` |
| 291 | Processed By ID | `processed_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |
| 292 | Processed At | `processed_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Date/time shown on the history screen | `2026-09-01T00:00:00Z` |
| 293 | Processing Electronic Signature ID | `signature_id` | `uuid` | N | Y | `electronic_signature.signature_id` | N | - | N | Y | N | Y | Electronic signature linked to the approval or disposal. Multiple signatures are retrieved from the signature history of the same target | `00000000-0000-0000-0000-000000000001` |
| 294 | Original Content Format Version | `snapshot_schema_version` | `varchar(50)` | N | N | - | Y | `'ASSET-2'` | N | N | N | Y | Version of the field composition and data types of asset_snapshot. Past format definitions are preserved. ASSET-2 is the format that adds the formal name, remarks, introduction type, build structure, existing system status, components, functional modules and interfaced systems and makes the purpose of use (description) required; rows stored earlier keep ASSET-1. | `ASSET-2` |
| 295 | Inventory Original Content at Processing | `asset_snapshot` | `jsonb` | N | N | - | Y | - | N | N | N | Y | Stores all column values of system_asset after processing, including field names and NULLs. For an approval event, it must match the business original content that received final approval. | - |
| 296 | Original Content Hash | `snapshot_hash` | `varchar(64)` | N | N | - | Y | - | N | N | N | Y | Lowercase 64-character SHA-256 of {schema_version:snapshot_schema_version,body:asset_snapshot} serialized with the same canonicalization rules as the electronic signature. Distinct from the electronic signature's full signature-bundle hash. | - |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `ck_system_asset_revision_1` | CHECK | `revision_number` | CHECK (revision_number >= 1) |
| `rule_system_asset_revision_2` | Business validation | - | Because multiple processing history records (register/save/approve, etc.) can exist for the same system and revision number, no UNIQUE is defined on those two columns alone. |
| `rule_system_asset_revision_3` | Business validation | - | If action_type is REVISE or DISPOSE, change_reason cannot be empty. |
| `rule_system_asset_revision_4` | Business validation | - | DISPOSE processing requires signature_id, with signature_action=DISPOSE, and the signature target is the system_id of system_asset and the corresponding revision_number. |
| `uq_asset_approved_revision` | UNIQUE | `system_id, revision_number, action_type` | UNIQUE (system_id, revision_number) WHERE action_type='APPROVE' |
| `ck_asset_event_kind` | CHECK | `action_type` | CHECK (action_type IN ('REGISTER','SAVE','REVISE','APPROVE','DISPOSE')) |
| `ck_asset_approval_signature` | CHECK | `action_type, approval_status, signature_id` | CHECK (action_type <> 'APPROVE' OR (approval_status='APPROVED' AND signature_id IS NOT NULL)) |
| `ck_asset_revision_status` | CHECK | `approval_status` | CHECK (approval_status IN ('DRAFT','REVIEW','APPROVAL','APPROVED','REAPPROVAL_REQUIRED','REJECTED','CANCELLED')) |

#### Business Rules

Each processing event is appended together with the full original content at that time. Event rows and original content are not modified or deleted. Before/after comparisons are retrieved from audit_trail, and past approved original content is retrieved directly from the asset_snapshot of the APPROVE event. The approval target is identified by the system_id of system_asset and the corresponding revision_number.

The APPROVE event is a record of final approval completion, not a per-review-step event. The signature target's system_id and revision number must match the business fields of the approved original content. The comparison scope, excluding management metadata such as approval status and processing time, follows the electronic signature original content format. There is only one final approved original content per revision, and any change to business content after approval is assigned a new revision number. Save, revision, signature and final approval events are recorded in the same transaction as the change to the source record.

[↑ Back to top](#top)

---

## Library

<a id="table-library_item"></a>
### 22. Library Item Master (`library_item`)

| Item | Definition |
|---|---|
| Description | Master of reusable standard library items for URS, FRA, IQ, OQ and PQ |
| Primary Key | `library_id` |
| Main References (FK) | `category_id` |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 297 | Library ID | `library_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Unique identifier of the library item | `00000000-0000-0000-0000-000000000001` |
| 298 | Module Type | `module_type` | `varchar(20)` | N | N | - | Y | - | N | Y | N | Y | Distinguishes the 5 library tabs: URS/FRA/IQ/OQ/PQ | `URS` |
| 299 | Code | `code` | `varchar(50)` | N | N | - | Y | - | N | Y | N | Y | Item code within the library type. A composite UNIQUE on (module_type, code) applies. Assigned by the server in the format defined in rule_library_item_6 | `URS-C7-14-1-U001` |
| 300 | Category | `category` | `varchar(100)` | N | N | - | N | - | N | Y | N | Y | Column formerly used for the FRA/IQ/OQ/PQ category. All five types are now classified by category_id, so it is no longer entered and will be dropped in the next change | - |
| 301 | Item Name / Function Name | `title` | `varchar(200)` | N | N | - | Y | - | N | N | N | Y | Function name for URS, risk item name for FRA, and test item name for IQ/OQ/PQ. For URS and FRA it is not entered on the screen; it is filled with the sub category name at registration | `Common electronic records` |
| 302 | Requirement / Procedure | `requirement_text` | `text` | N | N | - | N | - | N | N | N | Y | URS requirement body. Required for the URS type; NULL allowed for other types | `On every data creation, modification or deletion...` |
| 303 | Expected Result | `expected_result` | `text` | N | N | - | N | - | N | N | N | Y | IQ/OQ/PQ expected result. Kept to preserve earlier records and no longer entered | - |
| 304 | Acceptance Criteria | `acceptance_criteria` | `text` | N | N | - | N | - | N | N | N | Y | Acceptance criteria for IQ/OQ/PQ. Not used for URS or FRA (NULL) | `Matches the approved specification` |
| 305 | Regulatory Basis | `regulation` | `text` | N | N | - | N | - | N | N | N | Y | Regulatory basis displayed and manually entered on the screen. Structured clauses are linked in library_item_regulation, and the same basis is not edited in both places. | `21 CFR 11.10(e)` |
| 306 | In Use | `is_active` | `boolean` | N | N | - | Y | `TRUE` | N | N | N | Y | Whether active (TRUE/FALSE). When an item is deleted, the row is not removed but set to FALSE | `TRUE` |
| 307 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Record creation time (UTC) | `2026-08-25T00:00:00Z` |
| 308 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Record last update time (UTC) | `2026-08-25T00:00:00Z` |
| 309 | Provision Type | `provision_type` | `varchar(20)` | N | N | - | Y | - | N | N | N | Y | BUILTIN=built-in, CUSTOM=user-defined. Required for all five types; the modification and deletion rule is rule_library_item_7 | `CUSTOM` |
| 310 | Category ID | `category_id` | `uuid` | N | Y | `validation_category.category_id` | Y | - | N | Y | N | Y | A sub category of validation_category (category_level=3); the major and middle categories are looked up through the parent categories. Required for all five types and never changed after registration | `00000000-0000-0000-0000-000000000001` |
| 311 | Test Content | `test_content` | `text` | N | N | - | N | - | N | N | N | Y | IQ/OQ/PQ-only test content. The step-by-step procedure is held in test_steps | - |
| 312 | Test Steps | `test_steps` | `jsonb` | N | N | - | N | - | N | N | N | Y | IQ/OQ/PQ only. A string array holding the step texts in order. Optional; the format and limits are in rule_library_item_9 | `["Print the printer configuration.", "Attach the printout to the test record."]` |
| 313 | Risk Scenario | `risk_scenario` | `text` | N | N | - | N | - | N | N | N | Y | FRA-only risk scenario | - |
| 314 | Potential Cause | `potential_cause` | `text` | N | N | - | N | - | N | N | N | Y | FRA only. Potential cause that makes the risk scenario occur. Optional | `Account permission misconfiguration` |
| 315 | Effects | `effects` | `text` | N | N | - | N | - | N | N | N | Y | FRA only. Effect when the risk occurs. Optional | `GMP records could be changed without authorization` |
| 316 | Current Process Control | `current_process_control` | `text` | N | N | - | N | - | N | N | N | Y | FRA only. Control currently in place to prevent or detect the risk. Optional | `Login authentication` |
| 317 | Severity (SEV) | `severity` | `smallint` | N | N | - | N | - | N | N | N | Y | FRA only. 1–5 | - |
| 318 | Occurrence (OCC) | `occurrence` | `smallint` | N | N | - | N | - | N | N | N | Y | FRA only. 1–5 | - |
| 319 | Detectability (DET) | `detectability` | `char(1)` | N | N | - | N | - | N | N | N | Y | FRA only. H/M/L | - |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `uq_library_item_1` | UNIQUE | `module_type, code` | UNIQUE (module_type, code) |
| `ck_library_item_2` | CHECK | `module_type` | CHECK (module_type IN ('URS','FRA','IQ','OQ','PQ')) |
| `rule_library_item_3` | Business validation | - | Provision type, category (sub category) and item name (title) are required for all five types. In addition, the requirement is required for URS; the scenario, SEV, OCC and DET for FRA; and the test content and acceptance criteria for IQ/OQ/PQ. The potential cause, effects and current process control for FRA and the test steps for IQ/OQ/PQ are optional. |
| `rule_library_item_4` | Business validation | `severity, occurrence, detectability` | For FRA, severity/occurrence are 1–5 and detectability is one of H/M/L. |
| `ck_library_item_provision_type` | CHECK | `provision_type` | CHECK (provision_type IN ('BUILTIN','CUSTOM')) |
| `ck_library_item_category` | CHECK | `category_id` | CHECK (category_id IS NOT NULL) |
| `rule_library_item_5` | Business validation | `category_id` | Only a sub category (category_level=3) can be assigned, and at registration only a category that is in use (is_active=TRUE) together with all of its parent categories is allowed. |
| `rule_library_item_6` | Business validation | `module_type, code` | The server assigns the code. For all five types, built-in items use {library type}-{sub category code}-{3-digit sequence} (e.g. URS-C1-1-1-001, FRA-C1-1-1-001) and custom items use {library type}-{sub category code}-U{3-digit sequence} (e.g. URS-C1-1-1-U001, FRA-C1-1-1-U001); within each library type and sub category, built-in and custom items are numbered separately. The code of a deleted item is not reused. |
| `rule_library_item_7` | Business validation | `provision_type, category_id, is_active` | For all five types, only custom (CUSTOM) items can be modified or deleted; built-in (BUILTIN) items cannot be modified or deleted. category_id is not changed after registration, and for URS items only the requirement body (requirement_text) is modified. Because business items reference library items through source_library_id, deletion does not remove the row but sets is_active=FALSE. |
| `rule_library_item_8` | Business validation | - | Additions, modifications and deletions by users are recorded in the Audit Trail (menu_code=LIBRARY) as CREATE, UPDATE and DELETE respectively, and no reason for change (reason_for_change) is entered. |
| `rule_library_item_9` | Business validation | `test_steps` | Used only for IQ, OQ and PQ; NULL for URS and FRA. It is a string array holding the step texts in order, and the server checks the limits of at most 100 steps and 4,000 characters per step. When imported into a project, the array is copied in order into rows of iq_step, oq_step and pq_step (step_order, instruction). |

#### Business Rules

For all five types, the classification is managed in category_id (sub category), and category is not used. For URS, the function name is managed in title, and acceptance_criteria is not used. When imported into a URS, the major, middle and sub category names of category_id are copied, and title (function name) is for display in the library only and is not copied.

When a template is applied to a requirement, risk or test, its body and input values are copied. Subsequent library modifications do not automatically change items that have already been authored or approved.

[↑ Back to top](#top)

---

<a id="table-validation_category"></a>
### 23. Validation Category (`validation_category`)

| Item | Definition |
|---|---|
| Description | List of major, middle and sub categories shared by URS, FRA, IQ, OQ and PQ. Used as the basis for the screen selection list, AI item generation and library classification. Each row is one category and points to its parent category, forming a three-level tree |
| Primary Key | `category_id` |
| Main References (FK) | `parent_category_id, created_by, updated_by` |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 320 | Category ID | `category_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Unique identifier of the category. Referenced by library_item.category_id | `00000000-0000-0000-0000-000000000001` |
| 321 | Category Code | `category_code` | `varchar(20)` | N | N | - | Y | - | Y | Y | N | Y | Format C{n} for a major category, C{n}-{n} for a middle category and C{n}-{n}-{n} for a sub category. Never changed after registration; used when categories are exchanged with the screen and the AI | `C1-1-1` |
| 322 | Category Level | `category_level` | `smallint` | N | N | - | Y | - | N | N | N | Y | 1=major category, 2=middle category, 3=sub category. Never changed after registration | `3` |
| 323 | Parent Category ID | `parent_category_id` | `uuid` | N | Y | `validation_category.category_id` | N | - | N | Y | N | Y | The category one level above. NULL for a major category, and never changed after registration | `00000000-0000-0000-0000-000000000001` |
| 324 | Category Name | `category_name` | `varchar(100)` | N | N | - | Y | - | N | N | N | Y | Name shown on screen. The same name is allowed under different parent categories (e.g. Scales under both Weighing and dispensing and General measurement) | `Scales` |
| 325 | Category Description | `description` | `text` | N | N | - | N | - | N | N | N | Y | Scope of the requirements that belong to the category. Used as guidance when a category is selected on the screen or by the AI | `Target types: electronic scales, platform scales. Functions covered: capacity and throughput, measurement performance, calibration management...` |
| 326 | Display Order | `display_order` | `integer` | N | N | - | Y | `1` | N | N | N | Y | Display order within the same parent category | `1` |
| 327 | In Use | `is_active` | `boolean` | N | N | - | Y | `TRUE` | N | Y | N | Y | If FALSE, hidden from the list for new selection. Values already assigned to library items are kept | `TRUE` |
| 328 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Category creation time (UTC) | `2026-11-23T00:00:00Z` |
| 329 | Created By ID | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | User who registered the category. The SYSTEM account for the default categories | `00000000-0000-0000-0000-000000000001` |
| 330 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Category last update time (UTC) | `2026-11-23T00:00:00Z` |
| 331 | Updated By ID | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | User who last updated the category | `00000000-0000-0000-0000-000000000001` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `ck_validation_category_level` | CHECK | `category_level` | CHECK (category_level IN (1,2,3)) |
| `ck_validation_category_parent` | CHECK | `category_level, parent_category_id` | CHECK ((category_level = 1 AND parent_category_id IS NULL) OR (category_level IN (2,3) AND parent_category_id IS NOT NULL)) |
| `uq_validation_category_name` | UNIQUE | `parent_category_id, category_name, is_active` | UNIQUE (parent_category_id, category_name) WHERE is_active = TRUE AND parent_category_id IS NOT NULL |
| `uq_validation_category_root_name` | UNIQUE | `category_name, is_active, parent_category_id` | UNIQUE (category_name) WHERE is_active = TRUE AND parent_category_id IS NULL |
| `rule_validation_category_1` | Business validation | `parent_category_id, category_code` | The parent category must be exactly one level above (category_level - 1). The code is the parent category's code followed by '-' and a sequence number (e.g. C1 → C1-1 → C1-1-1). |
| `rule_validation_category_2` | Business validation | `category_code, category_level, parent_category_id` | The code, level and parent category are not changed after registration. When a category name or description is corrected, the before and after values are recorded in the Audit Trail (menu_code=LIBRARY), and a change that alters the meaning deactivates the existing category and creates a new one. A category assigned to a library item is not deleted. |
| `rule_validation_category_3` | Business validation | `is_active` | The list for new selection shows only sub categories that are in use (is_active=TRUE) together with all of their parent categories. |

#### Business Rules

The default category scheme (9 major, 51 middle and 120 sub categories) is registered as initial data in each customer DB. The major categories are Production equipment (C1), Bioproduction equipment (C2), Support facilities and utilities (C3), Storage and transport equipment (C4), Laboratory equipment (C5), Medical device manufacturing equipment (C6), Computerized systems (C7), IT infrastructure (C8) and Common (C9). Electronic record requirements common to multiple systems (electronic signature, audit trail, account permissions, backup and recovery, etc.) are placed under Common electronic records (C7-14-1) in Computerized systems, and requirements common to multiple pieces of equipment are placed under Common equipment requirements (C9-1-1) in Common.

library_item points to one sub category through category_id for all five types, and the major and middle categories are looked up through the parent categories, so correcting a category name does not put the library out of line with the list. requirement stores category names and is not linked to this table (selected from the list or entered directly). system_asset also stores category names without linking to this table, and on save it is checked that the combination exists in this table. The screen and the AI look up the code, name, description, order and in-use flag as a major → middle → sub tree, and can use category_code when exchanging categories.

[↑ Back to top](#top)

---

## Validation

<a id="table-validation_project"></a>
### 24. Validation Project (`validation_project`)

| Item | Definition |
|---|---|
| Description | Per-system validation execution unit and scope (VP) |
| Primary Key | `project_id` |
| Main References (FK) | `system_id, created_by, updated_by, closure_requested_by, current_closure_request_id, current_system_baseline_id` |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 332 | Project ID | `project_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Unique project identifier | `00000000-0000-0000-0000-000000000001` |
| 333 | Project Code | `project_code` | `varchar(100)` | N | N | - | Y | - | Y | Y | N | Y | Project identification code. Generated automatically by the server when the project is created (rule_validation_project_code) | `VP-SYS-008-20260422` |
| 334 | Project Name | `project_name` | `varchar(200)` | N | N | - | Y | - | N | Y | N | Y | Project Name | `Test Equipment 3 CSV Project` |
| 335 | System ID | `system_id` | `uuid` | N | Y | `system_asset.system_id` | Y | - | N | Y | N | Y | References system_asset.system_id | `00000000-0000-0000-0000-000000000001` |
| 336 | Status | `status` | `varchar(20)` | N | N | - | Y | `'IN_PROGRESS'` | N | N | N | Y | IN_PROGRESS=in progress, CLOSED_NORMAL=normal closure, CLOSED_FORCED=forced closure | `IN_PROGRESS` |
| 337 | Validation Type | `validation_type` | `varchar(50)` | N | N | - | Y | `'NEW'` | N | N | N | Y | NEW=new, CHANGE=change, REVALIDATION=revalidation | `NEW` |
| 338 | Validation Level | `validation_level` | `varchar(20)` | N | N | - | Y | - | N | N | N | Y | LEVEL_1/LEVEL_2/LEVEL_3/CUSTOM. CUSTOM=user-defined, and the activities are stored in project_activity | `LEVEL_2` |
| 339 | Project Description | `remarks` | `text` | N | N | - | N | - | N | N | N | Y | Project description. An optional item entered in step 1 (basic information) of the creation screen | - |
| 340 | Background | `background` | `text` | N | N | - | Y | - | N | N | N | Y | Background of the project. A required input on the creation screen, used at the beginning of deliverables such as the VP | `Initiated to automate backups that had been run manually` |
| 341 | Purpose | `purpose` | `text` | N | N | - | Y | - | N | N | N | Y | Purpose of the project. A required input on the creation screen, used at the beginning of deliverables such as the VP | `Ensure the efficiency and integrity of test data management` |
| 342 | Change Description | `change_description` | `text` | N | N | - | N | - | N | N | N | Y | What is changed in this change. Entered as multiple lines, up to 4,000 characters. Required when the validation type (validation_type) is CHANGE, and NULL for NEW and REVALIDATION (ck_validation_project_change). Used in the 'project changes' cell of the VP scope table, and referenced by the AI when writing other deliverables | `Added automatic backup execution and changed the report template` |
| 343 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Record creation time (UTC) | `2026-08-25T00:00:00Z` |
| 344 | Author ID | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | Identifier of the user who created the project | `00000000-0000-0000-0000-000000000001` |
| 345 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Record last update time (UTC) | `2026-08-26T00:00:00Z` |
| 346 | Updated By ID | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | Identifier of the user who updated the project | `00000000-0000-0000-0000-000000000001` |
| 347 | Deleted At | `deleted_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Soft-deletion time | `2026-09-01T00:00:00Z` |
| 348 | Closure Type | `closure_type` | `varchar(20)` | N | N | - | N | - | N | Y | N | Y | Summary of the closure type of the current/final project_closure_request. Synchronized from the source request and not edited independently. | `FORCED` |
| 349 | Forced Closure Reason | `closure_reason` | `text` | N | N | - | N | - | N | N | N | Y | Summary of the forced closure reason of the current/final project_closure_request. Synchronized from the source request and not edited independently. | `Validation discontinued due to a change in business priorities` |
| 350 | Closure Requester ID | `closure_requested_by` | `uuid` | N | Y | `app_user.user_id` | N | - | N | Y | N | Y | Summary of the closure requester ID of the current/final project_closure_request. Synchronized from the source request and not edited independently. | `00000000-0000-0000-0000-000000000001` |
| 351 | Closure Requested At | `closure_requested_at` | `timestamptz` | N | N | - | N | - | N | Y | N | Y | Summary of the closure request time of the current/final project_closure_request. Synchronized from the source request and not edited independently. | `2026-09-14T09:00:00Z` |
| 352 | Closure Completed At | `closed_at` | `timestamptz` | N | N | - | N | - | N | Y | N | Y | Summary of the closure completion time of the current/final project_closure_request. Synchronized from the source request and not edited independently. | `2026-09-14T09:05:00Z` |
| 353 | Current Closure Request ID | `current_closure_request_id` | `uuid` | N | Y | `project_closure_request.closure_request_id` | N | - | N | Y | N | Y | Closure request whose closure progress status and reason are displayed | `00000000-0000-0000-0000-000000000001` |
| 354 | Current Validation Baseline | `current_system_baseline_id` | `uuid` | N | Y | `project_system_baseline.baseline_id` | N | - | N | Y | N | Y | The baseline of the same project that currently has is_current=TRUE. Required before the first business submission or test execution | - |
| 355 | Applied Dependency Condition Version | `dependency_set_version` | `varchar(50)` | N | N | - | Y | - | N | N | N | Y | Version of the dependency rule set adopted at project creation (activity_dependency.dependency_set_version) | `DEPENDENCY-1` |
| 356 | Applied Dependency Condition Original Content | `dependency_snapshot` | `jsonb` | N | N | - | Y | - | N | N | N | Y | Preserves all conditions active at creation time and their judgment semantics. {schema_version,version,definitions,conditions:[{activity_dependency_id,successor_activity_id,predecessor_activity_id,dependency_type,required_status,condition_type,condition_value,evaluation_order}]} | - |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `ck_validation_project_1` | CHECK | `status` | CHECK (status IN ('IN_PROGRESS','CLOSED_NORMAL','CLOSED_FORCED')) |
| `ck_validation_project_2` | CHECK | `validation_type` | CHECK (validation_type IN ('NEW','CHANGE','REVALIDATION')) |
| `ck_validation_project_3` | CHECK | `validation_level` | CHECK (validation_level IN ('LEVEL_1','LEVEL_2','LEVEL_3','CUSTOM')) |
| `ck_validation_project_change` | CHECK | `validation_type, change_description` | CHECK ((validation_type = 'CHANGE' AND change_description IS NOT NULL AND length(trim(change_description)) > 0 AND char_length(change_description) <= 4000) OR (validation_type <> 'CHANGE' AND change_description IS NULL)) |
| `rule_project_current_refs` | Business validation | `current_closure_request_id, current_system_baseline_id` | The current closure request and the validation baseline must both belong to this project. If a baseline exists, the current baseline reference must match the single row with is_current=TRUE. |
| `ck_validation_project_closure_type` | CHECK | `closure_type` | CHECK (closure_type IS NULL OR closure_type IN ('NORMAL','FORCED')) |
| `rule_validation_project_code` | Business validation | `project_code` | When a project is created, the server generates the code in the format VP-{system management number}-{creation date yyyyMMdd}, where the creation date is the date in Korea Standard Time (KST). From the second project created for the same system on the same day, -2, -3 and so on are appended in order. After creation the code does not change even if the system management number changes, and users cannot enter or edit it. |

#### Business Rules

The project name, target system, validation type, level, project description, background, purpose and change description shown on the screen are managed in this table; performing organizations are managed in project_party and the responsibility assignment per activity in project_activity_assignment. The background, purpose, performing organizations and responsibility assignment are copied into the body when deliverables such as the VP are written. The change description is copied as is into the 'project changes' cell of the VP scope table, and for other deliverables such as the FRA, URS and OQ it is sent to the AI as input for writing. Later changes to the project values do not change the body of deliverables already written or approved. Progress is calculated from the completion status of the selected activities, and RTM is excluded from the denominator.

The project's validation-target GAMP, GxP and software version are retrieved from the approved original content referenced by current_system_baseline_id. The latest system information and the validation baseline are displayed separately.

The review/approval progress of a closure request is stored in project_closure_request and workflow_instance. The project is changed to normal closure or forced closure only after final approval.

At project creation, dependency_set_version and dependency_snapshot are fixed together, and changes to the global activity_dependency are not automatically propagated to in-progress or closed projects. The condition definitions include per-status completion judgment, AND/OR combination, handling of unselected activities, and risk coverage judgment criteria. Project evaluation uses this copy, and it is not directly replaced after creation. A valid current_system_baseline_id is set before the first business submission or test execution, and the initial baseline registration and the setting of the current reference are processed in a single transaction.

[↑ Back to top](#top)

---

<a id="table-project_system_baseline"></a>
### 25. Project Validation Target Revision (`project_system_baseline`)

| Item | Definition |
|---|---|
| Description | Approved inventory revision adopted by the project as its validation target, and its change history |
| Primary Key | `baseline_id` |
| Main References (FK) | `project_id, system_revision_id, adopted_by` |
| GxP Criticality | Critical |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period. Approved original content and past link history are not deleted. |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 357 | Validation Baseline ID | `baseline_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Identifier of a single validation baseline adopted by the project | - |
| 358 | Project ID | `project_id` | `uuid` | N | Y | `validation_project.project_id` | Y | - | N | Y | N | Y | Project to which the validation baseline belongs | - |
| 359 | Inventory Approval History ID | `system_revision_id` | `uuid` | N | Y | `system_asset_revision.system_revision_id` | Y | - | N | Y | N | Y | Immutable original-content event with action_type=APPROVE | - |
| 360 | Baseline Number | `baseline_number` | `integer` | N | N | - | Y | - | N | N | N | Y | Increments from 1 per project; a new row is created on each change. | `1` |
| 361 | Adoption / Change Reason | `change_reason` | `text` | N | N | - | Y | - | N | N | N | Y | Reason for the initial target selection or for a change of approved revision. Cannot be blank | - |
| 362 | Is Current | `is_current` | `boolean` | N | N | - | Y | `TRUE` | N | N | N | Y | Whether this is the current project baseline. Past rows are changed to FALSE, and the link to the original content is retained. | - |
| 363 | Adopted At | `adopted_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Application time recorded by the server | - |
| 364 | Adopted By | `adopted_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | Processing user with permission to set the project target | - |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `uq_project_baseline_number` | UNIQUE | `project_id, baseline_number` | UNIQUE (project_id, baseline_number) |
| `uq_project_baseline_current` | UNIQUE | `project_id, is_current` | UNIQUE (project_id) WHERE is_current=TRUE |
| `ck_project_baseline_number` | CHECK | `baseline_number` | CHECK (baseline_number >= 1) |
| `ck_project_baseline_reason` | CHECK | `change_reason` | CHECK (length(trim(change_reason)) > 0) |
| `rule_project_baseline_asset` | Business validation | `project_id, system_revision_id` | The system_id of the approval event must be the same as the project's system_id. At adoption, verify that the system is in use and that the revision is the currently valid approved version. A past approval event from a previous baseline must not be adopted as the latest baseline merely because it exists. |

#### Business Rules

The adopted system_revision_id, sequence number, reason, processor and time are not overwritten. On change, the project is locked, the previous is_current is switched to FALSE, and then the new row and the current reference are saved in the same transaction. The baseline of a closed project is not changed.

A change of the target revision updates the re-review and re-approval status of affected activities and documents, while the baseline links of already approved records are retained. Past test executions and documents retrieve the software version, category and GxP applicability at that time through their own system_baseline_id.

[↑ Back to top](#top)

---

<a id="table-project_member"></a>
### 26. Project Member (`project_member`)

| Item | Definition |
|---|---|
| Description | Management of participating users and their roles per project |
| Primary Key | `project_member_id` |
| Main References (FK) | `project_id, user_id, role_id, created_by, updated_by` |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 365 | Project Member ID | `project_member_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Unique identifier of the project member role mapping. Duplicate (project_id, user_id, role_id) values are not allowed among rows where deleted_at IS NULL and member_status is ACTIVE. | `00000000-0000-0000-0000-000000000001` |
| 366 | Project ID | `project_id` | `uuid` | N | Y | `validation_project.project_id` | Y | - | N | Y | N | Y | ID of the Validation project to which the member belongs | `00000000-0000-0000-0000-000000000001` |
| 367 | User ID | `user_id` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | ID of the user participating in the project | `00000000-0000-0000-0000-000000000001` |
| 368 | Role ID | `role_id` | `uuid` | N | Y | `role.role_id` | Y | - | N | Y | N | Y | ID of the role the user performs within the project | `00000000-0000-0000-0000-000000000001` |
| 369 | Membership Status | `member_status` | `varchar(20)` | N | N | - | Y | `'ACTIVE'` | N | Y | N | Y | Project participation status. ACTIVE, INACTIVE, WITHDRAWN | `ACTIVE` |
| 370 | Joined At | `joined_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Time project participation started | `2026-09-01T10:00:00Z` |
| 371 | Left At | `left_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Time project participation ended. NULL if currently participating | `2026-09-02T10:00:00Z` |
| 372 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Project member information creation time (UTC) | `2026-09-01T10:00:00Z` |
| 373 | Created By ID | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | ID of the user who registered the project member information | `00000000-0000-0000-0000-000000000001` |
| 374 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Project member information last update time (UTC) | `2026-09-01T10:00:00Z` |
| 375 | Updated By ID | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | ID of the user who last updated the project member information | `00000000-0000-0000-0000-000000000001` |
| 376 | Deleted At | `deleted_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Soft-deletion time of the project member information | `2026-09-02T10:00:00Z` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `uq_project_member_1` | UNIQUE | `project_id, user_id, role_id, deleted_at, member_status` | UNIQUE (project_id, user_id, role_id) WHERE deleted_at IS NULL AND member_status='ACTIVE' |
| `ck_project_member_status` | CHECK | `member_status` | CHECK (member_status IN ('ACTIVE','INACTIVE','WITHDRAWN')) |

#### Business Rules

Manages participants and their roles per project. View/edit/disposal permissions on screens are managed separately in access_permission_grant.

[↑ Back to top](#top)

---

<a id="table-validation_activity"></a>
### 27. Validation Activity Master (`validation_activity`)

| Item | Definition |
|---|---|
| Description | Management of reference information for the VP, VA, QIA, URS, FDS_GROUP, FRA, DQ, IQ, OQ, PQ and VSR activities |
| Primary Key | `activity_id` |
| Main References (FK) | `created_by, updated_by` |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 377 | Activity ID | `activity_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Unique identifier of the validation activity | `00000000-0000-0000-0000-000000000001` |
| 378 | Activity Code | `activity_code` | `varchar(50)` | N | N | - | Y | - | Y | Y | N | Y | VP, VA, QIA, URS, FDS_GROUP, FRA, DQ, IQ, OQ, PQ, VSR. FDS_GROUP corresponds to the F&DS display name on the screen | `FDS_GROUP` |
| 379 | Activity Name | `activity_name` | `varchar(100)` | N | N | - | Y | - | N | Y | N | Y | Activity name for screen display | `Functional and Detailed Design Specification` |
| 380 | Activity Order | `display_order` | `integer` | N | N | - | Y | `1` | N | Y | N | Y | Default display order: VP→VA→QIA→URS→F&DS→FRA→DQ→IQ→OQ→PQ→VSR. Within F&DS, the DDS document follows the FDS document | `5` |
| 381 | In Use | `is_active` | `boolean` | N | N | - | Y | `TRUE` | N | Y | N | Y | Whether the activity master is in use | `TRUE` |
| 382 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Activity master creation time (UTC) | `2026-09-01T10:00:00Z` |
| 383 | Created By ID | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | User who registered the activity master | `00000000-0000-0000-0000-000000000001` |
| 384 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Activity master last update time (UTC) | `2026-09-01T10:00:00Z` |
| 385 | Updated By ID | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | User who last updated the activity master | `00000000-0000-0000-0000-000000000001` |
| 386 | Deleted At | `deleted_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Soft-deletion time of the activity master | `2026-09-02T10:00:00Z` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `ck_validation_activity_code` | CHECK | `activity_code` | CHECK (activity_code IN ('VP','VA','QIA','URS','FDS_GROUP','FRA','DQ','IQ','OQ','PQ','VSR')) |

#### Business Rules

RTM is a dashboard function for viewing the traceability relationships among requirements, design, risks and tests. The system inventory is managed as prerequisite baseline information for a project.

FDS and DDS are document types belonging to the single F&DS activity. The two types are not created redundantly as separate execution stages.

[↑ Back to top](#top)

---

<a id="table-project_activity"></a>
### 28. Project Activity (`project_activity`)

| Item | Definition |
|---|---|
| Description | Management of the activities to be performed per project, their activation and their progress status |
| Primary Key | `project_activity_id` |
| Main References (FK) | `project_id, activity_id, created_by, updated_by` |
| GxP Criticality | Critical |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 387 | Project Activity ID | `project_activity_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Unique identifier of the project activity. Duplicate (project_id, activity_id) values are not allowed among rows where deleted_at IS NULL. This applies regardless of whether the activity is selected for execution. | `00000000-0000-0000-0000-000000000001` |
| 388 | Project ID | `project_id` | `uuid` | N | Y | `validation_project.project_id` | Y | - | N | Y | N | Y | Validation project to which the activity belongs | `00000000-0000-0000-0000-000000000001` |
| 389 | Activity ID | `activity_id` | `uuid` | N | Y | `validation_activity.activity_id` | Y | - | N | Y | N | Y | Activity to be performed in the project | `00000000-0000-0000-0000-000000000001` |
| 390 | Selected for Execution | `is_selected` | `boolean` | N | N | - | Y | `FALSE` | N | N | N | Y | Whether this is an actual activity selected for execution in the project settings. No RTM selection row is created. | `TRUE` |
| 391 | Required Activity | `is_required` | `boolean` | N | N | - | Y | `FALSE` | N | N | N | Y | Whether the activity cannot be omitted in this project | `TRUE` |
| 392 | Activity Status | `activity_status` | `varchar(20)` | N | N | - | Y | `'LOCKED'` | N | Y | N | Y | Activity status. LOCKED, READY, IN_PROGRESS, COMPLETED, APPROVED, SKIPPED. Aggregated based on the current Revision and re-evaluated when a deliverable is changed or revised. COMPLETED/APPROVED are not set by a simple screen input value | `READY` |
| 393 | Activated At | `activated_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Time the activity became READY because its predecessor conditions were satisfied | `2026-09-01T10:00:00Z` |
| 394 | Started At | `started_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Time the activity execution started | `2026-09-01T11:00:00Z` |
| 395 | Completed At | `completed_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Time the activity execution was completed | `2026-09-02T15:00:00Z` |
| 396 | Approved At | `approved_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Time the final approval of the activity was completed | `2026-09-02T17:00:00Z` |
| 397 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Project activity creation time (UTC) | `2026-09-01T10:00:00Z` |
| 398 | Created By ID | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | User who registered the project activity | `00000000-0000-0000-0000-000000000001` |
| 399 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Project activity last update time (UTC) | `2026-09-01T10:00:00Z` |
| 400 | Updated By ID | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | User who last updated the project activity | `00000000-0000-0000-0000-000000000001` |
| 401 | Deleted At | `deleted_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Soft-deletion time of the project activity | `2026-09-02T10:00:00Z` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `uq_project_activity_1` | UNIQUE | `project_id, activity_id, deleted_at` | UNIQUE (project_id, activity_id) WHERE deleted_at IS NULL |
| `ck_project_activity_status` | CHECK | `activity_status` | CHECK (activity_status IN ('LOCKED','READY','IN_PROGRESS','COMPLETED','APPROVED','SKIPPED')) |

#### Business Rules

Progress, the number of completed activities and the normal closure conditions are based on the actual activities selected for execution. RTM's own approval and deliverables are not required. FDS/DDS progress is aggregated into the single F&DS activity.

[↑ Back to top](#top)

---

<a id="table-project_party"></a>
### 29. Project Performing Organization (`project_party`)

| Item | Definition |
|---|---|
| Description | User organizations, supplier organizations and CSV consultants of a project, and the responsibility each organization takes |
| Primary Key | `party_id` |
| Main References (FK) | `project_id, created_by, updated_by` |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period. Rows are not physically deleted; deletion is recorded with deleted_at |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 402 | Performing Organization ID | `party_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Unique identifier of this row | `00000000-0000-0000-0000-000000000001` |
| 403 | Project ID | `project_id` | `uuid` | N | Y | `validation_project.project_id` | Y | - | N | Y | N | Y | Project to which the performing organization belongs | `00000000-0000-0000-0000-000000000001` |
| 404 | Organization Type | `party_type` | `varchar(30)` | N | N | - | Y | - | N | Y | N | Y | USER_ORG=user organization, SUPPLIER=supplier organization, CSV_CONSULTANT=CSV consultant | `SUPPLIER` |
| 405 | Organization Name | `organization_name` | `varchar(200)` | N | N | - | Y | - | N | N | N | Y | Organization name including the site and department. Free text for display in documents; not linked to the organization table | `BioSync` |
| 406 | Responsibility | `responsibility` | `text` | N | N | - | N | - | N | N | N | Y | Responsibility this organization takes in the project | `System configuration and installation, training, technical support` |
| 407 | Display Order | `sort_order` | `integer` | N | N | - | Y | - | N | N | N | Y | Display order within the same organization type | `1` |
| 408 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Record creation time (UTC) | `2026-10-29T00:00:00Z` |
| 409 | Created By ID | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | User who registered the performing organization | `00000000-0000-0000-0000-000000000001` |
| 410 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Record last update time (UTC) | `2026-10-29T00:00:00Z` |
| 411 | Updated By ID | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | User who last updated the performing organization | `00000000-0000-0000-0000-000000000001` |
| 412 | Deleted At | `deleted_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Deletion time; NULL before deletion | `2026-10-30T00:00:00Z` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `ck_project_party_type` | CHECK | `party_type` | CHECK (party_type IN ('USER_ORG','SUPPLIER','CSV_CONSULTANT')) |
| `ck_project_party_sort_order` | CHECK | `sort_order` | CHECK (sort_order >= 1) |
| `uq_project_party_order` | UNIQUE | `project_id, party_type, sort_order, deleted_at` | UNIQUE (project_id, party_type, sort_order) WHERE deleted_at IS NULL |
| `rule_project_party_1` | Business validation | `project_id, party_type` | Each project must have at least 1 each of non-deleted user organizations (USER_ORG) and supplier organizations (SUPPLIER). A CSV consultant (CSV_CONSULTANT) is optional. |
| `rule_project_party_2` | Business validation | `deleted_at` | When an organization is deleted, the responsibility assignments (project_activity_assignment) that point to it are also marked deleted in the same transaction. |

#### Business Rules

Several organization names and responsibilities can be entered per type in step 3 (performing organizations) of project creation. This information is for display in deliverables such as the VP and is unrelated to access permissions and approval assignee designation. Because it is copied into the body when a deliverable is written, later edits do not change deliverables already written or approved.

[↑ Back to top](#top)

---

<a id="table-project_activity_assignment"></a>
### 30. Responsibility Assignment by Activity (`project_activity_assignment`)

| Item | Definition |
|---|---|
| Description | Performing organizations responsible for authoring, execution, support, review and approval per project activity |
| Primary Key | `activity_assignment_id` |
| Main References (FK) | `project_activity_id, party_id, created_by, updated_by` |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period. Rows are not physically deleted; deletion is recorded with deleted_at |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 413 | Assignment ID | `activity_assignment_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Unique identifier of this row | `00000000-0000-0000-0000-000000000001` |
| 414 | Project Activity ID | `project_activity_id` | `uuid` | N | Y | `project_activity.project_activity_id` | Y | - | N | Y | N | Y | Activity to which responsibilities are assigned | `00000000-0000-0000-0000-000000000001` |
| 415 | Responsibility Type | `responsibility_type` | `varchar(20)` | N | N | - | Y | - | N | Y | N | Y | AUTHOR=authoring, EXECUTE=execution, SUPPORT=support, REVIEW=review, APPROVE=approval | `REVIEW` |
| 416 | Performing Organization ID | `party_id` | `uuid` | N | Y | `project_party.party_id` | Y | - | N | Y | N | Y | Performing organization that takes this responsibility. Several organizations can be assigned to one activity and responsibility | `00000000-0000-0000-0000-000000000001` |
| 417 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Record creation time (UTC) | `2026-10-29T00:00:00Z` |
| 418 | Created By ID | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | User who registered the assignment | `00000000-0000-0000-0000-000000000001` |
| 419 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Record last update time (UTC) | `2026-10-29T00:00:00Z` |
| 420 | Updated By ID | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | User who last updated the assignment | `00000000-0000-0000-0000-000000000001` |
| 421 | Deleted At | `deleted_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Deletion time; NULL before deletion | `2026-10-30T00:00:00Z` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `ck_project_activity_assignment_type` | CHECK | `responsibility_type` | CHECK (responsibility_type IN ('AUTHOR','EXECUTE','SUPPORT','REVIEW','APPROVE')) |
| `uq_project_activity_assignment_1` | UNIQUE | `project_activity_id, responsibility_type, party_id, deleted_at` | UNIQUE (project_activity_id, responsibility_type, party_id) WHERE deleted_at IS NULL |
| `rule_project_activity_assignment_2` | Business validation | `project_activity_id, party_id` | The activity (project_activity) and the performing organization (project_party) must belong to the same project, and assignments are made only to non-deleted organizations and to activities selected for execution (is_selected=TRUE). |
| `rule_project_activity_assignment_3` | Business validation | - | Every cell of the assignment table is entered by the user; there is no system default. One row is created for each entered activity, responsibility and organization, and a cell without rows is unassigned. The assignment table shows only the activities selected for execution (is_selected=TRUE). |
| `rule_project_activity_assignment_4` | Business validation | `project_activity_id` | When an activity is deselected for execution (is_selected=FALSE) or deleted, its assignments are also marked deleted in the same transaction. |

#### Business Rules

Corresponds to the 'responsibility assignment for authoring, execution, support, review and approval per activity' table in step 3 of project creation. This information is for display in deliverables such as the VP and is unrelated to the actual approval assignee designation (workflow_step_assignee).

[↑ Back to top](#top)

---

<a id="table-activity_dependency"></a>
### 31. Activity Dependency Condition (`activity_dependency`)

| Item | Definition |
|---|---|
| Description | Management of predecessor activities, relationship types and judgment conditions for activating successor activities |
| Primary Key | `activity_dependency_id` |
| Main References (FK) | `successor_activity_id, predecessor_activity_id, created_by, updated_by` |
| GxP Criticality | Critical |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 422 | Activity Dependency Condition ID | `activity_dependency_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Unique identifier of the activity dependency condition | `00000000-0000-0000-0000-000000000001` |
| 423 | Condition Set Version | `dependency_set_version` | `varchar(50)` | N | N | - | Y | - | N | Y | N | Y | Version of the dependency condition set to which this condition belongs. All rows with the same version form one set, and rows of a version adopted by a project are not modified, deactivated or deleted. A change creates a full set of condition rows under a new version. validation_project.dependency_set_version points to this value | `DEPENDENCY-1` |
| 424 | Successor Activity ID | `successor_activity_id` | `uuid` | N | Y | `validation_activity.activity_id` | Y | - | N | Y | N | Y | Activity that is activated once the condition is satisfied | `00000000-0000-0000-0000-000000000001` |
| 425 | Predecessor Activity ID | `predecessor_activity_id` | `uuid` | N | Y | `validation_activity.activity_id` | N | - | N | Y | N | Y | Activity to check before the successor activity is activated. NULL is allowed for an all-activities condition. Required for a STATUS condition | `00000000-0000-0000-0000-000000000001` |
| 426 | Dependency Type | `dependency_type` | `varchar(20)` | N | N | - | Y | `'REQUIRED'` | N | Y | N | Y | Type of the predecessor/successor relationship. REQUIRED, RECOMMENDED | `REQUIRED` |
| 427 | Required Status | `required_status` | `varchar(20)` | N | N | - | N | - | N | Y | N | Y | Judgment criterion for a STATUS condition. CREATED means a valid current deliverable exists, COMPLETED means execution is completed, and APPROVED means final approval of the current deliverable. CREATED is not stored in project_activity.activity_status. Required only for STATUS conditions; detailed judgment follows the per-version judgment definitions (definitions) of dependency_set_version. | `APPROVED` |
| 428 | Condition Type | `condition_type` | `varchar(50)` | N | N | - | Y | `'STATUS'` | N | Y | N | Y | STATUS, ACTIVITY_SELECTED, TRACEABILITY_EXISTS, HIGH_RISK_COVERED, OPEN_DEVIATION_ZERO, ALL_SELECTED_APPROVED. Type used to judge the predecessor steps and completion conditions on the screen | `STATUS` |
| 429 | Condition Value | `condition_value` | `varchar(200)` | N | N | - | N | - | N | N | N | Y | Argument for condition judgment. For STATUS + CREATED, stores the name of an allowed target deliverable table (e.g. requirement). Arguments for other conditions are validated in the implementation of that condition, and left NULL if not needed. | - |
| 430 | Condition Description | `condition_description` | `text` | N | N | - | Y | - | N | N | N | Y | Description of the predecessor activities and approval status required to activate the activity | `URS approved` |
| 431 | Evaluation Order | `evaluation_order` | `integer` | N | N | - | Y | `1` | N | Y | N | Y | Evaluation order of the conditions for the same successor activity. The evaluation order does not change the AND/OR relationship between conditions | `1` |
| 432 | In Use | `is_active` | `boolean` | N | N | - | Y | `TRUE` | N | Y | N | Y | Whether the activation condition is in use | `TRUE` |
| 433 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Condition creation time (UTC) | `2026-09-01T10:00:00Z` |
| 434 | Created By ID | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | User who registered the condition | `00000000-0000-0000-0000-000000000001` |
| 435 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Condition last update time (UTC) | `2026-09-01T10:00:00Z` |
| 436 | Updated By ID | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | User who last updated the condition | `00000000-0000-0000-0000-000000000001` |
| 437 | Deleted At | `deleted_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Soft-deletion time of the condition | `2026-09-02T10:00:00Z` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `ck_activity_dependency_type` | CHECK | `dependency_type` | CHECK (dependency_type IN ('REQUIRED','RECOMMENDED')) |
| `ck_activity_dependency_required_status` | CHECK | `required_status` | CHECK (required_status IS NULL OR required_status IN ('CREATED','COMPLETED','APPROVED')) |
| `ck_activity_dependency_condition_type` | CHECK | `condition_type` | CHECK (condition_type IN ('STATUS','ACTIVITY_SELECTED','TRACEABILITY_EXISTS','HIGH_RISK_COVERED','OPEN_DEVIATION_ZERO','ALL_SELECTED_APPROVED')) |
| `ck_activity_dependency_status_condition` | CHECK | `condition_type, predecessor_activity_id, required_status` | CHECK ((condition_type='STATUS' AND predecessor_activity_id IS NOT NULL AND required_status IS NOT NULL) OR (condition_type<>'STATUS' AND required_status IS NULL)) |
| `ck_activity_dependency_not_self` | CHECK | `successor_activity_id, predecessor_activity_id` | CHECK (predecessor_activity_id IS NULL OR predecessor_activity_id <> successor_activity_id) |
| `uq_activity_dependency_condition` | UNIQUE | `dependency_set_version, successor_activity_id, predecessor_activity_id, condition_type, condition_value, is_active, deleted_at` | UNIQUE (dependency_set_version, successor_activity_id, COALESCE(predecessor_activity_id, '00000000-0000-0000-0000-000000000000'::uuid), condition_type, COALESCE(condition_value, '')) WHERE is_active=TRUE AND deleted_at IS NULL |
| `rule_activity_dependency_cycle` | Business validation | `successor_activity_id, predecessor_activity_id` | If the active conditions of the same dependency_set_version would create a predecessor/successor cycle, the save is rejected. |
| `rule_activity_dependency_version_lock` | Business validation | `dependency_set_version` | Rows of a version adopted as validation_project.dependency_set_version are not modified, deactivated or deleted. |

#### Business Rules

The all-activities-approved condition evaluates only the actual activities selected for execution. RTM is not registered as a predecessor or successor activity, or as an independent approval condition.

For STATUS conditions, predecessor_activity_id and required_status are required, and required_status is CREATED/COMPLETED/APPROVED. For other conditions, predecessor activity and status values that are not needed are left NULL. Cycles are not allowed in active predecessor/successor relationships.

This table is the global condition template applied to new projects. On change, a full set of condition rows is created and published under a new dependency_set_version, and rows of a version adopted by a project are not modified, deactivated or deleted. The judgment semantics per condition type (definitions) are fixed definitions identified by version name, and a different definition is never registered under the same version name (the same approach as the QIA and FRA judgment rule versions). At project creation, the full content of the selected version is copied to validation_project.dependency_snapshot, and subsequent modification, deactivation or deletion of conditions does not change the conditions of existing projects.

[↑ Back to top](#top)

---

<a id="table-project_closure_request"></a>
### 32. Project Closure Request (`project_closure_request`)

| Item | Definition |
|---|---|
| Description | Normal/forced closure reasons and the review/approval progress of each request |
| Primary Key | `closure_request_id` |
| Main References (FK) | `project_id, requested_by, workflow_instance_id, created_by, updated_by` |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 438 | Closure Request ID | `closure_request_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Unique identifier of this row | `00000000-0000-0000-0000-000000000001` |
| 439 | Project ID | `project_id` | `uuid` | N | Y | `validation_project.project_id` | Y | - | N | Y | N | Y | References validation_project.project_id | `00000000-0000-0000-0000-000000000001` |
| 440 | Request Sequence | `request_version` | `integer` | N | N | - | Y | - | N | N | N | Y | Distinguishes closure re-requests for the same project | `1` |
| 441 | Closure Type | `closure_type` | `varchar(20)` | N | N | - | Y | - | N | N | N | Y | NORMAL=normal closure, FORCED=forced closure | `NORMAL` |
| 442 | Request Status | `status` | `varchar(20)` | N | N | - | Y | `'DRAFT'` | N | N | N | Y | DRAFT=being drafted, REVIEW=under review, APPROVAL=under approval, APPROVED=completed, REJECTED=rejected, CANCELLED=cancelled | `REVIEW` |
| 443 | Closure Reason | `reason` | `text` | N | N | - | N | - | N | N | N | Y | Required for a forced closure | - |
| 444 | Progress at Request | `progress_snapshot` | `numeric(5,2)` | N | N | - | Y | - | N | N | N | Y | Progress at the time of the request, as shown on the closure confirmation screen. Excludes RTM | `100.00` |
| 445 | Requester ID | `requested_by` | `uuid` | N | Y | `app_user.user_id` | N | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |
| 446 | Requested At | `requested_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Request time value | `2026-09-01T00:00:00Z` |
| 447 | Closure Approval Workflow ID | `workflow_instance_id` | `uuid` | N | Y | `workflow_instance.workflow_instance_id` | N | - | N | Y | N | Y | References workflow_instance.workflow_instance_id | `00000000-0000-0000-0000-000000000001` |
| 448 | Closure Processed At | `completed_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Closure processing time value | `2026-09-01T00:00:00Z` |
| 449 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Creation time value | `2026-09-01T00:00:00Z` |
| 450 | Created By | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |
| 451 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Update time value | `2026-09-01T00:00:00Z` |
| 452 | Updated By | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `uq_project_closure_request_1` | UNIQUE | `project_id, request_version` | UNIQUE (project_id, request_version) |
| `ck_project_closure_request_2` | CHECK | `request_version` | CHECK (request_version >= 1) |
| `ck_project_closure_request_3` | CHECK | `progress_snapshot` | CHECK (progress_snapshot BETWEEN 0 AND 100) |
| `rule_project_closure_request_4` | Business validation | `closure_type` | If closure_type='FORCED', reason cannot be empty. |
| `rule_project_closure_request_5` | Business validation | - | There can be at most one closure request in DRAFT/REVIEW/APPROVAL status for the same project. |
| `uq_project_closure_active` | UNIQUE | `project_id` | UNIQUE (project_id) WHERE status IN ('DRAFT','REVIEW','APPROVAL') |
| `ck_project_closure_request_status` | CHECK | `status` | CHECK (status IN ('DRAFT','REVIEW','APPROVAL','APPROVED','REJECTED','CANCELLED')) |
| `ck_project_closure_request_type` | CHECK | `closure_type` | CHECK (closure_type IN ('NORMAL','FORCED')) |

#### Business Rules

Normal closure checks the completion and approval status of the selected activities and the required deliverables. Independent RTM approval and RTM deliverables are excluded from the closure conditions.

Signers are linked through the electronic signature and approval workflow processing history. The target of the workflow_instance is project_closure_request/closure_request_id/CLOSE-{request_version}, and the project must match. After final approval, validation_project.status and the closure summary are updated together, and under review/under approval is not treated as a project closed status.

[↑ Back to top](#top)

---

## VP

<a id="table-vp_plan"></a>
### 33. Validation Plan (`vp_plan`)

| Item | Definition |
|---|---|
| Description | Editing of VP sections and body, and management of business-approval revisions. |
| Primary Key | `vp_id` |
| Main References (FK) | `project_id, workflow_instance_id, created_by, updated_by, disposal_workflow_id` |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 453 | VP Revision ID | `vp_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Unique identifier of this row | `00000000-0000-0000-0000-000000000001` |
| 454 | Cross-revision Logical ID | `vp_key` | `uuid` | N | N | - | Y | `gen_random_uuid()` | N | Y | N | Y | Identifier retained across revisions. Distinct from the revision row PK | `00000000-0000-0000-0000-000000000001` |
| 455 | Project ID | `project_id` | `uuid` | N | Y | `validation_project.project_id` | Y | - | N | Y | N | Y | References validation_project.project_id | `00000000-0000-0000-0000-000000000001` |
| 456 | Plan Title | `title` | `varchar(255)` | N | N | - | Y | - | N | N | N | Y | Display title of the project validation plan | `System Validation Plan` |
| 457 | Display Version | `version` | `varchar(20)` | N | N | - | Y | `'ver1'` | N | N | N | Y | Version shown on screen for this revision | `ver1` |
| 458 | Revision Number | `revision_number` | `integer` | N | N | - | Y | `1` | N | N | N | Y | Increments from 1 per logical key | `1` |
| 459 | Revision Reason | `revision_reason` | `text` | N | N | - | N | - | N | N | N | Y | Reason for change entered when revising. Required when revision_number ≥ 2 | `Requirement change` |
| 460 | Is Current Revision | `is_current_version` | `boolean` | N | N | - | Y | `TRUE` | N | Y | N | Y | Current revision of the same logical key. Distinct from whether it is the latest approved version | `TRUE` |
| 461 | Approval Status | `status` | `varchar(20)` | N | N | - | Y | `'DRAFT'` | N | N | N | Y | DRAFT (being drafted) / REVIEW (under review) / APPROVAL (under approval) / APPROVED (approved) / REJECTED (rejected) / CANCELLED (cancelled). REJECTED and CANCELLED are terminal states of this revision; any later change is handled as a new revision | `DRAFT` |
| 462 | Approval Workflow ID | `workflow_instance_id` | `uuid` | N | Y | `workflow_instance.workflow_instance_id` | N | - | N | Y | N | Y | Business approval workflow of this revision. Reviewers, approvers and signatures are looked up from the linked workflow / processing history | `00000000-0000-0000-0000-000000000001` |
| 463 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Created At | `2026-09-01T00:00:00Z` |
| 464 | Created By | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |
| 465 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Updated At | `2026-09-01T00:00:00Z` |
| 466 | Updated By | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |
| 467 | Lifecycle Status | `lifecycle_status` | `varchar(20)` | N | N | - | Y | `'ACTIVE'` | N | N | N | Y | ACTIVE / DISPOSED. Separate from the approval status | `ACTIVE` |
| 468 | Disposed At | `disposed_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Time the disposal approval was completed | `2026-09-01T00:00:00Z` |
| 469 | Disposal Reason | `disposal_reason` | `text` | N | N | - | N | - | N | N | N | Y | Disposal Reason | - |
| 470 | Disposal Approval Workflow ID | `disposal_workflow_id` | `uuid` | N | Y | `workflow_instance.workflow_instance_id` | N | - | N | Y | N | Y | References workflow_instance.workflow_instance_id | `00000000-0000-0000-0000-000000000001` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `uq_vp_plan_1` | UNIQUE | `vp_key, revision_number` | UNIQUE (vp_key, revision_number) |
| `ck_vp_plan_1_2` | CHECK | `revision_number` | CHECK (revision_number >= 1) |
| `uq_vp_plan_2` | UNIQUE | `vp_key, is_current_version` | UNIQUE (vp_key) WHERE is_current_version = TRUE |
| `ck_vp_plan_3` | CHECK | `status` | CHECK (status IN ('DRAFT','REVIEW','APPROVAL','APPROVED','REJECTED','CANCELLED')) |
| `ck_vp_plan_4` | CHECK | `lifecycle_status` | CHECK (lifecycle_status IN ('ACTIVE','DISPOSED')) |
| `ck_vp_plan_disposal` | CHECK | `lifecycle_status, disposed_at, disposal_reason, disposal_workflow_id` | CHECK (lifecycle_status <> 'DISPOSED' OR (disposed_at IS NOT NULL AND disposal_reason IS NOT NULL AND length(trim(disposal_reason)) > 0 AND disposal_workflow_id IS NOT NULL)) |
| `rule_vp_plan_5` | Business validation | `workflow_instance_id` | There is one VP logical key per project, which can have multiple revisions. APPROVED requires workflow_instance_id. |
| `ck_vp_plan_revision_reason` | CHECK | `revision_number, revision_reason` | CHECK (revision_number = 1 OR (revision_reason IS NOT NULL AND length(trim(revision_reason)) > 0)) |

#### Business Rules

Each row is a specific revision. The approved row as it stood before modification is preserved; a revision is made by issuing a new PK while keeping the logical key. is_current_version indicates whether the row is the current revision, which differs from whether it is the latest approved version. Referencing FKs and electronic signatures point to the exact revision row PK and version.

Section additions, deletions, ordering, inclusion flags and body are stored in vp_section. The VP document itself is vp_plan and vp_section, and no separate deliverable document (deliverable_document) is created for it. A VP PDF is linked through report_generation.vp_id.

All revisions of the same vp_key belong to the same project. Revision creation and switching of the current revision are processed in the same transaction with the project and the logical item locked.

[↑ Back to top](#top)

---

<a id="table-vp_section"></a>
### 34. Validation Plan Section (`vp_section`)

| Item | Definition |
|---|---|
| Description | Section title, content, display order and inclusion flag per VP revision. |
| Primary Key | `vp_section_id` |
| Main References (FK) | `vp_id, created_by, updated_by` |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 471 | Section ID | `vp_section_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Unique identifier of this row | `00000000-0000-0000-0000-000000000001` |
| 472 | VP Revision ID | `vp_id` | `uuid` | N | Y | `vp_plan.vp_id` | Y | - | N | Y | N | Y | References vp_plan.vp_id | `00000000-0000-0000-0000-000000000001` |
| 473 | Section Logical Key | `section_key` | `varchar(100)` | N | N | - | Y | - | N | N | N | Y | Section identification key retained across revisions | `purpose` |
| 474 | Section Title | `title` | `varchar(255)` | N | N | - | Y | - | N | N | N | Y | Section Title | `Purpose` |
| 475 | Section Content | `content` | `text` | N | N | - | Y | - | N | N | N | Y | Section Content | `Validation purpose of this plan` |
| 476 | Translated Title | `translated_title` | `varchar(255)` | N | N | - | N | - | N | N | N | Y | English translation of the section title. Shown below the original in 'View English version'; NULL before translation | `Purpose` |
| 477 | Translated Content | `translated_content` | `text` | N | N | - | N | - | N | N | N | Y | English translation of the section content. Filled by direct input or by applying an AI translation; re-applying overwrites the previous translation. The original (title, content) is not changed. The translation fields (translated_title, translated_content) are signed together with the original as one VP document, so they are included in the signed payload (signed_payload); after approval, a translation is corrected in a new revision and approved again, like the original | `Validation purpose of this plan` |
| 478 | Display Order | `sort_order` | `integer` | N | N | - | Y | - | N | N | N | Y | Display Order | `1` |
| 479 | Included in Deliverable | `is_enabled` | `boolean` | N | N | - | Y | `TRUE` | N | N | N | Y | Included in Deliverable | `TRUE` |
| 480 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Created At | `2026-09-01T00:00:00Z` |
| 481 | Created By | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |
| 482 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Updated At | `2026-09-01T00:00:00Z` |
| 483 | Updated By | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `uq_vp_section_1` | UNIQUE | `vp_id, section_key` | UNIQUE (vp_id, section_key) |
| `uq_vp_section_1_2` | UNIQUE | `vp_id, sort_order` | UNIQUE (vp_id, sort_order) |
| `ck_vp_section_1_3` | CHECK | `sort_order` | CHECK (sort_order >= 1) |

#### Business Rules

After submission (REVIEW), the child sections of a VP are not modified directly; if a change is needed, they are copied to a new VP revision and edited there. Content the user saves after AI draft generation is also recorded in content, and the applied AI result item points to this row with ai_result_item.target_entity_type=VP_SECTION.

Adding a section creates a new section row immediately, without an input popup. The title starts as '새 목차' (New section) and the content as an empty string (''); the server generates section_key, and sort_order is the value after the current last order. The translation fields (translated_title, translated_content) are managed in the same way as deliverable sections (deliverable_section) and are not modified after submission (REVIEW).

[↑ Back to top](#top)

---

## QIA

<a id="table-qia_assessment"></a>
### 35. Quality Impact Assessment Header (`qia_assessment`)

| Item | Definition |
|---|---|
| Description | Assessment header that manages the per-project QIA module list and the answers to the common Part 11 questions. |
| Primary Key | `qia_id` |
| Main References (FK) | `project_id, created_by, updated_by` |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 484 | QIA ID | `qia_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Unique identifier of the QIA assessment | `00000000-0000-0000-0000-000000000001` |
| 485 | Project ID | `project_id` | `uuid` | N | Y | `validation_project.project_id` | Y | - | Y | Y | N | Y | References validation_project.project_id | `00000000-0000-0000-0000-000000000001` |
| 486 | Part 11 Q1 Electronic Records Replace Paper Records | `p11_q1` | `varchar(3)` | N | N | - | N | - | N | N | N | Y | Do electronic records replace paper records? Answer Yes / No. NULL while unanswered during authoring; required when the QIA document is submitted | `No` |
| 487 | Part 11 Q2 Electronic Signatures Used | `p11_q2` | `varchar(3)` | N | N | - | N | - | N | N | N | Y | Are electronic signatures used? Answer Yes / No. NULL while unanswered during authoring; required when the QIA document is submitted | `No` |
| 488 | Part 11 Q3 Record History Is Regulatory Evidence | `p11_q3` | `varchar(3)` | N | N | - | N | - | N | N | N | Y | Is the record creation/change history regulatory evidence? Answer Yes / No. NULL while unanswered during authoring; required when the QIA document is submitted | `No` |
| 489 | Part 11 Q4 Access Control / User Identification Required | `p11_q4` | `varchar(3)` | N | N | - | N | - | N | N | N | Y | Are access control and user identification required? Answer Yes / No. NULL while unanswered during authoring; required when the QIA document is submitted | `No` |
| 490 | Part 11 Q5 Long-term Retention / Retrieval Required | `p11_q5` | `varchar(3)` | N | N | - | N | - | N | N | N | Y | Is long-term retention and retrieval of records required? Answer Yes / No. NULL while unanswered during authoring; required when the QIA document is submitted | `No` |
| 491 | Part 11 Q6 Electronic Record Transfer Between Systems | `p11_q6` | `varchar(3)` | N | N | - | N | - | N | N | N | Y | Are electronic records transferred between systems? Answer Yes / No. NULL while unanswered during authoring; required when the QIA document is submitted | `No` |
| 492 | Part11 Assessment Conclusion | `part11_result` | `text` | N | N | - | N | - | N | N | N | N | Display value calculated automatically from the 6 answers. NULL (not evaluated) if any question is unanswered; when all are answered, applicable if at least one is Yes and not applicable if all are No. Not entered directly | `Part 11 not applicable` |
| 493 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Record creation time (UTC) | `2026-08-26T00:00:00Z` |
| 494 | Question Set Version | `question_set_version` | `varchar(50)` | N | N | - | Y | `'UI-P11-1'` | N | N | N | Y | Version that fixes the wording and order of the 6 questions | `UI-P11-1` |
| 495 | Judgment Rule Version | `rule_version` | `varchar(50)` | N | N | - | Y | `'UI-P11-1'` | N | N | N | Y | Version of the rule that judges "applicable" if one or more of the answers are Yes | `UI-P11-1` |
| 496 | Created By | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |
| 497 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Updated At | `2026-09-01T00:00:00Z` |
| 498 | Updated By | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |
| 499 | Applied Questions Original Content | `question_set_snapshot` | `jsonb` | N | N | - | Y | - | N | N | N | Y | {version,questions:[{question_id,field_name,text,sort_order,answer_options}]}. Stores all questions, wording, order and answer options of the selected version. | - |
| 500 | Applied Judgment Rule Original Content | `rule_snapshot` | `jsonb` | N | N | - | Y | - | N | N | N | Y | {version,input_fields,normalization,expression,result_mapping}. Full definition including the logical expression, answer interpretation and judgment value mapping | - |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `uq_qia_assessment_1` | UNIQUE | `project_id` | UNIQUE (project_id) |
| `rule_qia_assessment_2` | Business validation | `part11_result` | part11_result is a cache recalculated in the same transaction as the answers; modifying it independently is prohibited. It is NULL (not evaluated) if any question is unanswered. |
| `ck_qia_assessment_3` | CHECK | `p11_q1, p11_q2, p11_q3, p11_q4, p11_q5, p11_q6` | CHECK ((p11_q1 IS NULL OR p11_q1 IN ('Yes','No')) AND (p11_q2 IS NULL OR p11_q2 IN ('Yes','No')) AND (p11_q3 IS NULL OR p11_q3 IN ('Yes','No')) AND (p11_q4 IS NULL OR p11_q4 IN ('Yes','No')) AND (p11_q5 IS NULL OR p11_q5 IN ('Yes','No')) AND (p11_q6 IS NULL OR p11_q6 IN ('Yes','No'))) |
| `rule_qia_assessment_4` | Business validation | `p11_q1, p11_q2, p11_q3, p11_q4, p11_q5, p11_q6` | When the QIA document (deliverable_revision) is submitted, p11_q1~p11_q6 must be answered, every module included in the document must have at least 1 process, and q1_val~q10_val of every process must be answered. Submission is refused if any question is unanswered. |

#### Business Rules

The Part 11 questions are answered in common for the QIA, not per module. When the QIA document is submitted, the question version, answers, rule version and result are fixed in the source/table snapshot of deliverable_revision. Changing the current answers does not alter previously approved documents.

The approval status and version of the document are managed in deliverable_document and deliverable_revision. The GxP judgment of each module is looked up from its child processes.

When an assessment is created, the question and rule definitions for the version are copied, and the server validates that their version values match question_set_version and rule_version. A different definition is not registered under the same version name. A new global version is not automatically applied to existing assessments. Calculations use the stored definitions; a bare function name or version string alone does not replace the original content.

Even if the common Part 11 answers or the applied definitions change, the evaluation_definition_snapshot of documents already submitted or approved is not changed. When the QIA document is submitted, the full questions, rules, answers and judgments of the common assessment and of all included processes are fixed together in evaluation_definition_snapshot.

[↑ Back to top](#top)

---

<a id="table-qia_module_item"></a>
### 36. QIA Module Detailed Assessment (`qia_module_item`)

| Item | Definition |
|---|---|
| Description | QIA module name and description, and per-module approval, disposal and revision management. |
| Primary Key | `qia_module_item_id` |
| Main References (FK) | `qia_id, workflow_instance_id, created_by, updated_by, disposal_workflow_id` |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 501 | QIA Module Item ID | `qia_module_item_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Unique identifier of the QIA module assessment item | `00000000-0000-0000-0000-000000000001` |
| 502 | Cross-revision Logical ID | `module_key` | `uuid` | N | N | - | Y | `gen_random_uuid()` | N | Y | N | Y | Identifier retained across revisions. Distinct from the revision row PK | `00000000-0000-0000-0000-000000000001` |
| 503 | QIA ID | `qia_id` | `uuid` | N | Y | `qia_assessment.qia_id` | Y | - | N | Y | N | Y | Identifier of the parent QIA assessment | `00000000-0000-0000-0000-000000000001` |
| 504 | Module Code | `module_code` | `varchar(20)` | N | N | - | N | - | N | Y | N | Y | Optional internal module code. Distinct from the on-screen approval number item_number | `MOD-001` |
| 505 | Module Name | `module_name` | `varchar(100)` | N | N | - | Y | - | N | Y | N | Y | Parent module name | `Quality Management` |
| 506 | Module Description | `module_description` | `text` | N | N | - | N | - | N | N | N | Y | Description of the scope and purpose of the module | `Overall assessment related to quality management` |
| 507 | Assessment Result | `result_type` | `varchar(20)` | N | N | - | N | - | N | N | N | N | Aggregation cache of the process judgments. NULL (not evaluated) if there are no processes or any process has an unanswered question; otherwise GXP if at least one process is GXP, else NON_GXP. Not edited directly | `GXP` |
| 508 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Record creation time (UTC) | `2026-08-26T10:00:00Z` |
| 509 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Record last update time (UTC) | `2026-08-26T10:00:00Z` |
| 510 | Module Display Order | `sort_order` | `integer` | N | N | - | Y | `1` | N | N | N | Y | Module Display Order | `1` |
| 511 | Display Version | `version` | `varchar(20)` | N | N | - | Y | `'ver1'` | N | N | N | Y | Version shown on screen for this revision | `ver1` |
| 512 | Revision Number | `revision_number` | `integer` | N | N | - | Y | `1` | N | N | N | Y | Increments from 1 per logical key | `1` |
| 513 | Revision Reason | `revision_reason` | `text` | N | N | - | N | - | N | N | N | Y | Reason for change entered when revising. Required when revision_number ≥ 2 | `Requirement change` |
| 514 | Is Current Revision | `is_current_version` | `boolean` | N | N | - | Y | `TRUE` | N | Y | N | Y | Current revision of the same logical key. Distinct from whether it is the latest approved version | `TRUE` |
| 515 | Approval Status | `status` | `varchar(20)` | N | N | - | Y | `'DRAFT'` | N | N | N | Y | DRAFT (being drafted) / REVIEW (under review) / APPROVAL (under approval) / APPROVED (approved) / REJECTED (rejected) / CANCELLED (cancelled). REJECTED and CANCELLED are terminal states of this revision; any later change is handled as a new revision | `DRAFT` |
| 516 | Approval Workflow ID | `workflow_instance_id` | `uuid` | N | Y | `workflow_instance.workflow_instance_id` | N | - | N | Y | N | Y | Business approval workflow of this revision. Reviewers, approvers and signatures are looked up from the linked workflow / processing history | `00000000-0000-0000-0000-000000000001` |
| 517 | Item Approval Number | `item_number` | `varchar(50)` | N | N | - | N | - | N | N | N | Y | Assigned at first approval. NULL for drafts; the same number is kept across revisions | `QIA-001` |
| 518 | Created By | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |
| 519 | Updated By | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |
| 520 | Lifecycle Status | `lifecycle_status` | `varchar(20)` | N | N | - | Y | `'ACTIVE'` | N | N | N | Y | ACTIVE / DISPOSED. Separate from the approval status | `ACTIVE` |
| 521 | Disposed At | `disposed_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Time the disposal approval was completed | `2026-09-01T00:00:00Z` |
| 522 | Disposal Reason | `disposal_reason` | `text` | N | N | - | N | - | N | N | N | Y | Disposal Reason | - |
| 523 | Disposal Approval Workflow ID | `disposal_workflow_id` | `uuid` | N | Y | `workflow_instance.workflow_instance_id` | N | - | N | Y | N | Y | References workflow_instance.workflow_instance_id | `00000000-0000-0000-0000-000000000001` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `rule_qia_module_item_1` | Business validation | `workflow_instance_id` | APPROVED requires item_number and workflow_instance_id. The same approval number is not assigned to different logical keys within the same project. |
| `uq_qia_module_item_2` | UNIQUE | `module_key, revision_number` | UNIQUE (module_key, revision_number) |
| `ck_qia_module_item_2_2` | CHECK | `revision_number` | CHECK (revision_number >= 1) |
| `uq_qia_module_item_3` | UNIQUE | `module_key, is_current_version` | UNIQUE (module_key) WHERE is_current_version = TRUE |
| `ck_qia_module_item_4` | CHECK | `status` | CHECK (status IN ('DRAFT','REVIEW','APPROVAL','APPROVED','REJECTED','CANCELLED')) |
| `ck_qia_module_item_5` | CHECK | `lifecycle_status` | CHECK (lifecycle_status IN ('ACTIVE','DISPOSED')) |
| `ck_qia_module_item_disposal` | CHECK | `lifecycle_status, disposed_at, disposal_reason, disposal_workflow_id` | CHECK (lifecycle_status <> 'DISPOSED' OR (disposed_at IS NOT NULL AND disposal_reason IS NOT NULL AND length(trim(disposal_reason)) > 0 AND disposal_workflow_id IS NOT NULL)) |
| `ck_qia_module_item_6` | CHECK | `sort_order` | CHECK (sort_order >= 1) |
| `rule_qia_module_item_6` | Business validation | - | Because a module can be registered first and processes added later, a draft with 0 child processes is allowed. Submission conditions follow rule_qia_module_item_7. |
| `rule_qia_module_item_7` | Business validation | `status` | When a module revision is submitted (REVIEW), it must have at least 1 child process and q1_val~q10_val of every process must be answered. Submission is refused if any question is unanswered. |
| `ck_qia_module_item_result_type` | CHECK | `result_type` | CHECK (result_type IS NULL OR result_type IN ('GXP','NON_GXP')) |
| `ck_qia_module_item_revision_reason` | CHECK | `revision_number, revision_reason` | CHECK (revision_number = 1 OR (revision_reason IS NOT NULL AND length(trim(revision_reason)) > 0)) |

#### Business Rules

Each row is a specific revision. The approved row as it stood before modification is preserved; a revision is made by issuing a new PK while keeping the logical key. is_current_version indicates whether the row is the current revision, which differs from whether it is the latest approved version. Referencing FKs and electronic signatures point to the exact revision row PK and version.

A module with no processes is not judged (result_type NULL, not evaluated) and cannot be submitted. This ensures that an unassessed module is not approved as NON_GXP.

Modules and processes have a 1:N relationship; process names and the answers to the 10 questions are stored in qia_process. On revision, the processes are also duplicated under the new module revision, and the original process content and answers of an approved module are immutable.

All revisions of the same module_key belong to the same project. The item number item_number, once first assigned, is kept in subsequent revisions. NULL is allowed for unapproved drafts of items whose number is assigned on approval. The number is not reused for a different logical key in the same project and same table, and is not reassigned to another item even after disposal. Number issuance and revision creation are serialized with a concurrency lock on the project and the logical item, and the duplication, project-membership and number-retention conditions are validated in the same transaction.

[↑ Back to top](#top)

---

<a id="table-qia_process"></a>
### 37. QIA Process Assessment (`qia_process`)

| Item | Definition |
|---|---|
| Description | Process name and description under a module revision, and the answers to the 10 GxP questions. |
| Primary Key | `qia_process_id` |
| Main References (FK) | `qia_module_item_id, created_by, updated_by` |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 524 | Process ID | `qia_process_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Unique identifier of this row | `00000000-0000-0000-0000-000000000001` |
| 525 | Module Revision ID | `qia_module_item_id` | `uuid` | N | Y | `qia_module_item.qia_module_item_id` | Y | - | N | Y | N | Y | References qia_module_item.qia_module_item_id | `00000000-0000-0000-0000-000000000001` |
| 526 | Process Logical ID | `process_key` | `uuid` | N | N | - | Y | `gen_random_uuid()` | N | N | N | Y | Process identifier retained across module revisions | `00000000-0000-0000-0000-000000000001` |
| 527 | Internal Process Code | `process_code` | `varchar(50)` | N | N | - | N | - | N | N | N | Y | Internal Process Code | - |
| 528 | Process Name | `process_name` | `varchar(100)` | N | N | - | Y | - | N | N | N | Y | Process Name | `Test result entry` |
| 529 | Process Description | `process_description` | `text` | N | N | - | N | - | N | N | N | Y | Process Description | - |
| 530 | Display Order | `sort_order` | `integer` | N | N | - | Y | `1` | N | N | N | Y | Display Order | `1` |
| 531 | Question Set Version | `question_set_version` | `varchar(50)` | N | N | - | Y | `'UI-GXP-1'` | N | N | N | Y | Question Set Version | `UI-GXP-1` |
| 532 | Judgment Rule Version | `rule_version` | `varchar(50)` | N | N | - | Y | `'UI-GXP-1'` | N | N | N | Y | Judgment Rule Version | `UI-GXP-1` |
| 533 | GxP Q1 | `q1_val` | `varchar(5)` | N | N | - | N | - | N | N | N | Y | Does it directly affect product quality, patient safety or data integrity? Answer O / X. NULL while unanswered during authoring; required when the module is submitted | `X` |
| 534 | GxP Q2 | `q2_val` | `varchar(5)` | N | N | - | N | - | N | N | N | Y | Does it create or process data used for GxP decision-making? Answer O / X. NULL while unanswered during authoring; required when the module is submitted | `X` |
| 535 | GxP Q3 | `q3_val` | `varchar(5)` | N | N | - | N | - | N | N | N | Y | Does it support batch release or quality approval procedures? Answer O / X. NULL while unanswered during authoring; required when the module is submitted | `X` |
| 536 | GxP Q4 | `q4_val` | `varchar(5)` | N | N | - | N | - | N | N | N | Y | Is it used for regulatory submissions or as inspection evidence? Answer O / X. NULL while unanswered during authoring; required when the module is submitted | `X` |
| 537 | GxP Q5 | `q5_val` | `varchar(5)` | N | N | - | N | - | N | N | N | Y | Does it create, modify or retain electronic records? Answer O / X. NULL while unanswered during authoring; required when the module is submitted | `X` |
| 538 | GxP Q6 | `q6_val` | `varchar(5)` | N | N | - | N | - | N | N | N | Y | Does it control critical parameters of equipment or processes? Answer O / X. NULL while unanswered during authoring; required when the module is submitted | `X` |
| 539 | GxP Q7 | `q7_val` | `varchar(5)` | N | N | - | N | - | N | N | N | Y | Does it support deviation, CAPA or change control processes? Answer O / X. NULL while unanswered during authoring; required when the module is submitted | `X` |
| 540 | GxP Q8 | `q8_val` | `varchar(5)` | N | N | - | N | - | N | N | N | Y | Do user permissions control access to quality-related functions? Answer O / X. NULL while unanswered during authoring; required when the module is submitted | `X` |
| 541 | GxP Q9 | `q9_val` | `varchar(5)` | N | N | - | N | - | N | N | N | Y | Does it exchange critical data with external GxP systems? Answer O / X. NULL while unanswered during authoring; required when the module is submitted | `X` |
| 542 | GxP Q10 | `q10_val` | `varchar(5)` | N | N | - | N | - | N | N | N | Y | Does a backup/restore failure affect GxP records? Answer O / X. NULL while unanswered during authoring; required when the module is submitted | `X` |
| 543 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Created At | `2026-09-01T00:00:00Z` |
| 544 | Created By | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |
| 545 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Updated At | `2026-09-01T00:00:00Z` |
| 546 | Updated By | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |
| 547 | Applied Questions Original Content | `question_set_snapshot` | `jsonb` | N | N | - | Y | - | N | N | N | Y | {version,questions:[{question_id,field_name,text,sort_order,answer_options}]}. Stores all questions, wording, order and answer options of the selected version. | - |
| 548 | Applied Judgment Rule Original Content | `rule_snapshot` | `jsonb` | N | N | - | Y | - | N | N | N | Y | {version,input_fields,normalization,expression,result_mapping}. Full definition including the logical expression, answer interpretation and judgment value mapping | - |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `uq_qia_process_1` | UNIQUE | `qia_module_item_id, process_key` | UNIQUE (qia_module_item_id, process_key) |
| `uq_qia_process_1_2` | UNIQUE | `qia_module_item_id, sort_order` | UNIQUE (qia_module_item_id, sort_order) |
| `ck_qia_process_1_3` | CHECK | `sort_order` | CHECK (sort_order >= 1) |
| `rule_qia_process_2` | Business validation | `q1_val` | q1_val~q10_val allow NULL (unanswered) during authoring and must all be answered when the module is submitted (rule_qia_module_item_7). |
| `ck_qia_process_3` | CHECK | `q1_val, q2_val, q3_val, q4_val, q5_val, q6_val, q7_val, q8_val, q9_val, q10_val` | CHECK ((q1_val IS NULL OR q1_val IN ('O','X')) AND (q2_val IS NULL OR q2_val IN ('O','X')) AND (q3_val IS NULL OR q3_val IN ('O','X')) AND (q4_val IS NULL OR q4_val IN ('O','X')) AND (q5_val IS NULL OR q5_val IN ('O','X')) AND (q6_val IS NULL OR q6_val IN ('O','X')) AND (q7_val IS NULL OR q7_val IN ('O','X')) AND (q8_val IS NULL OR q8_val IN ('O','X')) AND (q9_val IS NULL OR q9_val IN ('O','X')) AND (q10_val IS NULL OR q10_val IN ('O','X'))) |

#### Business Rules

GxP judgment rule: GXP if Q1=O and at least one of Q2~Q10 is O; otherwise NON_GXP. The judgment is calculated from the answers at query time. If any question is unanswered (NULL), no judgment is made and the result is left as not evaluated (NULL).

After submission (REVIEW), the question version and answers belonging to the module are not overwritten directly. An automatic AI evaluation (ai_generation_job.job_type=EVALUATION) stores the proposed answer and judgment score per question in ai_result_item (QIA_ANSWER), and they are reflected in q1_val~q10_val when the user reviews and applies them. AI evaluation results are also applied only to a module being authored.

When an assessment is created, the question and rule definitions for the version are copied, and the server validates that their version values match question_set_version and rule_version. A different definition is not registered under the same version name. A new global version is not automatically applied to existing assessments. Calculations use the stored definitions; a bare function name or version string alone does not replace the original content.

To change the questions, rules or answers of an approved module, create a new revision of the module and copy the processes and the applied definitions. The original content belonging to past modules is preserved as is.

[↑ Back to top](#top)

---

## VA

<a id="table-vendor_audit"></a>
### 38. Vendor Audit Assessment (`vendor_audit`)

| Item | Definition |
|---|---|
| Description | Vendor name, audit date, auditor and attachment, and per-assessment approval and revision management. |
| Primary Key | `audit_id` |
| Main References (FK) | `project_id, auditor_user_id, workflow_instance_id, created_by, updated_by, disposal_workflow_id` |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 549 | Audit ID | `audit_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Unique identifier of the vendor audit | `00000000-0000-0000-0000-000000000001` |
| 550 | Cross-revision Logical ID | `audit_key` | `uuid` | N | N | - | Y | `gen_random_uuid()` | N | Y | N | Y | Identifier retained across revisions. Distinct from the revision row PK | `00000000-0000-0000-0000-000000000001` |
| 551 | Project ID | `project_id` | `uuid` | N | Y | `validation_project.project_id` | Y | - | N | Y | N | Y | References validation_project.project_id | `00000000-0000-0000-0000-000000000001` |
| 552 | Document Number | `document_number` | `varchar(100)` | N | N | - | N | - | N | Y | N | Y | Assigned at first approval. NULL for drafts; revisions of the same logical key keep the number | `VA-001` |
| 553 | Vendor Name | `vendor_name` | `varchar(100)` | N | N | - | Y | - | N | Y | N | Y | Name of the vendor being audited | `Sample Vendor` |
| 554 | Audit Date | `audit_date` | `date` | N | N | - | Y | - | N | N | N | Y | Date the audit was actually performed. Entered by the author; on revision, the value from the previous revision is copied | `2026-09-16` |
| 555 | Auditor | `auditor_name` | `varchar(100)` | N | N | - | Y | - | N | N | Y | Y | Display name of the auditor who performed the audit, as of the time of entry. The history is preserved even if the user name changes; on revision, the value from the previous revision is copied | `Gildong Hong · reviewer@example.test` |
| 556 | Display Version | `version` | `varchar(20)` | N | N | - | Y | `'ver1'` | N | N | N | Y | Version shown on screen for this revision | `ver1` |
| 557 | Revision Number | `revision_number` | `integer` | N | N | - | Y | `1` | N | N | N | Y | Increments from 1 per logical key | `1` |
| 558 | Revision Reason | `revision_reason` | `text` | N | N | - | N | - | N | N | N | Y | Reason for change entered when revising. Required when revision_number ≥ 2 | `Requirement change` |
| 559 | Is Current Revision | `is_current_version` | `boolean` | N | N | - | Y | `TRUE` | N | Y | N | Y | Current revision of the same logical key. Distinct from whether it is the latest approved version | `TRUE` |
| 560 | Approval Status | `status` | `varchar(20)` | N | N | - | Y | `'DRAFT'` | N | N | N | Y | DRAFT (being drafted) / REVIEW (under review) / APPROVAL (under approval) / APPROVED (approved) / REJECTED (rejected) / CANCELLED (cancelled). REJECTED and CANCELLED are terminal states of this revision; any later change is handled as a new revision | `DRAFT` |
| 561 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Record creation time (UTC) | `2026-08-26T00:00:00Z` |
| 562 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Record last update time (UTC) | `2026-08-26T00:00:00Z` |
| 563 | Auditor Account ID | `auditor_user_id` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | Account of the auditor who performed the audit. Selected by the author; on revision, the value from the previous revision is copied | `00000000-0000-0000-0000-000000000001` |
| 564 | Approval Workflow ID | `workflow_instance_id` | `uuid` | N | Y | `workflow_instance.workflow_instance_id` | N | - | N | Y | N | Y | Business approval workflow of this revision. Reviewers, approvers and signatures are looked up from the linked workflow / processing history | `00000000-0000-0000-0000-000000000001` |
| 565 | Created By | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |
| 566 | Updated By | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |
| 567 | Lifecycle Status | `lifecycle_status` | `varchar(20)` | N | N | - | Y | `'ACTIVE'` | N | N | N | Y | ACTIVE / DISPOSED. Separate from the approval status | `ACTIVE` |
| 568 | Disposed At | `disposed_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Time the disposal approval was completed | `2026-09-01T00:00:00Z` |
| 569 | Disposal Reason | `disposal_reason` | `text` | N | N | - | N | - | N | N | N | Y | Disposal Reason | - |
| 570 | Disposal Approval Workflow ID | `disposal_workflow_id` | `uuid` | N | Y | `workflow_instance.workflow_instance_id` | N | - | N | Y | N | Y | References workflow_instance.workflow_instance_id | `00000000-0000-0000-0000-000000000001` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `rule_vendor_audit_1` | Business validation | `workflow_instance_id` | APPROVED requires document_number and workflow_instance_id. The same approval number is not assigned to different logical keys within the same project. |
| `uq_vendor_audit_2` | UNIQUE | `audit_key, revision_number` | UNIQUE (audit_key, revision_number) |
| `ck_vendor_audit_2_2` | CHECK | `revision_number` | CHECK (revision_number >= 1) |
| `uq_vendor_audit_3` | UNIQUE | `audit_key, is_current_version` | UNIQUE (audit_key) WHERE is_current_version = TRUE |
| `ck_vendor_audit_4` | CHECK | `status` | CHECK (status IN ('DRAFT','REVIEW','APPROVAL','APPROVED','REJECTED','CANCELLED')) |
| `ck_vendor_audit_5` | CHECK | `lifecycle_status` | CHECK (lifecycle_status IN ('ACTIVE','DISPOSED')) |
| `ck_vendor_audit_disposal` | CHECK | `lifecycle_status, disposed_at, disposal_reason, disposal_workflow_id` | CHECK (lifecycle_status <> 'DISPOSED' OR (disposed_at IS NOT NULL AND disposal_reason IS NOT NULL AND length(trim(disposal_reason)) > 0 AND disposal_workflow_id IS NOT NULL)) |
| `ck_vendor_audit_revision_reason` | CHECK | `revision_number, revision_reason` | CHECK (revision_number = 1 OR (revision_reason IS NOT NULL AND length(trim(revision_reason)) > 0)) |

#### Business Rules

Each row is a specific revision. The approved row as it stood before modification is preserved; a revision is made by issuing a new PK while keeping the logical key. is_current_version indicates whether the row is the current revision, which differs from whether it is the latest approved version. Referencing FKs and electronic signatures point to the exact revision row PK and version.

The system name is looked up from the system linked to the project. Attachments are optional, and one or more attachments can be linked via evidence_link (VENDOR_AUDIT) (rule_evidence_link_3).

All revisions of the same audit_key belong to the same project. The item number document_number, once first assigned, is kept in subsequent revisions. NULL is allowed for unapproved drafts of items whose number is assigned on approval. The number is not reused for a different logical key in the same project and same table, and is not reassigned to another item even after disposal. Number issuance and revision creation are serialized with a concurrency lock on the project and the logical item, and the duplication, project-membership and number-retention conditions are validated in the same transaction.

[↑ Back to top](#top)

---

## URS

<a id="table-requirement"></a>
### 39. User Requirements Specification (`requirement`)

| Item | Definition |
|---|---|
| Description | Classification, content, regulatory basis and registration source of on-screen requirements, and approval revision management. |
| Primary Key | `requirement_id` |
| Main References (FK) | `project_id, created_by, workflow_instance_id, updated_by, disposal_workflow_id, source_library_id` |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 571 | Requirement ID | `requirement_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Unique identifier of the requirement | `00000000-0000-0000-0000-000000000001` |
| 572 | Cross-revision Logical ID | `requirement_key` | `uuid` | N | N | - | Y | `gen_random_uuid()` | N | Y | N | Y | Identifier retained across revisions. Distinct from the revision row PK | `00000000-0000-0000-0000-000000000001` |
| 573 | Project ID | `project_id` | `uuid` | N | Y | `validation_project.project_id` | Y | - | N | Y | N | Y | References validation_project.project_id | `00000000-0000-0000-0000-000000000001` |
| 574 | Item Number | `item_number` | `varchar(50)` | N | N | - | N | - | N | Y | N | Y | Assigned at first approval. NULL for drafts; revisions of the same logical key keep the number | `URS-001` |
| 575 | Major Category | `category` | `varchar(100)` | N | N | - | Y | - | N | Y | N | Y | URS major category name. Selected from the validation_category list or entered directly, and not linked to the category table. When registered from a library or system package, the source category names are copied | `Computerized systems` |
| 576 | Middle Category | `middle_category` | `varchar(100)` | N | N | - | Y | - | N | N | N | Y | URS middle category name. Entered in the same way as category | `Common controls` |
| 577 | Sub Category | `sub_category` | `varchar(100)` | N | N | - | Y | - | N | N | N | Y | URS sub category name. Entered in the same way as category, and also used as the item name on the screen because there is no function name column | `Common electronic records` |
| 578 | Requirement Details | `requirement_text` | `text` | N | N | - | Y | - | N | N | N | Y | Detailed specification of the requirement | `On electronic signature, the signer ID, signing date/time...` |
| 579 | Regulatory Basis | `regulation` | `text` | N | N | - | N | - | N | N | N | Y | Manually entered regulatory basis, or original text not linked to the master. Formal clause links are managed in requirement_regulation | `CSV regulatory basis review note` |
| 580 | Approval Status | `status` | `varchar(20)` | N | N | - | Y | `'DRAFT'` | N | N | N | Y | DRAFT (being drafted) / REVIEW (under review) / APPROVAL (under approval) / APPROVED (approved) / REJECTED (rejected) / CANCELLED (cancelled). REJECTED and CANCELLED are terminal states of this revision; any later change is handled as a new revision | `DRAFT` |
| 581 | Display Version | `version` | `varchar(20)` | N | N | - | Y | `'ver1'` | N | N | N | Y | Version shown on screen for this revision | `ver1` |
| 582 | Revision Number | `revision_number` | `integer` | N | N | - | Y | `1` | N | N | N | Y | Increments from 1 per logical key | `1` |
| 583 | Is Current Revision | `is_current_version` | `boolean` | N | N | - | Y | `TRUE` | N | Y | N | Y | Current revision of the same logical key. Distinct from whether it is the latest approved version | `TRUE` |
| 584 | Revision Reason | `revision_reason` | `text` | N | N | - | N | - | N | N | N | Y | Reason for change entered when revising. Required when revision_number ≥ 2 | `Requirement change` |
| 585 | Author ID | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | Identifier of the requirement author | `00000000-0000-0000-0000-000000000001` |
| 586 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Record creation time (UTC) | `2026-08-26T00:00:00Z` |
| 587 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Record last update time (UTC) | `2026-08-26T00:00:00Z` |
| 588 | Approval Workflow ID | `workflow_instance_id` | `uuid` | N | Y | `workflow_instance.workflow_instance_id` | N | - | N | Y | N | Y | Business approval workflow of this revision. Reviewers, approvers and signatures are looked up from the linked workflow / processing history | `00000000-0000-0000-0000-000000000001` |
| 589 | Updated By | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |
| 590 | Lifecycle Status | `lifecycle_status` | `varchar(20)` | N | N | - | Y | `'ACTIVE'` | N | N | N | Y | ACTIVE / DISPOSED. Separate from the approval status | `ACTIVE` |
| 591 | Disposed At | `disposed_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Time the disposal approval was completed | `2026-09-01T00:00:00Z` |
| 592 | Disposal Reason | `disposal_reason` | `text` | N | N | - | N | - | N | N | N | Y | Disposal Reason | - |
| 593 | Disposal Approval Workflow ID | `disposal_workflow_id` | `uuid` | N | Y | `workflow_instance.workflow_instance_id` | N | - | N | Y | N | Y | References workflow_instance.workflow_instance_id | `00000000-0000-0000-0000-000000000001` |
| 594 | Registration Source | `source_type` | `varchar(30)` | N | N | - | Y | `'MANUAL'` | N | N | N | Y | MANUAL / LIBRARY / SYSTEM_PACKAGE / AI_DRAFT | `MANUAL` |
| 595 | Source Library ID | `source_library_id` | `uuid` | N | Y | `library_item.library_id` | N | - | N | Y | N | Y | References library_item.library_id. Stores the source library item when registered from the library or a system package | `00000000-0000-0000-0000-000000000001` |
| 596 | Other Source Identifier | `source_reference` | `varchar(200)` | N | N | - | N | - | N | N | N | Y | Identifier of the system package or AI draft. For a system package, stores the system's sub category code. Not a DB FK because the source is external/polymorphic | `C7-2-1` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `rule_requirement_1` | Business validation | `workflow_instance_id` | APPROVED requires item_number and workflow_instance_id. The same approval number is not assigned to different logical keys within the same project. |
| `uq_requirement_2` | UNIQUE | `requirement_key, revision_number` | UNIQUE (requirement_key, revision_number) |
| `ck_requirement_2_2` | CHECK | `revision_number` | CHECK (revision_number >= 1) |
| `uq_requirement_3` | UNIQUE | `requirement_key, is_current_version` | UNIQUE (requirement_key) WHERE is_current_version = TRUE |
| `ck_requirement_4` | CHECK | `status` | CHECK (status IN ('DRAFT','REVIEW','APPROVAL','APPROVED','REJECTED','CANCELLED')) |
| `ck_requirement_5` | CHECK | `lifecycle_status` | CHECK (lifecycle_status IN ('ACTIVE','DISPOSED')) |
| `ck_requirement_disposal` | CHECK | `lifecycle_status, disposed_at, disposal_reason, disposal_workflow_id` | CHECK (lifecycle_status <> 'DISPOSED' OR (disposed_at IS NOT NULL AND disposal_reason IS NOT NULL AND length(trim(disposal_reason)) > 0 AND disposal_workflow_id IS NOT NULL)) |
| `ck_requirement_6` | CHECK | `source_type` | CHECK (source_type IN ('MANUAL','LIBRARY','SYSTEM_PACKAGE','AI_DRAFT')) |
| `rule_requirement_6` | Business validation | `source_type, source_library_id` | source_library_id is required when LIBRARY |
| `rule_requirement_7` | Business validation | `category, middle_category, sub_category` | The major, middle and sub categories are all required from save (NOT NULL), and values consisting only of blanks are not allowed. Categories can be selected from the validation_category list or entered directly. |
| `ck_requirement_revision_reason` | CHECK | `revision_number, revision_reason` | CHECK (revision_number = 1 OR (revision_reason IS NOT NULL AND length(trim(revision_reason)) > 0)) |

#### Business Rules

Each row is a specific revision. The approved row as it stood before modification is preserved; a revision is made by issuing a new PK while keeping the logical key. is_current_version indicates whether the row is the current revision, which differs from whether it is the latest approved version. Referencing FKs and electronic signatures point to the exact revision row PK and version.

Content imported from a library, system package or AI is copied into a draft of this item and edited there. Changes to the source are not automatically reflected in approved business items.

The URS classification is stored as the names of the major (category), middle (middle_category) and sub (sub_category) categories. On the screen they can be selected from the validation_category list or entered directly, and the stored categories are not linked to the category table or to the library's categories. There is no function name column, and the item name on the screen is the sub category name. When registered from a library or system package, only the source major, middle and sub category names are copied, and system package grouping is based on the major, middle and sub categories.

requirement_id is the PK of a specific revision row. DQ/FRA/tests/regulations are linked to that revision row. For each requirement_key, the latest draft and the latest approved revision are distinguished.

Regulation clauses are linked via requirement_regulation, and the citations are also copied when a revision is duplicated. The link status in the RTM is looked up from the business relationships and judgment results.

All revisions of the same requirement_key belong to the same project. The item number item_number, once first assigned, is kept in subsequent revisions. NULL is allowed for unapproved drafts of items whose number is assigned on approval. The number is not reused for a different logical key in the same project and same table, and is not reassigned to another item even after disposal. Number issuance and revision creation are serialized with a concurrency lock on the project and the logical item, and the duplication, project-membership and number-retention conditions are validated in the same transaction.

[↑ Back to top](#top)

---

## FDS

<a id="table-fds_spec"></a>
### 40. Functional Design Specification (`fds_spec`)

| Item | Definition |
|---|---|
| Description | Uploaded FDS documents of the F&DS group and their file revision and approval history. Multiple documents are allowed per project. |
| Primary Key | `fds_id` |
| Main References (FK) | `project_id, created_by, updated_by, workflow_instance_id, disposal_workflow_id, file_id, uploaded_by` |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 597 | FDS ID | `fds_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | FDS identifier (PK) | `00000000-0000-0000-0000-000000000001` |
| 598 | Cross-revision Logical ID | `fds_key` | `uuid` | N | N | - | Y | `gen_random_uuid()` | N | Y | N | Y | Identifier retained across revisions. Distinct from the revision row PK | `00000000-0000-0000-0000-000000000001` |
| 599 | Project ID | `project_id` | `uuid` | N | Y | `validation_project.project_id` | Y | - | N | Y | N | Y | Associated Validation project ID | `00000000-0000-0000-0000-000000000001` |
| 600 | FDS Number | `fds_no` | `varchar(50)` | N | N | - | N | - | N | N | N | Y | Assigned at first approval. NULL for drafts; revisions of the same logical key keep the number | `FDS-001` |
| 601 | FDS Document Name | `title` | `varchar(255)` | N | N | - | Y | - | N | N | N | Y | The uploaded file name is used as the display title of the design document | `FDS_ver1.pdf` |
| 602 | Display Version | `version` | `varchar(20)` | N | N | - | Y | `'ver1'` | N | N | N | Y | Version shown on screen for this revision | `ver1` |
| 603 | Revision Number | `revision_number` | `integer` | N | N | - | Y | `1` | N | N | N | Y | Increments from 1 per logical key | `1` |
| 604 | Revision Reason | `revision_reason` | `text` | N | N | - | N | - | N | N | N | Y | Reason for change entered when revising. Required when revision_number ≥ 2 | `Requirement change` |
| 605 | Is Current Revision | `is_current_version` | `boolean` | N | N | - | Y | `TRUE` | N | Y | N | Y | Current revision of the same logical key. Distinct from whether it is the latest approved version | `TRUE` |
| 606 | Approval Status | `status` | `varchar(20)` | N | N | - | Y | `'DRAFT'` | N | N | N | Y | DRAFT (being drafted) / REVIEW (under review) / APPROVAL (under approval) / APPROVED (approved) / REJECTED (rejected) / CANCELLED (cancelled). REJECTED and CANCELLED are terminal states of this revision; any later change is handled as a new revision | `DRAFT` |
| 607 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Record creation time (UTC) | `2026-08-26T00:00:00Z` |
| 608 | Author ID | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | Identifier of the FDS author | `00000000-0000-0000-0000-000000000001` |
| 609 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Record last update time (UTC) | `2026-08-26T00:00:00Z` |
| 610 | Updated By ID | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | Identifier of the user who last updated the FDS | `00000000-0000-0000-0000-000000000001` |
| 611 | Deleted At | `deleted_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Deletion time of an unapproved draft. Items with approval history go through disposal approval instead of deletion | `2026-09-01T00:00:00Z` |
| 612 | Approval Workflow ID | `workflow_instance_id` | `uuid` | N | Y | `workflow_instance.workflow_instance_id` | N | - | N | Y | N | Y | Business approval workflow of this revision. Reviewers, approvers and signatures are looked up from the linked workflow / processing history | `00000000-0000-0000-0000-000000000001` |
| 613 | Lifecycle Status | `lifecycle_status` | `varchar(20)` | N | N | - | Y | `'ACTIVE'` | N | N | N | Y | ACTIVE / DISPOSED. Separate from the approval status | `ACTIVE` |
| 614 | Disposed At | `disposed_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Time the disposal approval was completed | `2026-09-01T00:00:00Z` |
| 615 | Disposal Reason | `disposal_reason` | `text` | N | N | - | N | - | N | N | N | Y | Disposal Reason | - |
| 616 | Disposal Approval Workflow ID | `disposal_workflow_id` | `uuid` | N | Y | `workflow_instance.workflow_instance_id` | N | - | N | Y | N | Y | References workflow_instance.workflow_instance_id | `00000000-0000-0000-0000-000000000001` |
| 617 | Uploaded File ID | `file_id` | `uuid` | N | Y | `file_asset.file_id` | N | - | N | Y | N | Y | File uploaded for this design revision. Replacing it creates a new revision row and a new file ID. May be NULL for a draft (DRAFT) created before the file scan; it is filled per file_link_request (PRIMARY_FILE) when the scan passes. Required unless DRAFT (ck_fds_spec_file_required) | `00000000-0000-0000-0000-000000000001` |
| 618 | Uploaded At | `uploaded_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Time this file revision was uploaded | `2026-09-01T00:00:00Z` |
| 619 | Uploader ID | `uploaded_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `rule_fds_spec_1` | Business validation | `workflow_instance_id` | APPROVED requires fds_no and workflow_instance_id. The same approval number is not assigned to different logical keys within the same project. |
| `uq_fds_spec_2` | UNIQUE | `fds_key, revision_number` | UNIQUE (fds_key, revision_number) |
| `ck_fds_spec_2_2` | CHECK | `revision_number` | CHECK (revision_number >= 1) |
| `uq_fds_spec_3` | UNIQUE | `fds_key, is_current_version` | UNIQUE (fds_key) WHERE is_current_version = TRUE |
| `ck_fds_spec_4` | CHECK | `status` | CHECK (status IN ('DRAFT','REVIEW','APPROVAL','APPROVED','REJECTED','CANCELLED')) |
| `ck_fds_spec_5` | CHECK | `lifecycle_status` | CHECK (lifecycle_status IN ('ACTIVE','DISPOSED')) |
| `ck_fds_spec_disposal` | CHECK | `lifecycle_status, disposed_at, disposal_reason, disposal_workflow_id` | CHECK (lifecycle_status <> 'DISPOSED' OR (disposed_at IS NOT NULL AND disposal_reason IS NOT NULL AND length(trim(disposal_reason)) > 0 AND disposal_workflow_id IS NOT NULL)) |
| `ck_fds_spec_revision_reason` | CHECK | `revision_number, revision_reason` | CHECK (revision_number = 1 OR (revision_reason IS NOT NULL AND length(trim(revision_reason)) > 0)) |
| `ck_fds_spec_file_required` | CHECK | `status, file_id` | CHECK (status = 'DRAFT' OR file_id IS NOT NULL) |

#### Business Rules

Each row is a specific revision. The approved row as it stood before modification is preserved; a revision is made by issuing a new PK while keeping the logical key. is_current_version indicates whether the row is the current revision, which differs from whether it is the latest approved version. Referencing FKs and electronic signatures point to the exact revision row PK and version.

F&DS is a single activity, and the display order of the document types is FDS followed by DDS. Prior FDS approval or a single parent FDS is not enforced as mandatory for DDS.

File replacement history is looked up from the previous revision rows of the same logical key. DQ references the PK of this table as the exact approved file revision.

A draft can be created right after upload, even before the file scan finishes; when the scan passes, the Worker fills file_id according to file_link_request. When a draft is deleted (deleted_at), any not-yet-linked file link requests targeting that draft are changed to CANCELLED in the same transaction (rule_file_link_request_3).

All revisions of the same fds_key belong to the same project. The item number fds_no, once first assigned, is kept in subsequent revisions. NULL is allowed for unapproved drafts of items whose number is assigned on approval. The number is not reused for a different logical key in the same project and same table, and is not reassigned to another item even after disposal. Number issuance and revision creation are serialized with a concurrency lock on the project and the logical item, and the duplication, project-membership and number-retention conditions are validated in the same transaction.

[↑ Back to top](#top)

---

## DDS

<a id="table-dds_spec"></a>
### 41. Detailed Design Specification (`dds_spec`)

| Item | Definition |
|---|---|
| Description | Uploaded DDS documents of the F&DS group and their file revision and approval history. Multiple documents are allowed per project. |
| Primary Key | `dds_id` |
| Main References (FK) | `project_id, created_by, updated_by, workflow_instance_id, disposal_workflow_id, file_id, uploaded_by` |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 620 | DDS ID | `dds_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Unique identifier of the DDS document | `00000000-0000-0000-0000-000000000001` |
| 621 | Cross-revision Logical ID | `dds_key` | `uuid` | N | N | - | Y | `gen_random_uuid()` | N | Y | N | Y | Identifier retained across revisions. Distinct from the revision row PK | `00000000-0000-0000-0000-000000000001` |
| 622 | Project ID | `project_id` | `uuid` | N | Y | `validation_project.project_id` | Y | - | N | Y | N | Y | Validation project to which the DDS belongs | `00000000-0000-0000-0000-000000000001` |
| 623 | DDS Number | `dds_no` | `varchar(50)` | N | N | - | N | - | N | Y | N | Y | Assigned at first approval. NULL for drafts; revisions of the same logical key keep the number | `DDS-001` |
| 624 | Document Title | `title` | `varchar(255)` | N | N | - | Y | - | N | N | N | Y | The uploaded file name is used as the display title of the design document | `DDS_ver1.pdf` |
| 625 | Display Version | `version` | `varchar(20)` | N | N | - | Y | `'ver1'` | N | N | N | Y | Version shown on screen for this revision | `ver1` |
| 626 | Revision Number | `revision_number` | `integer` | N | N | - | Y | `1` | N | N | N | Y | Increments from 1 per logical key | `1` |
| 627 | Revision Reason | `revision_reason` | `text` | N | N | - | N | - | N | N | N | Y | Reason for change entered when revising. Required when revision_number ≥ 2 | `Requirement change` |
| 628 | Is Current Revision | `is_current_version` | `boolean` | N | N | - | Y | `TRUE` | N | Y | N | Y | Current revision of the same logical key. Distinct from whether it is the latest approved version | `TRUE` |
| 629 | Approval Status | `status` | `varchar(20)` | N | N | - | Y | `'DRAFT'` | N | N | N | Y | DRAFT (being drafted) / REVIEW (under review) / APPROVAL (under approval) / APPROVED (approved) / REJECTED (rejected) / CANCELLED (cancelled). REJECTED and CANCELLED are terminal states of this revision; any later change is handled as a new revision | `DRAFT` |
| 630 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | DDS creation time (UTC) | `2026-09-01T10:00:00Z` |
| 631 | Author ID | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | User who authored the DDS | `00000000-0000-0000-0000-000000000001` |
| 632 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | DDS last update time (UTC) | `2026-09-01T10:00:00Z` |
| 633 | Updated By ID | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | User who last updated the DDS | `00000000-0000-0000-0000-000000000001` |
| 634 | Deleted At | `deleted_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Deletion time of an unapproved draft. Items with approval history go through disposal approval instead of deletion | `2026-09-02T10:00:00Z` |
| 635 | Approval Workflow ID | `workflow_instance_id` | `uuid` | N | Y | `workflow_instance.workflow_instance_id` | N | - | N | Y | N | Y | Business approval workflow of this revision. Reviewers, approvers and signatures are looked up from the linked workflow / processing history | `00000000-0000-0000-0000-000000000001` |
| 636 | Lifecycle Status | `lifecycle_status` | `varchar(20)` | N | N | - | Y | `'ACTIVE'` | N | N | N | Y | ACTIVE / DISPOSED. Separate from the approval status | `ACTIVE` |
| 637 | Disposed At | `disposed_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Time the disposal approval was completed | `2026-09-02T10:00:00Z` |
| 638 | Disposal Reason | `disposal_reason` | `text` | N | N | - | N | - | N | N | N | Y | Disposal Reason | - |
| 639 | Disposal Approval Workflow ID | `disposal_workflow_id` | `uuid` | N | Y | `workflow_instance.workflow_instance_id` | N | - | N | Y | N | Y | References workflow_instance.workflow_instance_id | `00000000-0000-0000-0000-000000000001` |
| 640 | Uploaded File ID | `file_id` | `uuid` | N | Y | `file_asset.file_id` | N | - | N | Y | N | Y | File uploaded for this design revision. Replacing it creates a new revision row and a new file ID. May be NULL for a draft (DRAFT) created before the file scan; when the scan passes, it is filled according to file_link_request (PRIMARY_FILE). Required unless DRAFT (ck_dds_spec_file_required) | `00000000-0000-0000-0000-000000000001` |
| 641 | Uploaded At | `uploaded_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Time this file revision was uploaded | `2026-09-01T00:00:00Z` |
| 642 | Uploader ID | `uploaded_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `rule_dds_spec_1` | Business validation | `workflow_instance_id` | APPROVED requires dds_no and workflow_instance_id. The same approval number is not assigned to different logical keys within the same project. |
| `uq_dds_spec_2` | UNIQUE | `dds_key, revision_number` | UNIQUE (dds_key, revision_number) |
| `ck_dds_spec_2_2` | CHECK | `revision_number` | CHECK (revision_number >= 1) |
| `uq_dds_spec_3` | UNIQUE | `dds_key, is_current_version` | UNIQUE (dds_key) WHERE is_current_version = TRUE |
| `ck_dds_spec_4` | CHECK | `status` | CHECK (status IN ('DRAFT','REVIEW','APPROVAL','APPROVED','REJECTED','CANCELLED')) |
| `ck_dds_spec_5` | CHECK | `lifecycle_status` | CHECK (lifecycle_status IN ('ACTIVE','DISPOSED')) |
| `ck_dds_spec_disposal` | CHECK | `lifecycle_status, disposed_at, disposal_reason, disposal_workflow_id` | CHECK (lifecycle_status <> 'DISPOSED' OR (disposed_at IS NOT NULL AND disposal_reason IS NOT NULL AND length(trim(disposal_reason)) > 0 AND disposal_workflow_id IS NOT NULL)) |
| `ck_dds_spec_revision_reason` | CHECK | `revision_number, revision_reason` | CHECK (revision_number = 1 OR (revision_reason IS NOT NULL AND length(trim(revision_reason)) > 0)) |
| `ck_dds_spec_file_required` | CHECK | `status, file_id` | CHECK (status = 'DRAFT' OR file_id IS NOT NULL) |

#### Business Rules

Each row is a specific revision. The approved row as it stood before modification is preserved; a revision is made by issuing a new PK while keeping the logical key. is_current_version indicates whether the row is the current revision, which differs from whether it is the latest approved version. Referencing FKs and electronic signatures point to the exact revision row PK and version.

F&DS is a single activity, and the display order of the document types is FDS followed by DDS. Prior FDS approval or a single parent FDS is not enforced as mandatory for DDS.

File replacement history is looked up from the previous revision rows of the same logical key. DQ references the PK of this table as the exact approved file revision.

A draft can be created right after upload, even before the file scan finishes; when the scan passes, the Worker fills file_id according to file_link_request. When a draft is deleted (deleted_at), any not-yet-linked file link requests targeting that draft are changed to CANCELLED in the same transaction (rule_file_link_request_3).

All revisions of the same dds_key belong to the same project. The item number dds_no is kept in subsequent revisions after it is first assigned. For items whose number is assigned at approval, NULL is allowed for unapproved drafts. The number is not reused for a different logical key in the same project and table, and is not reassigned to another item even after disposal. Number issuance and revision creation are serialized with a concurrency lock on the project and logical item, and the duplication, project-membership and number-retention conditions are validated in the same transaction.

[↑ Back to top](#top)

---

## DQ

<a id="table-dq_assessment"></a>
### 42. Design Qualification Assessment (`dq_assessment`)

| Item | Definition |
|---|---|
| Description | Per-project header that groups DQ assessment items. |
| Primary Key | `dq_id` |
| Main References (FK) | `project_id, created_by, updated_by` |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 643 | DQ ID | `dq_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | DQ assessment document identifier (PK) | `00000000-0000-0000-0000-000000000001` |
| 644 | Project ID | `project_id` | `uuid` | N | Y | `validation_project.project_id` | Y | - | N | Y | N | Y | Associated Validation project ID | `00000000-0000-0000-0000-000000000001` |
| 645 | Document Title | `title` | `varchar(255)` | N | N | - | Y | - | N | N | N | Y | Design qualification assessment document title | `Design Qualification Assessment (URS → FDS/DDS Mapping)` |
| 646 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Record creation time (UTC) | `2026-08-26T00:00:00Z` |
| 647 | Author ID | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | DQ author identifier | `00000000-0000-0000-0000-000000000001` |
| 648 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Record last update time (UTC) | `2026-08-26T00:00:00Z` |
| 649 | Updated By ID | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | DQ updater identifier | `00000000-0000-0000-0000-000000000001` |
| 650 | Deleted At | `deleted_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Soft-deletion time | `2026-09-01T00:00:00Z` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `uq_dq_assessment_1` | UNIQUE | `project_id, deleted_at` | UNIQUE (project_id) WHERE deleted_at IS NULL |

#### Business Rules

Per-item business approval/revision is managed in the child table, and the number, version and approval status of the generated document are managed in deliverable_document/deliverable_revision. The header's approval status is not bulk-copied to all child items.

[↑ Back to top](#top)

---

<a id="table-dq_item"></a>
### 43. DQ Detailed Assessment Item (`dq_item`)

| Item | Definition |
|---|---|
| Description | Manages the comments, judgment, Fail reason, execution and item approval revisions from comparing the approved URS against the FDS/DDS file revisions. |
| Primary Key | `dq_item_id` |
| Main References (FK) | `dq_id, requirement_id, created_by, updated_by, fds_revision_id, dds_revision_id, executed_by, workflow_instance_id, disposal_workflow_id` |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 651 | DQ Item ID | `dq_item_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | DQ detail item identifier (PK) | `00000000-0000-0000-0000-000000000001` |
| 652 | Cross-revision Logical ID | `dq_item_key` | `uuid` | N | N | - | Y | `gen_random_uuid()` | N | Y | N | Y | Identifier retained across revisions. Distinct from the revision row PK | `00000000-0000-0000-0000-000000000001` |
| 653 | DQ ID | `dq_id` | `uuid` | N | Y | `dq_assessment.dq_id` | Y | - | N | Y | N | Y | Parent DQ document identifier | `00000000-0000-0000-0000-000000000001` |
| 654 | URS Item ID | `requirement_id` | `uuid` | N | Y | `requirement.requirement_id` | Y | - | N | Y | N | Y | Identifier of the URS being mapped (FK) | `00000000-0000-0000-0000-000000000001` |
| 655 | URS Number | `urs_no` | `varchar(50)` | N | N | - | Y | - | N | N | N | Y | Snapshot of the number of the approved revision referenced by requirement_id. Not entered directly | `URS-001` |
| 656 | URS Requirement | `urs_description` | `text` | N | N | - | Y | - | N | N | N | Y | Snapshot of the requirement content of the approved revision referenced by requirement_id. Not entered directly | `User login and electronic signature function` |
| 657 | Judgment | `result_status` | `varchar(10)` | N | N | - | N | - | N | N | N | Y | PASS / FAIL / NA. NA = not applicable; NULL if not yet judged | `PASS` |
| 658 | Remarks | `remarks` | `text` | N | N | - | N | - | N | N | N | Y | Review-related notes and remarks | `Confirmed that the design is reflected in FDS and DDS` |
| 659 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Record creation time (UTC) | `2026-08-26T00:00:00Z` |
| 660 | Author ID | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | Item author identifier | `00000000-0000-0000-0000-000000000001` |
| 661 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Record last update time (UTC) | `2026-08-26T00:00:00Z` |
| 662 | Updated By ID | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | Item updater identifier | `00000000-0000-0000-0000-000000000001` |
| 663 | Deleted At | `deleted_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Deletion time of an unapproved draft. Items with approval history go through disposal approval instead of deletion | `2026-09-01T00:00:00Z` |
| 664 | FDS Approved Revision ID | `fds_revision_id` | `uuid` | N | Y | `fds_spec.fds_id` | N | - | N | Y | N | Y | References fds_spec.fds_id | `00000000-0000-0000-0000-000000000001` |
| 665 | FDS Review Comment | `fds_comment` | `text` | N | N | - | N | - | N | N | N | Y | FDS Review Comment | - |
| 666 | DDS Approved Revision ID | `dds_revision_id` | `uuid` | N | Y | `dds_spec.dds_id` | N | - | N | Y | N | Y | References dds_spec.dds_id | `00000000-0000-0000-0000-000000000001` |
| 667 | DDS Review Comment | `dds_comment` | `text` | N | N | - | N | - | N | N | N | Y | DDS Review Comment | - |
| 668 | Fail Reason | `fail_reason` | `text` | N | N | - | N | - | N | N | N | Y | Fail Reason | - |
| 669 | Judgment Performer ID | `executed_by` | `uuid` | N | Y | `app_user.user_id` | N | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |
| 670 | Judgment Time | `executed_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Judgment Time | `2026-09-01T00:00:00Z` |
| 671 | Display Version | `version` | `varchar(20)` | N | N | - | Y | `'ver1'` | N | N | N | Y | Version shown on screen for this revision | `ver1` |
| 672 | Revision Number | `revision_number` | `integer` | N | N | - | Y | `1` | N | N | N | Y | Increments from 1 per logical key | `1` |
| 673 | Revision Reason | `revision_reason` | `text` | N | N | - | N | - | N | N | N | Y | Reason for change entered when revising. Required when revision_number ≥ 2 | `Requirement change` |
| 674 | Is Current Revision | `is_current_version` | `boolean` | N | N | - | Y | `TRUE` | N | Y | N | Y | Current revision of the same logical key. Distinct from whether it is the latest approved version | `TRUE` |
| 675 | Approval Status | `status` | `varchar(20)` | N | N | - | Y | `'DRAFT'` | N | N | N | Y | DRAFT (being drafted) / REVIEW (under review) / APPROVAL (under approval) / APPROVED (approved) / REJECTED (rejected) / CANCELLED (cancelled). REJECTED and CANCELLED are terminal states of this revision; any later change is handled as a new revision | `DRAFT` |
| 676 | Approval Workflow ID | `workflow_instance_id` | `uuid` | N | Y | `workflow_instance.workflow_instance_id` | N | - | N | Y | N | Y | Business approval workflow of this revision. Reviewers, approvers and signatures are looked up from the linked workflow / processing history | `00000000-0000-0000-0000-000000000001` |
| 677 | Item Approval Number | `item_number` | `varchar(50)` | N | N | - | N | - | N | N | N | Y | Assigned at first approval. NULL for drafts; the same number is kept across revisions | `DQ-001` |
| 678 | Lifecycle Status | `lifecycle_status` | `varchar(20)` | N | N | - | Y | `'ACTIVE'` | N | N | N | Y | ACTIVE / DISPOSED. Separate from the approval status | `ACTIVE` |
| 679 | Disposed At | `disposed_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Time the disposal approval was completed | `2026-09-01T00:00:00Z` |
| 680 | Disposal Reason | `disposal_reason` | `text` | N | N | - | N | - | N | N | N | Y | Disposal Reason | - |
| 681 | Disposal Approval Workflow ID | `disposal_workflow_id` | `uuid` | N | Y | `workflow_instance.workflow_instance_id` | N | - | N | Y | N | Y | References workflow_instance.workflow_instance_id | `00000000-0000-0000-0000-000000000001` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `rule_dq_item_1` | Business validation | `workflow_instance_id` | APPROVED requires item_number and workflow_instance_id. The same approval number is not assigned to different logical keys within the same project. |
| `uq_dq_item_2` | UNIQUE | `dq_item_key, revision_number` | UNIQUE (dq_item_key, revision_number) |
| `ck_dq_item_2_2` | CHECK | `revision_number` | CHECK (revision_number >= 1) |
| `uq_dq_item_3` | UNIQUE | `dq_item_key, is_current_version` | UNIQUE (dq_item_key) WHERE is_current_version = TRUE |
| `ck_dq_item_4` | CHECK | `status` | CHECK (status IN ('DRAFT','REVIEW','APPROVAL','APPROVED','REJECTED','CANCELLED')) |
| `ck_dq_item_5` | CHECK | `lifecycle_status` | CHECK (lifecycle_status IN ('ACTIVE','DISPOSED')) |
| `ck_dq_item_disposal` | CHECK | `lifecycle_status, disposed_at, disposal_reason, disposal_workflow_id` | CHECK (lifecycle_status <> 'DISPOSED' OR (disposed_at IS NOT NULL AND disposal_reason IS NOT NULL AND length(trim(disposal_reason)) > 0 AND disposal_workflow_id IS NOT NULL)) |
| `ck_dq_item_6` | CHECK | `result_status` | CHECK (result_status IS NULL OR result_status IN ('PASS','FAIL','NA')) |
| `ck_dq_item_fail_reason` | CHECK | `result_status, fail_reason` | CHECK (result_status <> 'FAIL' OR (fail_reason IS NOT NULL AND length(trim(fail_reason)) > 0)) |
| `rule_dq_item_7` | Business validation | `result_status, executed_by, executed_at` | On approval request, result_status, executed_by and executed_at are required, and at least one of FDS/DDS must be a valid approved revision of the same project. requirement_id must also be an approved revision of the same project. |
| `ck_dq_item_revision_reason` | CHECK | `revision_number, revision_reason` | CHECK (revision_number = 1 OR (revision_reason IS NOT NULL AND length(trim(revision_reason)) > 0)) |

#### Business Rules

Each row is a specific revision. The approved row as it stood before modification is preserved; a revision is made by issuing a new PK while keeping the logical key. is_current_version indicates whether the row is the current revision, which differs from whether it is the latest approved version. Referencing FKs and electronic signatures point to the exact revision row PK and version.

fds_revision_id and dds_revision_id reference the exact revision row of the approved design document. The file name, document number and version are looked up from the linked fds_spec/dds_spec.

The performer is stored in executed_by, and reviewers/approvers are looked up from workflow_instance and approval_action. An NA (not applicable) judgment is also distinguished from an unjudged state, and the design link is checked. A DQ FAIL does not automatically create a test deviation.

All revisions of the same dq_item_key belong to the same project. The item number item_number is kept in subsequent revisions after it is first assigned. For items whose number is assigned at approval, NULL is allowed for unapproved drafts. The number is not reused for a different logical key in the same project and table, and is not reassigned to another item even after disposal. Number issuance and revision creation are serialized with a concurrency lock on the project and logical item, and the duplication, project-membership and number-retention conditions are validated in the same transaction.

[↑ Back to top](#top)

---

## FRA

<a id="table-fra_assessment"></a>
### 44. Functional Risk Assessment (`fra_assessment`)

| Item | Definition |
|---|---|
| Description | Per-project header that groups FRA assessment items. |
| Primary Key | `fra_id` |
| Main References (FK) | `project_id, created_by, updated_by` |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 682 | FRA ID | `fra_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | FRA assessment document identifier (PK) | `00000000-0000-0000-0000-000000000001` |
| 683 | Project ID | `project_id` | `uuid` | N | Y | `validation_project.project_id` | Y | - | N | Y | N | Y | Associated Validation project ID | `00000000-0000-0000-0000-000000000001` |
| 684 | Document Title | `title` | `varchar(255)` | N | N | - | Y | - | N | N | N | Y | Title of the FMEA-based functional risk assessment document | `FMEA-based Functional Risk Assessment` |
| 685 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Record creation time (UTC) | `2026-08-26T00:00:00Z` |
| 686 | Author ID | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | FRA author identifier | `00000000-0000-0000-0000-000000000001` |
| 687 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Record last update time (UTC) | `2026-08-26T00:00:00Z` |
| 688 | Updated By ID | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | FRA updater identifier | `00000000-0000-0000-0000-000000000001` |
| 689 | Deleted At | `deleted_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Soft-deletion time | `2026-09-01T00:00:00Z` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `uq_fra_assessment_1` | UNIQUE | `project_id, deleted_at` | UNIQUE (project_id) WHERE deleted_at IS NULL |

#### Business Rules

Per-item business approval/revision is managed in the child table, and the number, version and approval status of the generated document are managed in deliverable_document/deliverable_revision. The header's approval status is not bulk-copied to all child items.

[↑ Back to top](#top)

---

<a id="table-fra_item"></a>
### 45. FRA Risk Detail Item (`fra_item`)

| Item | Definition |
|---|---|
| Description | Manages the functions, risk scenarios, causes, effects, current process controls, risk scores and registration sources linked to the approved URS, and the item approval revisions. |
| Primary Key | `fra_item_id` |
| Main References (FK) | `fra_id, requirement_id, created_by, updated_by, sop_clause_id, workflow_instance_id, disposal_workflow_id, source_library_id` |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 690 | Risk Item ID | `fra_item_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | FRA risk detail item identifier (PK) | `00000000-0000-0000-0000-000000000001` |
| 691 | Cross-revision Logical ID | `fra_item_key` | `uuid` | N | N | - | Y | `gen_random_uuid()` | N | Y | N | Y | Identifier retained across revisions. Distinct from the revision row PK | `00000000-0000-0000-0000-000000000001` |
| 692 | FRA ID | `fra_id` | `uuid` | N | Y | `fra_assessment.fra_id` | Y | - | N | Y | N | Y | Parent FRA document identifier | `00000000-0000-0000-0000-000000000001` |
| 693 | URS Item ID | `requirement_id` | `uuid` | N | Y | `requirement.requirement_id` | N | - | N | Y | N | Y | Approved URS revision of the same project. NULL allowed for drafts; required before approval request | `00000000-0000-0000-0000-000000000001` |
| 694 | URS Reference Number | `urs_no` | `varchar(50)` | N | N | - | N | - | N | N | N | Y | Display snapshot of the approval number of the linked requirement revision. Matches requirement_id and is not entered independently | `URS-001` |
| 695 | Function Name | `feature_name` | `varchar(200)` | N | N | - | Y | - | N | N | N | Y | Name of the function subject to risk assessment | `Electronic signature` |
| 696 | Risk Scenario | `risk_scenario` | `text` | N | N | - | Y | - | N | N | N | Y | Description of the FMEA risk occurrence scenario | `Password not verified during electronic signature` |
| 697 | Potential Cause | `potential_cause` | `text` | N | N | - | N | - | N | N | N | Y | Potential cause that makes the risk scenario occur. Optional; the screen accepts up to 4000 characters | `Account permission misconfiguration` |
| 698 | Effects | `effects` | `text` | N | N | - | N | - | N | N | N | Y | Effect when the risk occurs. Optional; the screen accepts up to 4000 characters | `GMP records could be changed without authorization` |
| 699 | Current Process Control | `current_process_control` | `text` | N | N | - | N | - | N | N | N | Y | Control currently in place to prevent or detect the risk. Optional; the screen accepts up to 4000 characters | `Login authentication` |
| 700 | Approval Status | `status` | `varchar(20)` | N | N | - | Y | `'DRAFT'` | N | N | N | Y | DRAFT (being drafted) / REVIEW (under review) / APPROVAL (under approval) / APPROVED (approved) / REJECTED (rejected) / CANCELLED (cancelled). REJECTED and CANCELLED are terminal states of this revision; any later change is handled as a new revision | `DRAFT` |
| 701 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Record creation time (UTC) | `2026-08-26T00:00:00Z` |
| 702 | Author ID | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | Item author identifier | `00000000-0000-0000-0000-000000000001` |
| 703 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Record last update time (UTC) | `2026-08-26T00:00:00Z` |
| 704 | Updated By ID | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | Item updater identifier | `00000000-0000-0000-0000-000000000001` |
| 705 | Deleted At | `deleted_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Deletion time of an unapproved draft. Items with approval history go through disposal approval instead of deletion | `2026-09-01T00:00:00Z` |
| 706 | Severity SEV | `severity` | `smallint` | N | N | - | N | - | N | N | N | Y | Entered on the screen, 1~5. NULL if not entered; required when the FRA item is submitted | `5` |
| 707 | Occurrence OCC | `occurrence` | `smallint` | N | N | - | N | - | N | N | N | Y | Entered on the screen, 1~5. NULL if not entered; required when the FRA item is submitted | `2` |
| 708 | Detectability DET | `detectability` | `varchar(1)` | N | N | - | N | - | N | N | N | Y | H / M / L. NULL if not entered; required when the FRA item is submitted | `M` |
| 709 | Judgment Rule Version | `rule_version` | `varchar(50)` | N | N | - | Y | `'UI-FRA-1'` | N | N | N | Y | Judgment Rule Version | `UI-FRA-1` |
| 710 | Calculation Result at Approval | `risk_result_snapshot` | `jsonb` | N | N | - | N | - | N | N | N | Y | Automatic RP, RC, RPG, NT and Action Plan results at the time of approval. Not entered directly | `{"RP":10,"RC":1,"RPG":"H","NT":"N","actionPlan":"Perform Test"}` |
| 711 | SOP Basis Clause ID | `sop_clause_id` | `uuid` | N | Y | `regulatory_clause.regulatory_clause_id` | N | - | N | Y | N | Y | Stores the SOP link from the RTM screen on the source risk item | `00000000-0000-0000-0000-000000000001` |
| 712 | Manual SOP Reference | `sop_reference_note` | `text` | N | N | - | N | - | N | N | N | Y | Original content of an SOP reference that is not yet in the clause master | - |
| 713 | Display Version | `version` | `varchar(20)` | N | N | - | Y | `'ver1'` | N | N | N | Y | Version shown on screen for this revision | `ver1` |
| 714 | Revision Number | `revision_number` | `integer` | N | N | - | Y | `1` | N | N | N | Y | Increments from 1 per logical key | `1` |
| 715 | Revision Reason | `revision_reason` | `text` | N | N | - | N | - | N | N | N | Y | Reason for change entered when revising. Required when revision_number ≥ 2 | `Requirement change` |
| 716 | Is Current Revision | `is_current_version` | `boolean` | N | N | - | Y | `TRUE` | N | Y | N | Y | Current revision of the same logical key. Distinct from whether it is the latest approved version | `TRUE` |
| 717 | Approval Workflow ID | `workflow_instance_id` | `uuid` | N | Y | `workflow_instance.workflow_instance_id` | N | - | N | Y | N | Y | Business approval workflow of this revision. Reviewers, approvers and signatures are looked up from the linked workflow / processing history | `00000000-0000-0000-0000-000000000001` |
| 718 | Item Approval Number | `item_number` | `varchar(50)` | N | N | - | N | - | N | N | N | Y | Assigned at first approval. NULL for drafts; the same number is kept across revisions | `FRA-001` |
| 719 | Lifecycle Status | `lifecycle_status` | `varchar(20)` | N | N | - | Y | `'ACTIVE'` | N | N | N | Y | ACTIVE / DISPOSED. Separate from the approval status | `ACTIVE` |
| 720 | Disposed At | `disposed_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Time the disposal approval was completed | `2026-09-01T00:00:00Z` |
| 721 | Disposal Reason | `disposal_reason` | `text` | N | N | - | N | - | N | N | N | Y | Disposal Reason | - |
| 722 | Disposal Approval Workflow ID | `disposal_workflow_id` | `uuid` | N | Y | `workflow_instance.workflow_instance_id` | N | - | N | Y | N | Y | References workflow_instance.workflow_instance_id | `00000000-0000-0000-0000-000000000001` |
| 723 | Registration Source | `source_type` | `varchar(30)` | N | N | - | Y | `'MANUAL'` | N | N | N | Y | MANUAL / LIBRARY / SYSTEM_PACKAGE / AI_DRAFT | `MANUAL` |
| 724 | Source Library ID | `source_library_id` | `uuid` | N | Y | `library_item.library_id` | N | - | N | Y | N | Y | References library_item.library_id. Stores the source library item when registered from the library or a system package | `00000000-0000-0000-0000-000000000001` |
| 725 | Other Source Identifier | `source_reference` | `varchar(200)` | N | N | - | N | - | N | N | N | Y | Identifier of the system package or AI draft. For a system package, stores the system's sub category code. Not a DB FK because the source is external/polymorphic | `C7-2-1` |
| 726 | Applied Risk Judgment Rule (Original Content) | `rule_snapshot` | `jsonb` | N | N | - | Y | - | N | N | N | Y | {version,input_ranges,formulas,thresholds,matrix,action_mapping}. The complete set of SEV/OCC/DET allowed values, RP and RC formulas, RPG and NT judgment tables, and Action Plan mapping | - |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `rule_fra_item_1` | Business validation | `workflow_instance_id` | APPROVED requires item_number and workflow_instance_id. The same approval number is not assigned to different logical keys within the same project. |
| `uq_fra_item_2` | UNIQUE | `fra_item_key, revision_number` | UNIQUE (fra_item_key, revision_number) |
| `ck_fra_item_2_2` | CHECK | `revision_number` | CHECK (revision_number >= 1) |
| `uq_fra_item_3` | UNIQUE | `fra_item_key, is_current_version` | UNIQUE (fra_item_key) WHERE is_current_version = TRUE |
| `ck_fra_item_4` | CHECK | `status` | CHECK (status IN ('DRAFT','REVIEW','APPROVAL','APPROVED','REJECTED','CANCELLED')) |
| `ck_fra_item_5` | CHECK | `lifecycle_status` | CHECK (lifecycle_status IN ('ACTIVE','DISPOSED')) |
| `ck_fra_item_disposal` | CHECK | `lifecycle_status, disposed_at, disposal_reason, disposal_workflow_id` | CHECK (lifecycle_status <> 'DISPOSED' OR (disposed_at IS NOT NULL AND disposal_reason IS NOT NULL AND length(trim(disposal_reason)) > 0 AND disposal_workflow_id IS NOT NULL)) |
| `ck_fra_item_6` | CHECK | `source_type` | CHECK (source_type IN ('MANUAL','LIBRARY','SYSTEM_PACKAGE','AI_DRAFT')) |
| `rule_fra_item_6` | Business validation | `source_type, source_library_id` | source_library_id is required when LIBRARY |
| `ck_fra_item_7` | CHECK | `severity` | CHECK (severity IS NULL OR severity BETWEEN 1 AND 5) |
| `ck_fra_item_7_2` | CHECK | `occurrence` | CHECK (occurrence IS NULL OR occurrence BETWEEN 1 AND 5) |
| `ck_fra_item_7_3` | CHECK | `detectability` | CHECK (detectability IS NULL OR detectability IN ('H','M','L')) |
| `rule_fra_item_8` | Business validation | `requirement_id, risk_result_snapshot` | requirement_id is required before approval request, and it is validated that the referenced revision is a valid approved version of the same project. APPROVED requires workflow_instance_id and risk_result_snapshot. |
| `rule_fra_item_9` | Business validation | - | sop_clause_id must be a clause of type INTERNAL_SOP. |
| `rule_fra_item_10` | Business validation | `severity, occurrence, detectability` | Missing values (NULL) are allowed while being drafted (DRAFT); on submission (REVIEW), severity, occurrence and detectability must all be entered. If any value is missing, RP, RC, RPG, NT and Action Plan are not calculated, the item is shown as not evaluated, and the submission is refused. |
| `ck_fra_item_revision_reason` | CHECK | `revision_number, revision_reason` | CHECK (revision_number = 1 OR (revision_reason IS NOT NULL AND length(trim(revision_reason)) > 0)) |

#### Business Rules

Each row is a specific revision. The approved row as it stood before modification is preserved; a revision is made by issuing a new PK while keeping the logical key. is_current_version indicates whether the row is the current revision, which differs from whether it is the latest approved version. Referencing FKs and electronic signatures point to the exact revision row PK and version.

Content imported from a library, system package or AI is copied into a draft of this item and edited there. Changes to the source are not automatically reflected in approved business items.

Risk assessment calculation rule: RP=SEV×OCC; RC is RP<5→3, RP<10→2, otherwise→1. RPG, by DET H/M/L, is RC1→M/H/H, RC2→L/M/H, RC3→L/L/M. NT is RP>24→Y, otherwise N. Action Plan, by RPG, is L→No Action, M→Revise/delete SOP, H→Perform Test.

Draft results are calculated at query time, and only the results at the time of approval are retained as a snapshot. Risk scores and the automatic action plan are derived from the judgment rules and are not stored as independent input values. Tests are traced through the actual test/FRA link relationships.

At authoring, the actual definition of rule_version is copied into rule_snapshot and the results are calculated with that definition. After approval, the rules, inputs and results are not changed; a change creates a new item revision. A definition with the same version name is not changed. When the FRA document is submitted, the definition, inputs and risk_result_snapshot of each basis item are fixed in evaluation_definition_snapshot.

All revisions of the same fra_item_key belong to the same project. The item number item_number is kept in subsequent revisions after it is first assigned. For items whose number is assigned at approval, NULL is allowed for unapproved drafts. The number is not reused for a different logical key in the same project and table, and is not reassigned to another item even after disposal. Number issuance and revision creation are serialized with a concurrency lock on the project and logical item, and the duplication, project-membership and number-retention conditions are validated in the same transaction.

[↑ Back to top](#top)

---

## IQ

<a id="table-iq_assessment"></a>
### 46. Installation Qualification Assessment (`iq_assessment`)

| Item | Definition |
|---|---|
| Description | Per-project IQ test set and document revision information. Distinguishes the approval status of the protocol from that of the execution results. |
| Primary Key | `iq_id` |
| Main References (FK) | `project_id, created_by, updated_by` |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 727 | IQ ID | `iq_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | IQ assessment document identifier (PK) | `00000000-0000-0000-0000-000000000001` |
| 728 | Project ID | `project_id` | `uuid` | N | Y | `validation_project.project_id` | Y | - | N | Y | N | Y | Associated Validation project ID | `00000000-0000-0000-0000-000000000001` |
| 729 | IQ Number | `iq_no` | `varchar(50)` | N | N | - | Y | - | N | N | N | Y | IQ document number. Revision rows of the same document keep the same number. | `IQ-VP-SYS-010-20260529` |
| 730 | Document Title | `title` | `varchar(255)` | N | N | - | Y | - | N | N | N | Y | Installation qualification assessment document title | `Installation Qualification` |
| 731 | Document Display Version | `version` | `varchar(20)` | N | N | - | Y | - | N | N | N | Y | Display version of the IQ assessment document. Follows the result document (RECORD) version at the time the assessment revision is created, and does not change when only the body is revised (e.g. v1.0, v1.1) | `v1.0` |
| 732 | Revision Number | `revision_number` | `integer` | N | N | - | Y | - | N | N | N | Y | Revision number of the IQ assessment document (e.g. 1, 2, 3...) | `1` |
| 733 | Revision Reason | `revision_reason` | `text` | N | N | - | N | - | N | N | N | Y | Reason for the initial creation or revision of the IQ assessment document | `Initial creation` |
| 734 | Is Current Version | `is_current_version` | `boolean` | N | N | - | Y | `TRUE` | N | Y | N | Y | Whether this is the currently active, latest version of the IQ assessment document (TRUE/FALSE) | `TRUE` |
| 735 | Protocol Status | `protocol_status` | `varchar(20)` | N | N | - | Y | `'DRAFT'` | N | Y | N | Y | IQ protocol approval summary. DRAFT (being drafted), REVIEW (under review), APPROVAL (under approval), APPROVED (approved), REJECTED (rejected). A display value derived from the statuses of the child rows in the composition using the aggregation rule in the business rules; it is not bulk-written to the child rows. Since the header is not subject to the approval workflow, it has no CANCELLED value. | `DRAFT` |
| 736 | Record Status | `record_status` | `varchar(20)` | N | N | - | Y | `'DRAFT'` | N | Y | N | Y | IQ execution result approval summary. DRAFT (being drafted), REVIEW (under review), APPROVAL (under approval), APPROVED (approved), REJECTED (rejected). A display value derived from the statuses of the child rows in the composition using the aggregation rule in the business rules; it is not bulk-written to the child rows. Since the header is not subject to the approval workflow, it has no CANCELLED value. | `DRAFT` |
| 737 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Record creation time (UTC) | `2026-08-26T00:00:00Z` |
| 738 | Author ID | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | IQ author identifier | `00000000-0000-0000-0000-000000000001` |
| 739 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Record last update time (UTC) | `2026-08-26T00:00:00Z` |
| 740 | Updated By ID | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | IQ updater identifier | `00000000-0000-0000-0000-000000000001` |
| 741 | Deleted At | `deleted_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Soft-deletion time. An assessment revision cannot be deleted if its composition (item_revision_refs) contains a test revision with submission history, or if it is referenced by a submitted document or electronic signature (rule_iq_assessment_3) | `2026-09-01T00:00:00Z` |
| 742 | Test Composition per Assessment Revision | `item_revision_refs` | `jsonb` | N | N | - | Y | `'[]'::jsonb` | N | N | N | Y | [{table_name:"iq_item",record_id,version,sort_order}] array. Identifies the full test composition and order of this assessment revision; PKs of unchanged tests from the previous assessment revision may be reused. | - |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `uq_iq_assessment_1` | UNIQUE | `project_id, iq_no, revision_number` | UNIQUE(project_id, iq_no, revision_number) |
| `rule_iq_assessment_1` | Business validation | `project_id, iq_no, revision_number, is_current_version` | At most 1 row with is_current_version = TRUE per document |
| `rule_iq_assessment_2` | Business validation | - | Document revisions are distinct from test item revisions. The approval summary on the document screen is derived from the child protocols and execution results. |
| `uq_iq_assessment_current` | UNIQUE | `project_id, iq_no` | UNIQUE (project_id, iq_no) WHERE is_current_version=TRUE |
| `rule_iq_assessment_3` | Business validation | `deleted_at` | deleted_at cannot be set if the composition (item_revision_refs) of the assessment revision contains a test revision with a submission history, or if the source_refs of a submitted deliverable_revision or an electronic signature references this assessment revision. |
| `ck_iq_assessment_protocol_status` | CHECK | `protocol_status` | CHECK (protocol_status IN ('DRAFT','REVIEW','APPROVAL','APPROVED','REJECTED')) |
| `ck_iq_assessment_record_status` | CHECK | `record_status` | CHECK (record_status IN ('DRAFT','REVIEW','APPROVAL','APPROVED','REJECTED')) |
| `ck_iq_assessment_revision_reason` | CHECK | `revision_number, revision_reason` | CHECK (revision_number = 1 OR (revision_reason IS NOT NULL AND length(trim(revision_reason)) > 0)) |

#### Business Rules

Manages the test list, protocol approval, result approval and document generation information. The document body is managed in deliverable_document / deliverable_revision / deliverable_section.

When only the deliverable title, body or output format changes, only a new deliverable_revision is created, and the assessment row and test items are kept. When the assessment scope, parent business information or test composition changes, a new assessment revision row is created and the full composition at that point is fixed in item_revision_refs. Unchanged test items re-reference the same PK and version; they are not duplicated and their parent FK is not moved. A new revision row that keeps the same item_key is created only for items whose test protocol content has changed, and it is included in the new composition.

The entries of the composition are actual revisions of iq_item and must belong to the same project and IQ phase. The original parent assessment of the item must have the same iq_no as this assessment. A composition must not include different revisions of the same item_key, and duplicate record_id or sort_order values are also prohibited. The composition is the full list including the sort order and is locked when a given document is first submitted. An assessment composition referenced by a submitted document or a past signature is not modified or deleted. Rows that are not in the composition are not automatically included based solely on their original parent FK. The protocol and result approval summaries are derived from the items and executions belonging to that composition. The aggregation targets are the test revisions referenced by the composition (item_revision_refs) whose item_key has not been disposed (it is disposed if any revision of the same item_key has is_disposed=TRUE). protocol_status uses the protocol_status of each test revision; record_status uses, for each test revision, the record_status of the valid result (is_current_revision=TRUE) of the last attempt_no whose initial execution row (record_revision=1) was not aborted (ABORTED), and a test revision with no execution is treated as DRAFT. If any one is REJECTED, REJECTED is displayed; otherwise, treating CANCELLED as DRAFT, the least advanced status among DRAFT < REVIEW < APPROVAL < APPROVED is displayed. If there are no aggregation targets, the status is DRAFT.

[↑ Back to top](#top)

---

<a id="table-iq_item"></a>
### 47. IQ Detailed Test Item (`iq_item`)

| Item | Definition |
|---|---|
| Description | Manages the protocol revisions, content, acceptance criteria and registration source of IQ test items |
| Primary Key | `iq_item_id` |
| Main References (FK) | `iq_id, created_by, updated_by, source_library_id, protocol_workflow_id, disposal_workflow_id, disposal_signature_id, disposed_by` |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 743 | IQ Item ID | `iq_item_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | PK of a specific protocol revision row of an IQ test item. item_key stays the same across revisions. | `00000000-0000-0000-0000-000000000001` |
| 744 | IQ ID | `iq_id` | `uuid` | N | Y | `iq_assessment.iq_id` | Y | - | N | Y | N | Y | The parent assessment revision in which this logical test was first registered. Subsequent item revisions keep the same original parent. The actual composition of each assessment revision is looked up in item_revision_refs. | `00000000-0000-0000-0000-000000000001` |
| 745 | Test Item Logical ID | `item_key` | `uuid` | N | N | - | Y | `gen_random_uuid()` | N | Y | N | Y | Identifier that groups multiple revisions of the same test item. Issued once for a new item and kept on revision. | `00000000-0000-0000-0000-000000000001` |
| 746 | Test ID | `test_id` | `varchar(50)` | N | N | - | Y | - | N | N | N | Y | Test display ID on the screen, issued at registration in the format IQ-T-{sequence} (e.g. IQ-T-001). Keeps the same value across revisions of the same item; duplicates between different item_keys within a project are prohibited. | `IQ-T-001` |
| 747 | Test Case | `test_case` | `varchar(255)` | N | N | - | Y | - | N | N | N | Y | Test item title on the screen. Not a separate classification value. | `Hardware installation` |
| 748 | Test Description | `test_description` | `text` | N | N | - | Y | - | N | N | N | Y | Detailed procedure for performing the test verification | `Verify that the hardware specifications of the server to be installed meet the URS` |
| 749 | Expected Result | `expected_result` | `text` | N | N | - | N | - | N | N | N | Y | Kept to preserve earlier records. The expected result is no longer entered, and new tests store NULL | `Hardware specifications must match the requirements stated in the URS` |
| 750 | Protocol Status | `protocol_status` | `varchar(20)` | N | N | - | Y | `'DRAFT'` | N | N | N | Y | DRAFT (being drafted), REVIEW (under review), APPROVAL (under approval), APPROVED (approved), REJECTED (rejected), CANCELLED (cancelled). Independent approval status of this test revision; not overwritten by the parent document status. | `DRAFT` |
| 751 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Record creation time (UTC) | `2026-08-26T00:00:00Z` |
| 752 | Author ID | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | Item author identifier | `00000000-0000-0000-0000-000000000001` |
| 753 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Record last update time (UTC) | `2026-08-26T00:00:00Z` |
| 754 | Updated By ID | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | Item updater identifier | `00000000-0000-0000-0000-000000000001` |
| 755 | Deleted At | `deleted_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Deletion time of an unapproved draft. Only DRAFT revisions with no submission history can be deleted; items with approval history (an APPROVED revision exists for the same item_key) are handled by disposal (is_disposed, rule_iq_item_7) instead of deletion | `2026-09-01T00:00:00Z` |
| 756 | Protocol Version | `version` | `varchar(20)` | N | N | - | Y | `'ver1'` | N | N | N | Y | Protocol revision version displayed on the screen. | `ver1` |
| 757 | Revision Number | `revision_number` | `integer` | N | N | - | Y | `1` | N | N | N | Y | Revision number within the item_key. 1 or greater. | `1` |
| 758 | Revision Reason | `revision_reason` | `text` | N | N | - | N | - | N | N | N | Y | Reason for change entered when revising an approved protocol. If the test plan is revised automatically because of a revision in an earlier stage, the server records a system message. | - |
| 759 | Is Current Revision | `is_current_version` | `boolean` | N | N | - | Y | `TRUE` | N | N | N | Y | Whether this is the current working revision of the same item_key. Independent of whether it is the approved version. | `TRUE` |
| 760 | Acceptance Criteria | `acceptance_criteria` | `text` | N | N | - | Y | - | N | N | N | Y | Acceptance criteria on the screen. Distinct from expected_result (expected result). | `Matches the approved specification` |
| 761 | Registration Source | `source_type` | `varchar(30)` | N | N | - | Y | `'MANUAL'` | N | N | N | Y | MANUAL (manual entry), LIBRARY (library), SYSTEM_PACKAGE (system package), AI_DRAFT (AI draft). Same codes as requirement / fra_item.source_type | `MANUAL` |
| 762 | Source Library ID | `source_library_id` | `uuid` | N | Y | `library_item.library_id` | N | - | N | Y | N | Y | The source library item when registered from the library or a system package. The test content is copied at registration and managed independently thereafter. | `00000000-0000-0000-0000-000000000001` |
| 763 | Source Package Code | `source_package_code` | `varchar(50)` | N | N | - | N | - | N | N | N | Y | Package code when registered from a system package. Stores the system's sub category code. | `C7-2-1` |
| 764 | Source Package Version | `source_package_version` | `varchar(20)` | N | N | - | N | - | N | N | N | Y | Package version selected at registration. Left empty for now because system packages have no version. | - |
| 765 | Source Template Code | `source_template_code` | `varchar(50)` | N | N | - | N | - | N | N | N | Y | Test template code selected within the package. | `IQ-PKG-001` |
| 766 | Item Approval Number | `approval_number` | `varchar(50)` | N | N | - | N | - | N | N | N | Y | Issued when the test's final result is approved and displayed as the item number on the screen. The same logical item number is kept on revision. | `IQ-001` |
| 767 | Protocol Approval Workflow | `protocol_workflow_id` | `uuid` | N | Y | `workflow_instance.workflow_instance_id` | N | - | N | Y | N | Y | Authoring/review/approval route and history for this protocol revision. | `00000000-0000-0000-0000-000000000001` |
| 768 | Disposal Reason | `disposal_reason` | `text` | N | N | - | N | - | N | N | N | Y | Reason entered in the disposal approval on the screen. Required when disposal is completed. | - |
| 769 | Disposal Approval Workflow ID | `disposal_workflow_id` | `uuid` | N | Y | `workflow_instance.workflow_instance_id` | N | - | N | Y | N | Y | Disposal approval workflow (approval_scope=DISPOSAL). Disposal is completed by the final approval of this approval workflow | `00000000-0000-0000-0000-000000000001` |
| 770 | Disposal Approval Signature | `disposal_signature_id` | `uuid` | N | Y | `electronic_signature.signature_id` | N | - | N | Y | N | Y | Final approval electronic signature of the disposal approval workflow (disposal_workflow_id). | `00000000-0000-0000-0000-000000000001` |
| 771 | Is Disposed | `is_disposed` | `boolean` | N | N | - | Y | `FALSE` | N | N | N | Y | Disposal status on the screen. Disposed items are excluded from new executions and aggregation; existing records are preserved. | `FALSE` |
| 772 | Disposed By | `disposed_by` | `uuid` | N | Y | `app_user.user_id` | N | - | N | Y | N | Y | Final approver of the disposal approval workflow | `00000000-0000-0000-0000-000000000001` |
| 773 | Disposed At | `disposed_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Final approval time of the disposal approval workflow. | `2026-09-01T00:00:00Z` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `uq_iq_item_1` | UNIQUE | `item_key, revision_number` | UNIQUE(item_key, revision_number) |
| `ck_iq_item_revision_number` | CHECK | `revision_number` | CHECK (revision_number >= 1) |
| `rule_iq_item_1` | Business validation | `item_key, revision_number, is_current_version` | The same item_key belongs to the same project and IQ phase. At most 1 row with is_current_version = TRUE per item_key |
| `rule_iq_item_2` | Business validation | - | protocol_status is DRAFT (being drafted), REVIEW (under review), APPROVAL (under approval), APPROVED (approved), REJECTED (rejected), CANCELLED (cancelled). The protocol and steps are not modified directly after submission (REVIEW); modifications after rejection/cancellation and changes after approval are handled as a new revision row. |
| `rule_iq_item_3` | Business validation | - | approval_number is the number issued when the final result of the logical item is approved, and is kept even when the revision changes. Approval and disposal signatures are preserved in the workflow_instance / approval_action / electronic_signature records that target the item revision. The same approval number is not assigned to different logical items within the same project. |
| `rule_iq_item_4` | Business validation | `source_library_id, source_package_code, source_template_code` | For LIBRARY registration, source_library_id is required. For SYSTEM_PACKAGE registration, source_package_code / source_template_code are required. |
| `rule_iq_item_5` | Business validation | - | Multiple URS links are managed as REQUIREMENT → IQ_ITEM / VERIFIED_BY in traceability_link. |
| `rule_iq_item_6` | Business validation | - | A test whose registration source is LIBRARY or SYSTEM_PACKAGE requires at least 1 linked URS revision, while a directly registered (MANUAL) or AI draft (AI_DRAFT) test can be registered and approved without a URS. The URS link (where required) and at least 1 detailed step with non-empty content are checked when the protocol (PROTOCOL) is submitted, not at registration. |
| `rule_iq_item_7` | Business validation | `disposal_reason, disposal_workflow_id, disposal_signature_id, is_disposed, disposed_by, disposed_at` | For disposal, a user with disposal permission enters a reason and submits a disposal approval workflow (approval_scope=DISPOSAL), and disposal is completed by its final approval. If is_disposed = TRUE, disposal_reason, disposal_workflow_id, disposal_signature_id, disposed_by and disposed_at are required, and disposal_signature_id / disposed_by / disposed_at must match the final approval signature, approver and time of that approval workflow. |
| `ck_iq_item_disposal` | CHECK | `is_disposed, disposal_reason, disposal_workflow_id, disposal_signature_id, disposed_by, disposed_at` | CHECK (is_disposed = FALSE OR (disposal_reason IS NOT NULL AND length(trim(disposal_reason)) > 0 AND disposal_workflow_id IS NOT NULL AND disposal_signature_id IS NOT NULL AND disposed_by IS NOT NULL AND disposed_at IS NOT NULL)) |
| `rule_iq_item_8` | Business validation | - | Disposal is recorded as is_disposed=TRUE on the revision targeted by the disposal approval and applies to the active status of the whole item_key, and past approval records are preserved. Adding the disposal status, reason and signature metadata is distinct from a revision that modifies the approved test body or steps, and the originally approved content is not changed. |
| `uq_iq_item_current` | UNIQUE | `item_key` | UNIQUE (item_key) WHERE is_current_version=TRUE |
| `rule_iq_item_9` | Business validation | `deleted_at` | deleted_at can be set only on DRAFT revisions with no submission history. If an APPROVED revision exists for the same item_key, deletion is not allowed, and discontinuing use is handled by disposal (is_disposed, rule_iq_item_7). |
| `ck_iq_item_source` | CHECK | `source_type` | CHECK (source_type IN ('MANUAL','LIBRARY','SYSTEM_PACKAGE','AI_DRAFT')) |
| `ck_iq_item_protocol_status` | CHECK | `protocol_status` | CHECK (protocol_status IN ('DRAFT','REVIEW','APPROVAL','APPROVED','REJECTED','CANCELLED')) |
| `ck_iq_item_revision_reason` | CHECK | `revision_number, revision_reason` | CHECK (revision_number = 1 OR (revision_reason IS NOT NULL AND length(trim(revision_reason)) > 0)) |

#### Business Rules

The test content is stored in test_description and the acceptance criteria in acceptance_criteria. expected_result is kept to preserve earlier records. The repeating step rows are managed in iq_step, and actual results, signatures and re-execution history in iq_execution.

All revisions of the same item_key belong to the same project. The item numbers approval_number and test_id are kept in subsequent revisions once first assigned. For items whose number is assigned on approval, an unapproved draft allows NULL. A number is not reused for a different logical key in the same project and the same table, and is not reassigned to another item even after disposal. Number issuance and revision creation are serialized with a concurrency lock on the project and the logical item, and the duplication, project-membership and number-retention conditions are validated in the same transaction.

[↑ Back to top](#top)

---

<a id="table-iq_step"></a>
### 48. IQ Test Step (`iq_step`)

| Item | Definition |
|---|---|
| Description | Ordered detailed steps included in an IQ protocol revision |
| Primary Key | `step_id` |
| Main References (FK) | `iq_item_id, created_by, updated_by` |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 774 | Step ID | `step_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Unique identifier of this row | `00000000-0000-0000-0000-000000000001` |
| 775 | Test Revision ID | `iq_item_id` | `uuid` | N | Y | `iq_item.iq_item_id` | Y | - | N | Y | N | Y | References iq_item.iq_item_id | `00000000-0000-0000-0000-000000000001` |
| 776 | Step Order | `step_order` | `integer` | N | N | - | Y | - | N | N | N | Y | Display order of the detailed step on the screen. 1 or greater. | `1` |
| 777 | Step Content | `instruction` | `text` | N | N | - | Y | - | N | N | N | Y | Step body text that is added, edited and deleted on the screen. | - |
| 778 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Created At | `2026-09-01T00:00:00Z` |
| 779 | Created By | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |
| 780 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Updated At | `2026-09-01T00:00:00Z` |
| 781 | Updated By | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `uq_iq_step_1` | UNIQUE | `iq_item_id, step_order` | UNIQUE(iq_item_id, step_order) |
| `rule_iq_step_1` | Business validation | `iq_item_id, step_order` | step_order >= 1 |
| `rule_iq_step_2` | Business validation | - | After the parent protocol has been submitted (REVIEW), the step structure and body are not changed. Modifications after rejection/cancellation and changes after approval are recorded as a new test revision and its child steps. |

#### Business Rules

Step completion status and attached evidence are not design values of this table but per-execution-attempt records in iq_step_execution.

[↑ Back to top](#top)

---

<a id="table-iq_execution"></a>
### 49. IQ Test Execution (`iq_execution`)

| Item | Definition |
|---|---|
| Description | Manages the actual result, judgment, execution signature and result approval for each execution attempt of an IQ test revision |
| Primary Key | `execution_id` |
| Main References (FK) | `iq_item_id, executed_by, execution_signature_id, abort_signature_id, result_workflow_id, created_by, updated_by, system_baseline_id` |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 782 | Execution ID | `execution_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Unique identifier of this row | `00000000-0000-0000-0000-000000000001` |
| 783 | Executed Protocol Revision ID | `iq_item_id` | `uuid` | N | Y | `iq_item.iq_item_id` | Y | - | N | Y | N | Y | References iq_item.iq_item_id | `00000000-0000-0000-0000-000000000001` |
| 784 | Execution Attempt | `attempt_no` | `integer` | N | N | - | Y | `1` | N | N | N | Y | 1 for the first execution, 2 or greater for re-execution. The re-execution count on the screen is attempt_no - 1. | `1` |
| 785 | Result Correction Number | `record_revision` | `integer` | N | N | - | Y | `1` | N | N | N | Y | Sequence number in the correction history of results of the same attempt. Distinct from re-execution. | `1` |
| 786 | Is Current Result Correction | `is_current_revision` | `boolean` | N | N | - | Y | `TRUE` | N | N | N | Y | Whether this is the currently valid result record for the same test revision and attempt. Result correction rows that are being drafted or cancelled are FALSE; the value is switched when the correction is finalized as RECORDED. | `TRUE` |
| 787 | Actual Result | `actual_result` | `text` | N | N | - | N | - | N | N | N | Y | Actual result entered on the screen. Required when registering the judgment result. | - |
| 788 | Execution Judgment | `qualification_result` | `varchar(20)` | N | N | - | N | - | N | N | N | Y | PASS, FAIL, NA (not applicable). Not executed is represented as NULL; distinct from the approval status. | `PASS` |
| 789 | Execution Date | `performed_on` | `date` | N | N | - | N | - | N | N | N | Y | Date (Korean date) on which the result was electronically signed. Set by the server from executed_at and not entered by the user. The completion time of each step is kept in iq_step_execution.confirmed_at. | `2026-09-16` |
| 790 | Executed By | `executed_by` | `uuid` | N | Y | `app_user.user_id` | N | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |
| 791 | Result Recorded At | `executed_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Time the judgment result was registered via electronic signature. | `2026-09-01T00:00:00Z` |
| 792 | Execution Signature ID | `execution_signature_id` | `uuid` | N | Y | `electronic_signature.signature_id` | N | - | N | Y | N | Y | Electronic signature entered when registering the execution result. The password is not stored. | `00000000-0000-0000-0000-000000000001` |
| 793 | Execution Progress Status | `execution_status` | `varchar(20)` | N | N | - | Y | `'IN_PROGRESS'` | N | N | N | Y | IN_PROGRESS (performing steps / entering results), RECORDED (judgment result registered), ABORTED (aborted without registering a result; for a result correction row, cancellation of the in-progress correction). Deviations and final approval are managed separately. | `IN_PROGRESS` |
| 794 | Result Approval Status | `record_status` | `varchar(20)` | N | N | - | Y | `'DRAFT'` | N | N | N | Y | DRAFT (being drafted), REVIEW (under review), APPROVAL (under approval), APPROVED (approved), REJECTED (rejected), CANCELLED (cancelled). Managed independently of the protocol approval status. A correction after rejection/cancellation is handled as a new record_revision of the same attempt_no. | `DRAFT` |
| 795 | Result Approval Workflow | `result_workflow_id` | `uuid` | N | Y | `workflow_instance.workflow_instance_id` | N | - | N | Y | N | Y | Final result review and approval route for this attempt and result correction. | `00000000-0000-0000-0000-000000000001` |
| 796 | Result Approval Version | `approval_version` | `varchar(20)` | N | N | - | N | - | N | N | N | Y | Display version of the finally approved test result. Increased as ver1, ver2 and so on each time a result is finally approved. Distinct from the protocol version. | `ver1` |
| 797 | Deviation Reason | `deviation_reason` | `text` | N | N | - | N | - | N | N | N | Y | Deviation reason as entered at the time the FAIL result was registered. | - |
| 798 | Immediate Action | `immediate_action` | `text` | N | N | - | N | - | N | N | N | Y | Immediate action as entered at the time the FAIL result was registered. | - |
| 799 | Result Correction Reason | `revision_reason` | `text` | N | N | - | N | - | N | N | N | Y | Reason for correcting the result when record_revision is incremented. | - |
| 800 | Abort Reason | `abort_reason` | `text` | N | N | - | N | - | N | N | N | Y | Reason for aborting the execution without registering a result, or for cancelling an in-progress result correction (ABORTED). Required for ABORTED | - |
| 801 | Abort Signature ID | `abort_signature_id` | `uuid` | N | Y | `electronic_signature.signature_id` | N | - | N | Y | N | Y | Electronic signature entered by the assignee after confirming the abort reason when aborting the execution or cancelling a result correction (signature_action=ABORT; the signature target is this execution_id). Distinct from the result registration signature (execution_signature_id); required for ABORTED | `00000000-0000-0000-0000-000000000001` |
| 802 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Created At | `2026-09-01T00:00:00Z` |
| 803 | Created By | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |
| 804 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Updated At | `2026-09-01T00:00:00Z` |
| 805 | Updated By | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |
| 806 | Validation Baseline at Execution | `system_baseline_id` | `uuid` | N | Y | `project_system_baseline.baseline_id` | N | - | N | Y | N | Y | Fixes the project's current baseline at the start of execution. Required before result registration and signing; not overwritten by later changes to the project baseline. | - |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `uq_iq_execution_1` | UNIQUE | `iq_item_id, attempt_no, record_revision` | UNIQUE(iq_item_id, attempt_no, record_revision) |
| `rule_iq_execution_1` | Business validation | `iq_item_id, attempt_no, record_revision, is_current_revision` | attempt_no / record_revision >= 1. At most 1 row with is_current_revision = TRUE per test revision and attempt (enforced by uq_iq_execution_current) |
| `rule_iq_execution_2` | Business validation | `actual_result, qualification_result, performed_on, executed_by, executed_at, execution_signature_id` | Execution is allowed only on an approved protocol. On transition to RECORDED, all steps must be completed, and actual_result / qualification_result / performed_on / executed_by / executed_at / execution_signature_id are required. |
| `rule_iq_execution_3` | Business validation | `qualification_result, deviation_reason, immediate_action` | If qualification_result = FAIL, deviation_reason and immediate_action are required. If there is no unclosed deviation (deviation_status<>'CLOSED') for the same logical test (item_key), a new deviation is created with source_entity_id = this execution_id. If there is an ongoing deviation (a FAIL in a re-execution under an approved action), no new deviation is created; instead, a deviation_action_round with the next round_number is created for that deviation, with failed_execution_id = this execution_id. Deviation status transitions follow rule_deviation_9. |
| `rule_iq_execution_4` | Business validation | - | A re-execution retains the existing results, step completions and evidence, and starts with a new attempt_no. If there is an unclosed deviation for the same logical test, a new attempt_no can be started only as a re-execution for that deviation, and deviation_status must be RERUN_ALLOWED and the rerun_execution_id of the current action round (current_action_round_id) must be empty. While a closure-without-re-execution revision (closure_kind=CLOSE) is submitted (REVIEW/APPROVAL), no re-execution is started, and when a re-execution starts, a closure-without-re-execution revision that has not been submitted (DRAFT) is closed as CANCELLED. A result correction within the same attempt increments record_revision and does not overwrite previous approval records. |
| `rule_iq_execution_5` | Business validation | - | A result approval is submitted after protocol approval and execution result registration (RECORDED), and cannot be submitted while the test has an open deviation. After all deviations are closed, only the last valid result of the test is submitted and approved, and FAIL results of earlier attempts are not approved separately. While a result approval is in progress (REVIEW/APPROVAL), no result correction or new execution of the test is started. Prerequisites on the deviation side follow rule_deviation_4. |
| `ck_iq_execution_baseline` | CHECK | `execution_status, system_baseline_id` | CHECK (execution_status <> 'RECORDED' OR system_baseline_id IS NOT NULL) |
| `rule_iq_execution_6` | Business validation | `qualification_result, record_revision` | Result correction within the same attempt_no (record_revision incremented): if the pre-correction result is a FAIL already linked to a deviation or action round, no new deviation or new round is created even if the corrected result is FAIL; the existing link is kept and the judgment is looked up from the latest valid correction. If a result that was PASS or NA before correction becomes FAIL through correction, it is handled according to rule_iq_execution_3. Even if a FAIL is corrected to PASS, the linked deviation and the already-created action rounds are left as they are, and the deviation is closed through the deviation procedure, e.g. closure without re-execution (rule_deviation_5) after approval of that round. While a completion report approval workflow is in progress, re-execution results are not corrected. |
| `ck_iq_execution_result` | CHECK | `qualification_result` | CHECK (qualification_result IS NULL OR qualification_result IN ('PASS','FAIL','NA')) |
| `ck_iq_execution_record_status` | CHECK | `record_status` | CHECK (record_status IN ('DRAFT','REVIEW','APPROVAL','APPROVED','REJECTED','CANCELLED')) |
| `rule_iq_execution_7` | Business validation | `qualification_result` | Re-execution results for an unclosed deviation are registered only as PASS or FAIL (NA not allowed). If the test is judged not applicable during re-execution, the re-execution is aborted (rule_iq_execution_8), then the deviation is closed without re-execution (rule_deviation_5), and the rationale is recorded in the closure reason. |
| `rule_iq_execution_8` | Business validation | `execution_status, abort_reason` | If the initial execution row (record_revision=1) is IN_PROGRESS, it can be aborted (ABORTED) without registering a result. Cancellation of a result correction row (record_revision≥2) follows rule_iq_execution_9. abort_reason and an abort electronic signature (abort_signature_id, signature_action=ABORT) are required, and the user who aborted and the abort time are the signer_id and signed_at of that signature. After the abort, this row and its step executions and evidence are not modified. An ABORTED execution is not subject to result approval, and the next execution starts with a new attempt_no. If the aborted execution was a re-execution for a deviation, the rerun_execution_id links on the current action round and the deviation are cleared in the same transaction, and deviation_status remains RERUN_ALLOWED. |
| `rule_iq_execution_9` | Business validation | `record_revision, is_current_revision, execution_status` | A result correction row (record_revision≥2) can be created only when the currently valid result of the same attempt_no is RECORDED, and there can be at most 1 in-progress correction row per attempt_no. While the same logical test has a deviation that is not closed, only the results of that deviation's original failed attempt and its re-execution attempts can be corrected. The correction row is created as IN_PROGRESS with is_current_revision=FALSE, and the previous row remains the currently valid result in the meantime. In the transaction that finalizes the correction row as RECORDED (correction signature), the correction row is set to TRUE and the previous row to FALSE, and the deviation handling of rule_iq_execution_6 is performed together; if the corrected result is the latest re-execution (same attempt_no) of a deviation that is not closed, deviation.rerun_execution_id is also updated to the correction row. If the linked deviation is already closed (CLOSED), rerun_execution_id is not changed and the result reference at closure is preserved, and if a result that was PASS/NA before the correction becomes FAIL through the correction, it is handled as a new deviation under rule_iq_execution_3. If an in-progress correction is cancelled, the correction row is closed as ABORTED (abort_reason and the abort electronic signature abort_signature_id required) and keeps is_current_revision=FALSE; the previous row, the re-execution link and the deviation status are not changed. To correct again, create the next record_revision. |
| `ck_iq_execution_status` | CHECK | `execution_status` | CHECK (execution_status IN ('IN_PROGRESS','RECORDED','ABORTED')) |
| `ck_iq_execution_abort` | CHECK | `execution_status, abort_reason, abort_signature_id, execution_signature_id` | CHECK (execution_status <> 'ABORTED' OR (abort_reason IS NOT NULL AND abort_signature_id IS NOT NULL AND execution_signature_id IS NULL)) |
| `uq_iq_execution_current` | UNIQUE | `iq_item_id, attempt_no, is_current_revision` | UNIQUE (iq_item_id, attempt_no) WHERE is_current_revision=TRUE |
| `ck_iq_execution_revision_reason` | CHECK | `record_revision, revision_reason` | CHECK (record_revision = 1 OR (revision_reason IS NOT NULL AND length(trim(revision_reason)) > 0)) |

#### Business Rules

Evidence for the test as a whole is linked through evidence_link with IQ_EXECUTION as the target. Electronic signatures target this execution_id, and a new signature is obtained after a result correction. Signatures for result registration and correction finalization are linked to execution_signature_id (EXECUTE), and signatures for execution abort and correction cancellation to abort_signature_id (ABORT).

system_baseline_id must belong to the same project as the test. The validity of the protocol approval and prerequisites is validated against the baseline adopted at the start of execution. A re-execution links the baseline current at that time to the new execution record, and the baselines of past executions are kept. A result correction is recorded as a new record_revision of the same logical test and attempt_no and keeps the baseline of the original execution.

[↑ Back to top](#top)

---

<a id="table-iq_step_execution"></a>
### 50. IQ Step Execution (`iq_step_execution`)

| Item | Definition |
|---|---|
| Description | Unit that records step completion status and links step evidence for an IQ execution attempt |
| Primary Key | `step_execution_id` |
| Main References (FK) | `execution_id, step_id, confirmed_by, created_by, updated_by` |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 807 | Step Execution ID | `step_execution_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Unique identifier of this row | `00000000-0000-0000-0000-000000000001` |
| 808 | Execution ID | `execution_id` | `uuid` | N | Y | `iq_execution.execution_id` | Y | - | N | Y | N | Y | References iq_execution.execution_id | `00000000-0000-0000-0000-000000000001` |
| 809 | Step ID | `step_id` | `uuid` | N | Y | `iq_step.step_id` | Y | - | N | Y | N | Y | References iq_step.step_id | `00000000-0000-0000-0000-000000000001` |
| 810 | Step Completed | `is_confirmed` | `boolean` | N | N | - | Y | `FALSE` | N | N | N | Y | Complete/cancel value of the detailed step on the screen. | `FALSE` |
| 811 | Completed By | `confirmed_by` | `uuid` | N | Y | `app_user.user_id` | N | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |
| 812 | Completed At | `confirmed_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Time the step was marked as completed. | `2026-09-01T00:00:00Z` |
| 813 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Created At | `2026-09-01T00:00:00Z` |
| 814 | Created By | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |
| 815 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Updated At | `2026-09-01T00:00:00Z` |
| 816 | Updated By | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `uq_iq_step_execution_1` | UNIQUE | `execution_id, step_id` | UNIQUE(execution_id, step_id) |
| `rule_iq_step_execution_1` | Business validation | `execution_id, step_id` | The step and the execution must belong to the same protocol revision |
| `rule_iq_step_execution_2` | Business validation | `is_confirmed, confirmed_by, confirmed_at` | If is_confirmed = TRUE, confirmed_by and confirmed_at are required. After the result is recorded, completion/cancellation and evidence changes are locked and past records are preserved. |

#### Business Rules

Step attachment files are linked via evidence_link with IQ_STEP_EXECUTION / step_execution_id. On re-execution, new step execution rows are created. When a result correction row is created, the step completion values of the previous valid result are copied to new step execution rows of the correction row, evidence is re-linked with the existing file_id, and the step records of the original row are not changed.

[↑ Back to top](#top)

---

## OQ

<a id="table-oq_assessment"></a>
### 51. Operational Qualification Assessment (`oq_assessment`)

| Item | Definition |
|---|---|
| Description | Per-project OQ test set and document revision information. Distinguishes the approval status of the protocol from that of the execution results. |
| Primary Key | `oq_id` |
| Main References (FK) | `project_id, created_by, updated_by` |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 817 | OQ ID | `oq_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | OQ assessment document identifier (PK) | `00000000-0000-0000-0000-000000000001` |
| 818 | Project ID | `project_id` | `uuid` | N | Y | `validation_project.project_id` | Y | - | N | Y | N | Y | Associated Validation project ID | `00000000-0000-0000-0000-000000000001` |
| 819 | OQ Number | `oq_no` | `varchar(50)` | N | N | - | Y | - | N | N | N | Y | OQ document number. Revision rows of the same document keep the same number. | `OQ-VP-SYS-010-20260529` |
| 820 | Document Title | `title` | `varchar(255)` | N | N | - | Y | - | N | N | N | Y | Title of the operational qualification assessment document | `Operational Qualification` |
| 821 | Document Display Version | `version` | `varchar(20)` | N | N | - | Y | - | N | N | N | Y | Display version of the OQ assessment document. Follows the result document (RECORD) version at the time the assessment revision is created, and does not change when only the body is revised (e.g. v1.0, v1.1) | `v1.0` |
| 822 | Revision Number | `revision_number` | `integer` | N | N | - | Y | - | N | N | N | Y | Revision number of the OQ assessment document (e.g. 1, 2, 3...) | `1` |
| 823 | Revision Reason | `revision_reason` | `text` | N | N | - | N | - | N | N | N | Y | Reason for the initial creation or revision of the OQ assessment document | `Initial creation` |
| 824 | Is Current Version | `is_current_version` | `boolean` | N | N | - | Y | `TRUE` | N | Y | N | Y | Whether this is the currently active, latest version of the OQ assessment document (TRUE/FALSE) | `TRUE` |
| 825 | Protocol Status | `protocol_status` | `varchar(20)` | N | N | - | Y | `'DRAFT'` | N | Y | N | Y | OQ protocol approval summary. DRAFT (being drafted), REVIEW (under review), APPROVAL (under approval), APPROVED (approved), REJECTED (rejected). A display value derived from the statuses of the child rows in the composition using the aggregation rule in the business rules; it is not bulk-written to the child rows. Since the header is not subject to the approval workflow, it has no CANCELLED value. | `DRAFT` |
| 826 | Record Status | `record_status` | `varchar(20)` | N | N | - | Y | `'DRAFT'` | N | Y | N | Y | OQ execution result approval summary. DRAFT (being drafted), REVIEW (under review), APPROVAL (under approval), APPROVED (approved), REJECTED (rejected). A display value derived from the statuses of the child rows in the composition using the aggregation rule in the business rules; it is not bulk-written to the child rows. Since the header is not subject to the approval workflow, it has no CANCELLED value. | `DRAFT` |
| 827 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Record creation time (UTC) | `2026-08-26T00:00:00Z` |
| 828 | Author ID | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | OQ author identifier | `00000000-0000-0000-0000-000000000001` |
| 829 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Record last update time (UTC) | `2026-08-26T00:00:00Z` |
| 830 | Updated By ID | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | OQ updater identifier | `00000000-0000-0000-0000-000000000001` |
| 831 | Deleted At | `deleted_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Soft-deletion time. An assessment revision cannot be deleted if its composition (item_revision_refs) contains a test revision with a submission history, or if it is referenced by a submitted document or an electronic signature (rule_oq_assessment_3) | `2026-09-01T00:00:00Z` |
| 832 | Test Composition per Assessment Revision | `item_revision_refs` | `jsonb` | N | N | - | Y | `'[]'::jsonb` | N | N | N | Y | [{table_name:"oq_item",record_id,version,sort_order}] array. Identifies the full test composition and order of this assessment revision; PKs of unchanged tests from the previous assessment revision may be reused. | - |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `uq_oq_assessment_1` | UNIQUE | `project_id, oq_no, revision_number` | UNIQUE(project_id, oq_no, revision_number) |
| `rule_oq_assessment_1` | Business validation | `project_id, oq_no, revision_number, is_current_version` | At most 1 row with is_current_version = TRUE per document |
| `rule_oq_assessment_2` | Business validation | - | Document revisions are distinct from test item revisions. The approval summary on the document screen is derived from the child protocols and execution results. |
| `uq_oq_assessment_current` | UNIQUE | `project_id, oq_no` | UNIQUE (project_id, oq_no) WHERE is_current_version=TRUE |
| `rule_oq_assessment_3` | Business validation | `deleted_at` | deleted_at cannot be set if the composition (item_revision_refs) of the assessment revision contains a test revision with a submission history, or if the source_refs of a submitted deliverable_revision or an electronic signature references this assessment revision. |
| `ck_oq_assessment_protocol_status` | CHECK | `protocol_status` | CHECK (protocol_status IN ('DRAFT','REVIEW','APPROVAL','APPROVED','REJECTED')) |
| `ck_oq_assessment_record_status` | CHECK | `record_status` | CHECK (record_status IN ('DRAFT','REVIEW','APPROVAL','APPROVED','REJECTED')) |
| `ck_oq_assessment_revision_reason` | CHECK | `revision_number, revision_reason` | CHECK (revision_number = 1 OR (revision_reason IS NOT NULL AND length(trim(revision_reason)) > 0)) |

#### Business Rules

Manages the test list, protocol approval, result approval and document generation information. The document body is managed in deliverable_document / deliverable_revision / deliverable_section.

When only the deliverable title, body or output format changes, only a new deliverable_revision is created, and the assessment row and test items are kept. When the assessment scope, parent business information or test composition changes, a new assessment revision row is created and the full composition at that point is fixed in item_revision_refs. Unchanged test items re-reference the same PK and version; they are not duplicated and their parent FK is not moved. A new revision row that keeps the same item_key is created only for items whose test protocol content has changed, and it is included in the new composition.

The entries of the composition are actual revisions of oq_item and must belong to the same project and OQ phase. The original parent assessment of the item must have the same oq_no as this assessment. A composition must not include different revisions of the same item_key, and duplicate record_id or sort_order values are also prohibited. The composition is the full list including the sort order and is locked when a given document is first submitted. An assessment composition referenced by a submitted document or a past signature is not modified or deleted. Rows that are not in the composition are not automatically included based solely on their original parent FK. The protocol and result approval summaries are derived from the items and executions belonging to that composition. The aggregation targets are the test revisions referenced by the composition (item_revision_refs) whose item_key has not been disposed (it is disposed if any revision of the same item_key has is_disposed=TRUE). protocol_status uses the protocol_status of each test revision; record_status uses, for each test revision, the record_status of the valid result (is_current_revision=TRUE) of the last attempt_no whose initial execution row (record_revision=1) was not aborted (ABORTED), and a test revision with no execution is treated as DRAFT. If any one is REJECTED, REJECTED is displayed; otherwise, treating CANCELLED as DRAFT, the least advanced status among DRAFT < REVIEW < APPROVAL < APPROVED is displayed. If there are no aggregation targets, the status is DRAFT.

[↑ Back to top](#top)

---

<a id="table-oq_item"></a>
### 52. OQ Detailed Test Item (`oq_item`)

| Item | Definition |
|---|---|
| Description | Manages the protocol revisions, content, acceptance criteria and registration source of OQ test items |
| Primary Key | `oq_item_id` |
| Main References (FK) | `oq_id, created_by, updated_by, source_library_id, protocol_workflow_id, disposal_workflow_id, disposal_signature_id, disposed_by` |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 833 | OQ Item ID | `oq_item_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | PK of a specific protocol revision row of an OQ test item. item_key stays the same across revisions. | `00000000-0000-0000-0000-000000000001` |
| 834 | OQ ID | `oq_id` | `uuid` | N | Y | `oq_assessment.oq_id` | Y | - | N | Y | N | Y | The parent assessment revision in which this logical test was first registered. Subsequent item revisions keep the same original parent. The actual composition of each assessment revision is looked up in item_revision_refs. | `00000000-0000-0000-0000-000000000001` |
| 835 | Test Item Logical ID | `item_key` | `uuid` | N | N | - | Y | `gen_random_uuid()` | N | Y | N | Y | Identifier that groups multiple revisions of the same test item. Issued once for a new item and kept on revision. | `00000000-0000-0000-0000-000000000001` |
| 836 | Test ID | `test_id` | `varchar(50)` | N | N | - | Y | - | N | N | N | Y | Test display ID on the screen, issued at registration in the format OQ-T-{sequence} (e.g. OQ-T-001). Keeps the same value across revisions of the same item; duplicates between different item_keys within a project are prohibited. | `OQ-T-001` |
| 837 | Test Case | `test_case` | `varchar(255)` | N | N | - | Y | - | N | N | N | Y | Test item title on the screen. Not a separate classification value. | `Audit Trail` |
| 838 | Test Description | `test_description` | `text` | N | N | - | Y | - | N | N | N | Y | Detailed procedure for performing the test verification | `Audit trail automatically generated when user data is changed` |
| 839 | Expected Result | `expected_result` | `text` | N | N | - | N | - | N | N | N | Y | Kept to preserve earlier records. The expected result is no longer entered, and new tests store NULL | `Before/after values, user, date/time and IP recorded` |
| 840 | Protocol Status | `protocol_status` | `varchar(20)` | N | N | - | Y | `'DRAFT'` | N | N | N | Y | DRAFT (being drafted), REVIEW (under review), APPROVAL (under approval), APPROVED (approved), REJECTED (rejected), CANCELLED (cancelled). Independent approval status of this test revision; not overwritten by the parent document status. | `DRAFT` |
| 841 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Record creation time (UTC) | `2026-08-26T00:00:00Z` |
| 842 | Author ID | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | Item author identifier | `00000000-0000-0000-0000-000000000001` |
| 843 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Record last update time (UTC) | `2026-08-26T00:00:00Z` |
| 844 | Updated By ID | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | Item updater identifier | `00000000-0000-0000-0000-000000000001` |
| 845 | Deleted At | `deleted_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Deletion time of an unapproved draft. Only DRAFT revisions with no submission history can be deleted; an item with an approval history (an APPROVED revision exists for the same item_key) is handled by disposal (is_disposed, rule_oq_item_7) instead of deletion | `2026-09-01T00:00:00Z` |
| 846 | Protocol Version | `version` | `varchar(20)` | N | N | - | Y | `'ver1'` | N | N | N | Y | Protocol revision version displayed on the screen. | `ver1` |
| 847 | Revision Number | `revision_number` | `integer` | N | N | - | Y | `1` | N | N | N | Y | Revision number within the item_key. 1 or greater. | `1` |
| 848 | Revision Reason | `revision_reason` | `text` | N | N | - | N | - | N | N | N | Y | Reason for change entered when revising an approved protocol. If the test plan is revised automatically because of a revision in an earlier stage, the server records a system message. | - |
| 849 | Is Current Revision | `is_current_version` | `boolean` | N | N | - | Y | `TRUE` | N | N | N | Y | Whether this is the current working revision of the same item_key. Independent of whether it is the approved version. | `TRUE` |
| 850 | Acceptance Criteria | `acceptance_criteria` | `text` | N | N | - | Y | - | N | N | N | Y | Acceptance criteria on the screen. Distinct from expected_result (expected result). | `Matches the approved specification` |
| 851 | Registration Source | `source_type` | `varchar(30)` | N | N | - | Y | `'MANUAL'` | N | N | N | Y | MANUAL (manual entry), LIBRARY (library), SYSTEM_PACKAGE (system package), AI_DRAFT (AI draft). Same codes as requirement / fra_item.source_type | `MANUAL` |
| 852 | Source Library ID | `source_library_id` | `uuid` | N | Y | `library_item.library_id` | N | - | N | Y | N | Y | The source library item when registered from the library or a system package. The test content is copied at registration and managed independently thereafter. | `00000000-0000-0000-0000-000000000001` |
| 853 | Source Package Code | `source_package_code` | `varchar(50)` | N | N | - | N | - | N | N | N | Y | Package code when registered from a system package. Stores the system's sub category code. | `C7-2-1` |
| 854 | Source Package Version | `source_package_version` | `varchar(20)` | N | N | - | N | - | N | N | N | Y | Package version selected at registration. Left empty for now because system packages have no version. | - |
| 855 | Source Template Code | `source_template_code` | `varchar(50)` | N | N | - | N | - | N | N | N | Y | Test template code selected within the package. | `OQ-PKG-001` |
| 856 | Item Approval Number | `approval_number` | `varchar(50)` | N | N | - | N | - | N | N | N | Y | Issued when the test's final result is approved and displayed as the item number on the screen. The same logical item number is kept on revision. | `OQ-001` |
| 857 | Protocol Approval Workflow | `protocol_workflow_id` | `uuid` | N | Y | `workflow_instance.workflow_instance_id` | N | - | N | Y | N | Y | Authoring/review/approval route and history for this protocol revision. | `00000000-0000-0000-0000-000000000001` |
| 858 | Disposal Reason | `disposal_reason` | `text` | N | N | - | N | - | N | N | N | Y | Reason entered in the disposal approval on the screen. Required when disposal is completed. | - |
| 859 | Disposal Approval Workflow ID | `disposal_workflow_id` | `uuid` | N | Y | `workflow_instance.workflow_instance_id` | N | - | N | Y | N | Y | Disposal approval workflow (approval_scope=DISPOSAL). Disposal is completed by the final approval of this approval workflow | `00000000-0000-0000-0000-000000000001` |
| 860 | Disposal Approval Signature | `disposal_signature_id` | `uuid` | N | Y | `electronic_signature.signature_id` | N | - | N | Y | N | Y | Final approval electronic signature of the disposal approval workflow (disposal_workflow_id). | `00000000-0000-0000-0000-000000000001` |
| 861 | Is Disposed | `is_disposed` | `boolean` | N | N | - | Y | `FALSE` | N | N | N | Y | Disposal status on the screen. Disposed items are excluded from new executions and aggregation; existing records are preserved. | `FALSE` |
| 862 | Disposed By | `disposed_by` | `uuid` | N | Y | `app_user.user_id` | N | - | N | Y | N | Y | Final approver of the disposal approval workflow | `00000000-0000-0000-0000-000000000001` |
| 863 | Disposed At | `disposed_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Final approval time of the disposal approval workflow. | `2026-09-01T00:00:00Z` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `uq_oq_item_1` | UNIQUE | `item_key, revision_number` | UNIQUE(item_key, revision_number) |
| `ck_oq_item_revision_number` | CHECK | `revision_number` | CHECK (revision_number >= 1) |
| `rule_oq_item_1` | Business validation | `item_key, revision_number, is_current_version` | The same item_key belongs to the same project and OQ phase. At most 1 row with is_current_version = TRUE per item_key |
| `rule_oq_item_2` | Business validation | - | protocol_status is DRAFT (being drafted), REVIEW (under review), APPROVAL (under approval), APPROVED (approved), REJECTED (rejected), CANCELLED (cancelled). The protocol and steps are not modified directly after submission (REVIEW); modifications after rejection/cancellation and changes after approval are handled as a new revision row. |
| `rule_oq_item_3` | Business validation | - | approval_number is the number issued when the final result of the logical item is approved, and is kept even when the revision changes. Approval and disposal signatures are preserved in the workflow_instance / approval_action / electronic_signature records that target the item revision. The same approval number is not assigned to different logical items within the same project. |
| `rule_oq_item_4` | Business validation | `source_library_id, source_package_code, source_template_code` | For LIBRARY registration, source_library_id is required. For SYSTEM_PACKAGE registration, source_package_code / source_template_code are required. |
| `rule_oq_item_5` | Business validation | - | Links to multiple URSs are managed in traceability_link as REQUIREMENT → OQ_ITEM / VERIFIED_BY. |
| `rule_oq_item_6` | Business validation | - | A test whose registration source is LIBRARY or SYSTEM_PACKAGE requires at least 1 linked URS revision, while a directly registered (MANUAL) or AI draft (AI_DRAFT) test can be registered and approved without a URS. The URS link (where required) and at least 1 detailed step with non-empty content are checked when the protocol (PROTOCOL) is submitted, not at registration. |
| `rule_oq_item_7` | Business validation | `disposal_reason, disposal_workflow_id, disposal_signature_id, is_disposed, disposed_by, disposed_at` | For disposal, a user with disposal permission enters a reason and submits a disposal approval workflow (approval_scope=DISPOSAL), and disposal is completed by its final approval. If is_disposed = TRUE, disposal_reason, disposal_workflow_id, disposal_signature_id, disposed_by and disposed_at are required, and disposal_signature_id / disposed_by / disposed_at must match the final approval signature, approver and time of that approval workflow. |
| `ck_oq_item_disposal` | CHECK | `is_disposed, disposal_reason, disposal_workflow_id, disposal_signature_id, disposed_by, disposed_at` | CHECK (is_disposed = FALSE OR (disposal_reason IS NOT NULL AND length(trim(disposal_reason)) > 0 AND disposal_workflow_id IS NOT NULL AND disposal_signature_id IS NOT NULL AND disposed_by IS NOT NULL AND disposed_at IS NOT NULL)) |
| `rule_oq_item_8` | Business validation | - | Disposal is recorded as is_disposed=TRUE on the revision targeted by the disposal approval and applies to the active status of the whole item_key, and past approval records are preserved. Adding the disposal status, reason and signature metadata is distinct from a revision that modifies the approved test body or steps, and the originally approved content is not changed. |
| `uq_oq_item_current` | UNIQUE | `item_key` | UNIQUE (item_key) WHERE is_current_version=TRUE |
| `rule_oq_item_9` | Business validation | `deleted_at` | deleted_at can only be set on DRAFT revisions with no submission history. If an APPROVED revision exists for the same item_key, the item cannot be deleted, and discontinuing its use is handled by disposal (is_disposed, rule_oq_item_7). |
| `ck_oq_item_source` | CHECK | `source_type` | CHECK (source_type IN ('MANUAL','LIBRARY','SYSTEM_PACKAGE','AI_DRAFT')) |
| `ck_oq_item_protocol_status` | CHECK | `protocol_status` | CHECK (protocol_status IN ('DRAFT','REVIEW','APPROVAL','APPROVED','REJECTED','CANCELLED')) |
| `ck_oq_item_revision_reason` | CHECK | `revision_number, revision_reason` | CHECK (revision_number = 1 OR (revision_reason IS NOT NULL AND length(trim(revision_reason)) > 0)) |

#### Business Rules

The test content is stored in test_description and the acceptance criteria in acceptance_criteria. expected_result is kept to preserve earlier records. The repeating step rows are managed in oq_step, and actual results, signatures and re-execution history in oq_execution.

All revisions of the same item_key belong to the same project. The item numbers approval_number and test_id are kept in subsequent revisions once first assigned. For items whose number is assigned on approval, an unapproved draft allows NULL. A number is not reused for a different logical key in the same project and the same table, and is not reassigned to another item even after disposal. Number issuance and revision creation are serialized with a concurrency lock on the project and the logical item, and the duplication, project-membership and number-retention conditions are validated in the same transaction.

[↑ Back to top](#top)

---

<a id="table-oq_step"></a>
### 53. OQ Test Step (`oq_step`)

| Item | Definition |
|---|---|
| Description | Ordered detailed steps included in an OQ protocol revision |
| Primary Key | `step_id` |
| Main References (FK) | `oq_item_id, created_by, updated_by` |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 864 | Step ID | `step_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Unique identifier of this row | `00000000-0000-0000-0000-000000000001` |
| 865 | Test Revision ID | `oq_item_id` | `uuid` | N | Y | `oq_item.oq_item_id` | Y | - | N | Y | N | Y | References oq_item.oq_item_id | `00000000-0000-0000-0000-000000000001` |
| 866 | Step Order | `step_order` | `integer` | N | N | - | Y | - | N | N | N | Y | Display order of the detailed step on the screen. 1 or greater. | `1` |
| 867 | Step Content | `instruction` | `text` | N | N | - | Y | - | N | N | N | Y | Step body text that is added, edited and deleted on the screen. | - |
| 868 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Created At | `2026-09-01T00:00:00Z` |
| 869 | Created By | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |
| 870 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Updated At | `2026-09-01T00:00:00Z` |
| 871 | Updated By | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `uq_oq_step_1` | UNIQUE | `oq_item_id, step_order` | UNIQUE(oq_item_id, step_order) |
| `rule_oq_step_1` | Business validation | `oq_item_id, step_order` | step_order >= 1 |
| `rule_oq_step_2` | Business validation | - | After the parent protocol has been submitted (REVIEW), the step structure and body are not changed. Modifications after rejection/cancellation and changes after approval are recorded as a new test revision and its child steps. |

#### Business Rules

Step completion status and attached evidence are not design values of this table but per-execution-attempt records in oq_step_execution.

[↑ Back to top](#top)

---

<a id="table-oq_execution"></a>
### 54. OQ Test Execution (`oq_execution`)

| Item | Definition |
|---|---|
| Description | Manages the actual result, judgment, execution signature and result approval for each execution attempt of an OQ test revision |
| Primary Key | `execution_id` |
| Main References (FK) | `oq_item_id, executed_by, execution_signature_id, abort_signature_id, result_workflow_id, created_by, updated_by, system_baseline_id` |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 872 | Execution ID | `execution_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Unique identifier of this row | `00000000-0000-0000-0000-000000000001` |
| 873 | Executed Protocol Revision ID | `oq_item_id` | `uuid` | N | Y | `oq_item.oq_item_id` | Y | - | N | Y | N | Y | References oq_item.oq_item_id | `00000000-0000-0000-0000-000000000001` |
| 874 | Execution Attempt | `attempt_no` | `integer` | N | N | - | Y | `1` | N | N | N | Y | 1 for the first execution, 2 or greater for re-execution. The re-execution count on the screen is attempt_no - 1. | `1` |
| 875 | Result Correction Number | `record_revision` | `integer` | N | N | - | Y | `1` | N | N | N | Y | Sequence number in the correction history of results of the same attempt. Distinct from re-execution. | `1` |
| 876 | Is Current Result Correction | `is_current_revision` | `boolean` | N | N | - | Y | `TRUE` | N | N | N | Y | Whether this is the currently valid result record for the same test revision and attempt. Result correction rows that are being drafted or cancelled are FALSE; the value is switched when the correction is finalized as RECORDED. | `TRUE` |
| 877 | Actual Result | `actual_result` | `text` | N | N | - | N | - | N | N | N | Y | Actual result entered on the screen. Required when registering the judgment result. | - |
| 878 | Execution Judgment | `qualification_result` | `varchar(20)` | N | N | - | N | - | N | N | N | Y | PASS, FAIL, NA (not applicable). Not executed is represented as NULL; distinct from the approval status. | `PASS` |
| 879 | Execution Date | `performed_on` | `date` | N | N | - | N | - | N | N | N | Y | Date (Korean date) on which the result was electronically signed. Set by the server from executed_at and not entered by the user. The completion time of each step is kept in oq_step_execution.confirmed_at. | `2026-09-16` |
| 880 | Executed By | `executed_by` | `uuid` | N | Y | `app_user.user_id` | N | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |
| 881 | Result Recorded At | `executed_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Time the judgment result was registered via electronic signature. | `2026-09-01T00:00:00Z` |
| 882 | Execution Signature ID | `execution_signature_id` | `uuid` | N | Y | `electronic_signature.signature_id` | N | - | N | Y | N | Y | Electronic signature entered when registering the execution result. The password is not stored. | `00000000-0000-0000-0000-000000000001` |
| 883 | Execution Progress Status | `execution_status` | `varchar(20)` | N | N | - | Y | `'IN_PROGRESS'` | N | N | N | Y | IN_PROGRESS (performing steps / entering results), RECORDED (judgment result registered), ABORTED (aborted without registering a result; for a result correction row, cancellation of the in-progress correction). Deviations and final approval are managed separately. | `IN_PROGRESS` |
| 884 | Result Approval Status | `record_status` | `varchar(20)` | N | N | - | Y | `'DRAFT'` | N | N | N | Y | DRAFT (being drafted), REVIEW (under review), APPROVAL (under approval), APPROVED (approved), REJECTED (rejected), CANCELLED (cancelled). Managed independently of the protocol approval status. A correction after rejection/cancellation is handled as a new record_revision of the same attempt_no. | `DRAFT` |
| 885 | Result Approval Workflow | `result_workflow_id` | `uuid` | N | Y | `workflow_instance.workflow_instance_id` | N | - | N | Y | N | Y | Final result review and approval route for this attempt and result correction. | `00000000-0000-0000-0000-000000000001` |
| 886 | Result Approval Version | `approval_version` | `varchar(20)` | N | N | - | N | - | N | N | N | Y | Display version of the finally approved test result. Increased as ver1, ver2 and so on each time a result is finally approved. Distinct from the protocol version. | `ver1` |
| 887 | Deviation Reason | `deviation_reason` | `text` | N | N | - | N | - | N | N | N | Y | Deviation reason as entered at the time the FAIL result was registered. | - |
| 888 | Immediate Action | `immediate_action` | `text` | N | N | - | N | - | N | N | N | Y | Immediate action as entered at the time the FAIL result was registered. | - |
| 889 | Result Correction Reason | `revision_reason` | `text` | N | N | - | N | - | N | N | N | Y | Reason for correcting the result when record_revision is incremented. | - |
| 890 | Abort Reason | `abort_reason` | `text` | N | N | - | N | - | N | N | N | Y | Reason for aborting the execution without registering a result, or for cancelling an in-progress result correction (ABORTED). Required for ABORTED | - |
| 891 | Abort Signature ID | `abort_signature_id` | `uuid` | N | Y | `electronic_signature.signature_id` | N | - | N | Y | N | Y | Electronic signature entered by the assignee after confirming the abort reason when aborting the execution or cancelling a result correction (signature_action=ABORT; the signature target is this execution_id). Distinct from the result registration signature (execution_signature_id); required for ABORTED | `00000000-0000-0000-0000-000000000001` |
| 892 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Created At | `2026-09-01T00:00:00Z` |
| 893 | Created By | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |
| 894 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Updated At | `2026-09-01T00:00:00Z` |
| 895 | Updated By | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |
| 896 | Validation Baseline at Execution | `system_baseline_id` | `uuid` | N | Y | `project_system_baseline.baseline_id` | N | - | N | Y | N | Y | Fixes the project's current baseline at the start of execution. Required before result registration and signing; not overwritten by later changes to the project baseline. | - |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `uq_oq_execution_1` | UNIQUE | `oq_item_id, attempt_no, record_revision` | UNIQUE(oq_item_id, attempt_no, record_revision) |
| `rule_oq_execution_1` | Business validation | `oq_item_id, attempt_no, record_revision, is_current_revision` | attempt_no / record_revision >= 1. At most 1 row with is_current_revision = TRUE per test revision and attempt (enforced by uq_oq_execution_current) |
| `rule_oq_execution_2` | Business validation | `actual_result, qualification_result, performed_on, executed_by, executed_at, execution_signature_id` | Execution is allowed only on an approved protocol. On transition to RECORDED, all steps must be completed, and actual_result / qualification_result / performed_on / executed_by / executed_at / execution_signature_id are required. |
| `rule_oq_execution_3` | Business validation | `qualification_result, deviation_reason, immediate_action` | If qualification_result = FAIL, deviation_reason and immediate_action are required. If there is no unclosed deviation (deviation_status<>'CLOSED') for the same logical test (item_key), a new deviation is created with source_entity_id = this execution_id. If there is an ongoing deviation (a FAIL in a re-execution under an approved action), no new deviation is created; instead, a deviation_action_round with the next round_number is created for that deviation, with failed_execution_id = this execution_id. Deviation status transitions follow rule_deviation_9. |
| `rule_oq_execution_4` | Business validation | - | A re-execution retains the existing results, step completions and evidence, and starts with a new attempt_no. If there is an unclosed deviation for the same logical test, a new attempt_no can be started only as a re-execution for that deviation, and deviation_status must be RERUN_ALLOWED and the rerun_execution_id of the current action round (current_action_round_id) must be empty. While a closure-without-re-execution revision (closure_kind=CLOSE) is submitted (REVIEW/APPROVAL), no re-execution is started, and when a re-execution starts, a closure-without-re-execution revision that has not been submitted (DRAFT) is closed as CANCELLED. A result correction within the same attempt increments record_revision and does not overwrite previous approval records. |
| `rule_oq_execution_5` | Business validation | - | A result approval is submitted after protocol approval and execution result registration (RECORDED), and cannot be submitted while the test has an open deviation. After all deviations are closed, only the last valid result of the test is submitted and approved, and FAIL results of earlier attempts are not approved separately. While a result approval is in progress (REVIEW/APPROVAL), no result correction or new execution of the test is started. Prerequisites on the deviation side follow rule_deviation_4. |
| `ck_oq_execution_baseline` | CHECK | `execution_status, system_baseline_id` | CHECK (execution_status <> 'RECORDED' OR system_baseline_id IS NOT NULL) |
| `rule_oq_execution_6` | Business validation | `qualification_result, record_revision` | Result correction within the same attempt_no (record_revision incremented): if the pre-correction result was a FAIL already linked to a deviation or an action round, no new deviation or new round is created even if the corrected result is FAIL; the existing link is kept and the judgment is read from the latest valid correction. If a result that was PASS or NA before correction becomes FAIL through the correction, it is handled according to rule_oq_execution_3. Even if a FAIL is corrected to PASS, the linked deviation and the already-created action round are left as they are, and the deviation is closed through the deviation process, e.g. closure without re-execution (rule_deviation_5) after that round is approved. While the completion report approval workflow is in progress, re-execution results are not corrected. |
| `ck_oq_execution_result` | CHECK | `qualification_result` | CHECK (qualification_result IS NULL OR qualification_result IN ('PASS','FAIL','NA')) |
| `ck_oq_execution_record_status` | CHECK | `record_status` | CHECK (record_status IN ('DRAFT','REVIEW','APPROVAL','APPROVED','REJECTED','CANCELLED')) |
| `rule_oq_execution_7` | Business validation | `qualification_result` | A re-execution result for an open deviation can only be recorded as PASS or FAIL (NA not allowed). If the test is judged to be not applicable during the re-execution, the re-execution is aborted (rule_oq_execution_8), the deviation is then closed without re-execution (rule_deviation_5), and the justification is recorded in the closure reason. |
| `rule_oq_execution_8` | Business validation | `execution_status, abort_reason` | If the initial execution row (record_revision=1) is IN_PROGRESS, it can be aborted (ABORTED) without recording a result. Cancellation of a result correction row (record_revision≥2) follows rule_oq_execution_9. abort_reason and an abort electronic signature (abort_signature_id, signature_action=ABORT) are required, and the person who aborted and the abort time are the signer_id and signed_at of that signature. After the abort, this row and its step executions and evidence are not modified. An ABORTED execution is not subject to result approval, and the next execution starts with a new attempt_no. If the aborted execution was a re-execution for a deviation, the rerun_execution_id links of the current action round and of the deviation are cleared in the same transaction, and deviation_status remains RERUN_ALLOWED. |
| `rule_oq_execution_9` | Business validation | `record_revision, is_current_revision, execution_status` | A result correction row (record_revision≥2) can only be created when the current valid result of the same attempt_no is RECORDED, and there can be at most 1 in-progress correction row for the same attempt_no. While the same logical test has a deviation that is not closed, only the results of that deviation's original failed attempt and its re-execution attempts can be corrected. A correction row is created as IN_PROGRESS with is_current_revision=FALSE, and in the meantime the previous row remains the current valid result. In the transaction that finalizes the correction row as RECORDED (correction signature), the correction row is set to TRUE and the previous row to FALSE, and the deviation handling of rule_oq_execution_6 is performed together; if the corrected result is the latest re-execution (same attempt_no) of a deviation that is not closed, deviation.rerun_execution_id is also updated to the correction row. If the linked deviation is already closed (CLOSED), rerun_execution_id is not changed and the result reference at closure is preserved, and if a result that was PASS/NA before the correction becomes FAIL through the correction, it is handled as a new deviation under rule_oq_execution_3. If an in-progress correction is cancelled, the correction row is closed as ABORTED (abort_reason and the abort electronic signature abort_signature_id are required) and keeps is_current_revision=FALSE; the previous row, the re-execution link and the deviation status are not changed. To correct again, the next record_revision is created. |
| `ck_oq_execution_status` | CHECK | `execution_status` | CHECK (execution_status IN ('IN_PROGRESS','RECORDED','ABORTED')) |
| `ck_oq_execution_abort` | CHECK | `execution_status, abort_reason, abort_signature_id, execution_signature_id` | CHECK (execution_status <> 'ABORTED' OR (abort_reason IS NOT NULL AND abort_signature_id IS NOT NULL AND execution_signature_id IS NULL)) |
| `uq_oq_execution_current` | UNIQUE | `oq_item_id, attempt_no, is_current_revision` | UNIQUE (oq_item_id, attempt_no) WHERE is_current_revision=TRUE |
| `ck_oq_execution_revision_reason` | CHECK | `record_revision, revision_reason` | CHECK (record_revision = 1 OR (revision_reason IS NOT NULL AND length(trim(revision_reason)) > 0)) |

#### Business Rules

Evidence for the test as a whole is linked via evidence_link with the OQ_EXECUTION target. Electronic signatures target this execution_id, and a new signature is obtained after a result correction. Signatures for recording a result or finalizing a correction are linked to execution_signature_id (EXECUTE), and signatures for aborting an execution or cancelling a correction to abort_signature_id (ABORT).

system_baseline_id must belong to the same project as the test. The validity of the protocol approval and prerequisites is validated against the baseline adopted at the start of execution. A re-execution links the baseline current at that time to the new execution record, and the baselines of past executions are kept. A result correction is recorded as a new record_revision of the same logical test and attempt_no and keeps the baseline of the original execution.

[↑ Back to top](#top)

---

<a id="table-oq_step_execution"></a>
### 55. OQ Step Execution (`oq_step_execution`)

| Item | Definition |
|---|---|
| Description | Unit that records step completion status and links step evidence for an OQ execution attempt |
| Primary Key | `step_execution_id` |
| Main References (FK) | `execution_id, step_id, confirmed_by, created_by, updated_by` |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 897 | Step Execution ID | `step_execution_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Unique identifier of this row | `00000000-0000-0000-0000-000000000001` |
| 898 | Execution ID | `execution_id` | `uuid` | N | Y | `oq_execution.execution_id` | Y | - | N | Y | N | Y | References oq_execution.execution_id | `00000000-0000-0000-0000-000000000001` |
| 899 | Step ID | `step_id` | `uuid` | N | Y | `oq_step.step_id` | Y | - | N | Y | N | Y | References oq_step.step_id | `00000000-0000-0000-0000-000000000001` |
| 900 | Step Completed | `is_confirmed` | `boolean` | N | N | - | Y | `FALSE` | N | N | N | Y | Complete/cancel value of the detailed step on the screen. | `FALSE` |
| 901 | Completed By | `confirmed_by` | `uuid` | N | Y | `app_user.user_id` | N | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |
| 902 | Completed At | `confirmed_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Time the step was marked as completed. | `2026-09-01T00:00:00Z` |
| 903 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Created At | `2026-09-01T00:00:00Z` |
| 904 | Created By | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |
| 905 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Updated At | `2026-09-01T00:00:00Z` |
| 906 | Updated By | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `uq_oq_step_execution_1` | UNIQUE | `execution_id, step_id` | UNIQUE(execution_id, step_id) |
| `rule_oq_step_execution_1` | Business validation | `execution_id, step_id` | The step and the execution must belong to the same protocol revision |
| `rule_oq_step_execution_2` | Business validation | `is_confirmed, confirmed_by, confirmed_at` | If is_confirmed = TRUE, confirmed_by and confirmed_at are required. After the result is recorded, completion/cancellation and evidence changes are locked and past records are preserved. |

#### Business Rules

Step attachment files are linked via evidence_link with OQ_STEP_EXECUTION / step_execution_id. On re-execution, new step execution rows are created. When a result correction row is created, the step completion values of the previous valid result are copied to new step execution rows of the correction row, evidence is re-linked with the existing file_id, and the step records of the original row are not changed.

[↑ Back to top](#top)

---

## PQ

<a id="table-pq_assessment"></a>
### 56. Performance Qualification Assessment (`pq_assessment`)

| Item | Definition |
|---|---|
| Description | Per-project PQ test set and document revision information. Distinguishes the approval status of the protocol from that of the execution results. |
| Primary Key | `pq_id` |
| Main References (FK) | `project_id, created_by, updated_by` |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 907 | PQ ID | `pq_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | PQ assessment document identifier (PK) | `00000000-0000-0000-0000-000000000001` |
| 908 | Project ID | `project_id` | `uuid` | N | Y | `validation_project.project_id` | Y | - | N | Y | N | Y | Associated Validation project ID | `00000000-0000-0000-0000-000000000001` |
| 909 | PQ Number | `pq_no` | `varchar(50)` | N | N | - | Y | - | N | N | N | Y | PQ document number. Revision rows of the same document keep the same number. | `PQ-VP-SYS-008-20260422` |
| 910 | Document Title | `title` | `varchar(255)` | N | N | - | Y | - | N | N | N | Y | Title of the performance qualification assessment document | `Performance Qualification` |
| 911 | Document Display Version | `version` | `varchar(20)` | N | N | - | Y | - | N | N | N | Y | Display version of the PQ assessment document. Follows the result document (RECORD) version at the time the assessment revision is created, and does not change when only the body is revised (e.g. v1.0, v1.1) | `v1.0` |
| 912 | Revision Number | `revision_number` | `integer` | N | N | - | Y | - | N | N | N | Y | Revision number of the PQ assessment document (e.g. 1, 2, 3...) | `1` |
| 913 | Revision Reason | `revision_reason` | `text` | N | N | - | N | - | N | N | N | Y | Reason for the initial creation or revision of the PQ assessment document | `Initial creation` |
| 914 | Is Current Version | `is_current_version` | `boolean` | N | N | - | Y | `TRUE` | N | Y | N | Y | Whether this is the currently active, latest version of the PQ assessment document (TRUE/FALSE) | `TRUE` |
| 915 | Protocol Status | `protocol_status` | `varchar(20)` | N | N | - | Y | `'DRAFT'` | N | Y | N | Y | PQ protocol approval summary. DRAFT (being drafted), REVIEW (under review), APPROVAL (under approval), APPROVED (approved), REJECTED (rejected). A display value derived from the statuses of the child rows in the composition using the aggregation rule in the business rules; it is not bulk-written to the child rows. Since the header is not subject to the approval workflow, it has no CANCELLED value. | `DRAFT` |
| 916 | Record Status | `record_status` | `varchar(20)` | N | N | - | Y | `'DRAFT'` | N | Y | N | Y | PQ execution result approval summary. DRAFT (being drafted), REVIEW (under review), APPROVAL (under approval), APPROVED (approved), REJECTED (rejected). A display value derived from the statuses of the child rows in the composition using the aggregation rule in the business rules; it is not bulk-written to the child rows. Since the header is not subject to the approval workflow, it has no CANCELLED value. | `DRAFT` |
| 917 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Record creation time (UTC) | `2026-08-26T00:00:00Z` |
| 918 | Author ID | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | PQ author identifier | `00000000-0000-0000-0000-000000000001` |
| 919 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Record last update time (UTC) | `2026-08-26T00:00:00Z` |
| 920 | Updated By ID | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | PQ updater identifier | `00000000-0000-0000-0000-000000000001` |
| 921 | Deleted At | `deleted_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Soft-deletion time. An assessment revision cannot be deleted if its composition (item_revision_refs) contains a test revision with a submission history, or if it is referenced by a submitted document or an electronic signature (rule_pq_assessment_3) | `2026-09-01T00:00:00Z` |
| 922 | Test Composition per Assessment Revision | `item_revision_refs` | `jsonb` | N | N | - | Y | `'[]'::jsonb` | N | N | N | Y | [{table_name:"pq_item",record_id,version,sort_order}] array. Identifies the full test composition and order of this assessment revision; PKs of unchanged tests from the previous assessment revision may be reused. | - |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `uq_pq_assessment_1` | UNIQUE | `project_id, pq_no, revision_number` | UNIQUE(project_id, pq_no, revision_number) |
| `rule_pq_assessment_1` | Business validation | `project_id, pq_no, revision_number, is_current_version` | At most 1 row with is_current_version = TRUE per document |
| `rule_pq_assessment_2` | Business validation | - | Document revisions are distinct from test item revisions. The approval summary on the document screen is derived from the child protocols and execution results. |
| `uq_pq_assessment_current` | UNIQUE | `project_id, pq_no` | UNIQUE (project_id, pq_no) WHERE is_current_version=TRUE |
| `rule_pq_assessment_3` | Business validation | `deleted_at` | deleted_at cannot be set if the composition (item_revision_refs) of the assessment revision contains a test revision with a submission history, or if the source_refs of a submitted deliverable_revision or an electronic signature references this assessment revision. |
| `ck_pq_assessment_protocol_status` | CHECK | `protocol_status` | CHECK (protocol_status IN ('DRAFT','REVIEW','APPROVAL','APPROVED','REJECTED')) |
| `ck_pq_assessment_record_status` | CHECK | `record_status` | CHECK (record_status IN ('DRAFT','REVIEW','APPROVAL','APPROVED','REJECTED')) |
| `ck_pq_assessment_revision_reason` | CHECK | `revision_number, revision_reason` | CHECK (revision_number = 1 OR (revision_reason IS NOT NULL AND length(trim(revision_reason)) > 0)) |

#### Business Rules

Manages the test list, protocol approval, result approval and document generation information. The document body is managed in deliverable_document / deliverable_revision / deliverable_section.

When only the deliverable title, body or output format changes, only a new deliverable_revision is created, and the assessment row and test items are kept. When the assessment scope, parent business information or test composition changes, a new assessment revision row is created and the full composition at that point is fixed in item_revision_refs. Unchanged test items re-reference the same PK and version; they are not duplicated and their parent FK is not moved. A new revision row that keeps the same item_key is created only for items whose test protocol content has changed, and it is included in the new composition.

The entries of the composition are actual revisions of pq_item and must belong to the same project and PQ phase. The original parent assessment of the item must have the same pq_no as this assessment. A composition must not include different revisions of the same item_key, and duplicate record_id or sort_order values are also prohibited. The composition is the full list including the sort order and is locked when a given document is first submitted. An assessment composition referenced by a submitted document or a past signature is not modified or deleted. Rows that are not in the composition are not automatically included based solely on their original parent FK. The protocol and result approval summaries are derived from the items and executions belonging to that composition. The aggregation targets are the test revisions referenced by the composition (item_revision_refs) whose item_key has not been disposed (it is disposed if any revision of the same item_key has is_disposed=TRUE). protocol_status uses the protocol_status of each test revision; record_status uses, for each test revision, the record_status of the valid result (is_current_revision=TRUE) of the last attempt_no whose initial execution row (record_revision=1) was not aborted (ABORTED), and a test revision with no execution is treated as DRAFT. If any one is REJECTED, REJECTED is displayed; otherwise, treating CANCELLED as DRAFT, the least advanced status among DRAFT < REVIEW < APPROVAL < APPROVED is displayed. If there are no aggregation targets, the status is DRAFT.

[↑ Back to top](#top)

---

<a id="table-pq_item"></a>
### 57. PQ Detailed Test Item (`pq_item`)

| Item | Definition |
|---|---|
| Description | Manages the protocol revisions, content, acceptance criteria and registration source of PQ test items |
| Primary Key | `pq_item_id` |
| Main References (FK) | `pq_id, created_by, updated_by, source_library_id, protocol_workflow_id, disposal_workflow_id, disposal_signature_id, disposed_by` |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 923 | PQ Item ID | `pq_item_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | PK of a specific protocol revision row of a PQ test item. item_key stays the same across revisions. | `00000000-0000-0000-0000-000000000001` |
| 924 | PQ ID | `pq_id` | `uuid` | N | Y | `pq_assessment.pq_id` | Y | - | N | Y | N | Y | The parent assessment revision in which this logical test was first registered. Subsequent item revisions keep the same original parent. The actual composition of each assessment revision is looked up in item_revision_refs. | `00000000-0000-0000-0000-000000000001` |
| 925 | Test ID | `test_id` | `varchar(50)` | N | N | - | Y | - | N | N | N | Y | Test display ID on the screen, issued at registration in the format PQ-T-{sequence} (e.g. PQ-T-001). Keeps the same value across revisions of the same item; duplicates between different item_keys within a project are prohibited. | `PQ-T-001` |
| 926 | Test Case | `test_case` | `varchar(255)` | N | N | - | Y | - | N | N | N | Y | Test item title on the screen. Not a separate classification value. | `Business scenario verification` |
| 927 | Test Item Logical ID | `item_key` | `uuid` | N | N | - | Y | `gen_random_uuid()` | N | Y | N | Y | Identifier that groups multiple revisions of the same test item. Issued once for a new item and kept on revision. | `00000000-0000-0000-0000-000000000001` |
| 928 | Test Description | `test_description` | `text` | N | N | - | Y | - | N | N | N | Y | Detailed procedure for performing the PQ test verification | `Verify normal completion of the production process for 3 or more consecutive batches` |
| 929 | Expected Result | `expected_result` | `text` | N | N | - | N | - | N | N | N | Y | Kept to preserve earlier records. The expected result is no longer entered, and new tests store NULL | `All batches must be produced normally to completion in accordance with specifications` |
| 930 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Record creation time (UTC) | `2026-08-26T00:00:00Z` |
| 931 | Author ID | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | Item author identifier | `00000000-0000-0000-0000-000000000001` |
| 932 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Record last update time (UTC) | `2026-08-26T00:00:00Z` |
| 933 | Updated By ID | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | Item updater identifier | `00000000-0000-0000-0000-000000000001` |
| 934 | Deleted At | `deleted_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Deletion time of an unapproved draft. Only DRAFT revisions with no submission history can be deleted; an item with an approval history (an APPROVED revision exists for the same item_key) is handled by disposal (is_disposed, rule_pq_item_7) instead of deletion | `2026-09-01T00:00:00Z` |
| 935 | Protocol Version | `version` | `varchar(20)` | N | N | - | Y | `'ver1'` | N | N | N | Y | Protocol revision version displayed on the screen. | `ver1` |
| 936 | Revision Number | `revision_number` | `integer` | N | N | - | Y | `1` | N | N | N | Y | Revision number within the item_key. 1 or greater. | `1` |
| 937 | Revision Reason | `revision_reason` | `text` | N | N | - | N | - | N | N | N | Y | Reason for change entered when revising an approved protocol. If the test plan is revised automatically because of a revision in an earlier stage, the server records a system message. | - |
| 938 | Is Current Revision | `is_current_version` | `boolean` | N | N | - | Y | `TRUE` | N | N | N | Y | Whether this is the current working revision of the same item_key. Independent of whether it is the approved version. | `TRUE` |
| 939 | Protocol Status | `protocol_status` | `varchar(20)` | N | N | - | Y | `'DRAFT'` | N | N | N | Y | DRAFT (being drafted), REVIEW (under review), APPROVAL (under approval), APPROVED (approved), REJECTED (rejected), CANCELLED (cancelled). Independent approval status of this test revision; not overwritten by the parent document status. | `DRAFT` |
| 940 | Acceptance Criteria | `acceptance_criteria` | `text` | N | N | - | Y | - | N | N | N | Y | Acceptance criteria on the screen. Distinct from expected_result (expected result). | `Matches the approved specification` |
| 941 | Registration Source | `source_type` | `varchar(30)` | N | N | - | Y | `'MANUAL'` | N | N | N | Y | MANUAL (manual entry), LIBRARY (library), SYSTEM_PACKAGE (system package), AI_DRAFT (AI draft). Same codes as requirement / fra_item.source_type | `MANUAL` |
| 942 | Source Library ID | `source_library_id` | `uuid` | N | Y | `library_item.library_id` | N | - | N | Y | N | Y | The source library item when registered from the library or a system package. The test content is copied at registration and managed independently thereafter. | `00000000-0000-0000-0000-000000000001` |
| 943 | Source Package Code | `source_package_code` | `varchar(50)` | N | N | - | N | - | N | N | N | Y | Package code when registered from a system package. Stores the system's sub category code. | `C7-2-1` |
| 944 | Source Package Version | `source_package_version` | `varchar(20)` | N | N | - | N | - | N | N | N | Y | Package version selected at registration. Left empty for now because system packages have no version. | - |
| 945 | Source Template Code | `source_template_code` | `varchar(50)` | N | N | - | N | - | N | N | N | Y | Test template code selected within the package. | `PQ-PKG-001` |
| 946 | Item Approval Number | `approval_number` | `varchar(50)` | N | N | - | N | - | N | N | N | Y | Issued when the test's final result is approved and displayed as the item number on the screen. The same logical item number is kept on revision. | `PQ-001` |
| 947 | Protocol Approval Workflow | `protocol_workflow_id` | `uuid` | N | Y | `workflow_instance.workflow_instance_id` | N | - | N | Y | N | Y | Authoring/review/approval route and history for this protocol revision. | `00000000-0000-0000-0000-000000000001` |
| 948 | Disposal Reason | `disposal_reason` | `text` | N | N | - | N | - | N | N | N | Y | Reason entered in the disposal approval on the screen. Required when disposal is completed. | - |
| 949 | Disposal Approval Workflow ID | `disposal_workflow_id` | `uuid` | N | Y | `workflow_instance.workflow_instance_id` | N | - | N | Y | N | Y | Disposal approval workflow (approval_scope=DISPOSAL). Disposal is completed by the final approval of this approval workflow | `00000000-0000-0000-0000-000000000001` |
| 950 | Disposal Approval Signature | `disposal_signature_id` | `uuid` | N | Y | `electronic_signature.signature_id` | N | - | N | Y | N | Y | Final approval electronic signature of the disposal approval workflow (disposal_workflow_id). | `00000000-0000-0000-0000-000000000001` |
| 951 | Is Disposed | `is_disposed` | `boolean` | N | N | - | Y | `FALSE` | N | N | N | Y | Disposal status on the screen. Disposed items are excluded from new executions and aggregation; existing records are preserved. | `FALSE` |
| 952 | Disposed By | `disposed_by` | `uuid` | N | Y | `app_user.user_id` | N | - | N | Y | N | Y | Final approver of the disposal approval workflow | `00000000-0000-0000-0000-000000000001` |
| 953 | Disposed At | `disposed_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Final approval time of the disposal approval workflow. | `2026-09-01T00:00:00Z` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `uq_pq_item_1` | UNIQUE | `item_key, revision_number` | UNIQUE(item_key, revision_number) |
| `ck_pq_item_revision_number` | CHECK | `revision_number` | CHECK (revision_number >= 1) |
| `rule_pq_item_1` | Business validation | `item_key, revision_number, is_current_version` | The same item_key belongs to the same project and PQ phase. At most 1 row with is_current_version = TRUE per item_key |
| `rule_pq_item_2` | Business validation | - | protocol_status is DRAFT (being drafted), REVIEW (under review), APPROVAL (under approval), APPROVED (approved), REJECTED (rejected), CANCELLED (cancelled). The protocol and steps are not modified directly after submission (REVIEW); modifications after rejection/cancellation and changes after approval are handled as a new revision row. |
| `rule_pq_item_3` | Business validation | - | approval_number is the number issued when the final result of the logical item is approved, and is kept even when the revision changes. Approval and disposal signatures are preserved in the workflow_instance / approval_action / electronic_signature records that target the item revision. The same approval number is not assigned to different logical items within the same project. |
| `rule_pq_item_4` | Business validation | `source_library_id, source_package_code, source_template_code` | For LIBRARY registration, source_library_id is required. For SYSTEM_PACKAGE registration, source_package_code / source_template_code are required. |
| `rule_pq_item_5` | Business validation | - | Links to multiple URSs are managed in traceability_link as REQUIREMENT → PQ_ITEM / VERIFIED_BY. |
| `rule_pq_item_6` | Business validation | - | A test whose registration source is LIBRARY or SYSTEM_PACKAGE requires at least 1 linked URS revision, while a directly registered (MANUAL) or AI draft (AI_DRAFT) test can be registered and approved without a URS. The URS link (where required) and at least 1 detailed step with non-empty content are checked when the protocol (PROTOCOL) is submitted, not at registration. |
| `rule_pq_item_7` | Business validation | `disposal_reason, disposal_workflow_id, disposal_signature_id, is_disposed, disposed_by, disposed_at` | For disposal, a user with disposal permission enters a reason and submits a disposal approval workflow (approval_scope=DISPOSAL), and disposal is completed by its final approval. If is_disposed = TRUE, disposal_reason, disposal_workflow_id, disposal_signature_id, disposed_by and disposed_at are required, and disposal_signature_id / disposed_by / disposed_at must match the final approval signature, approver and time of that approval workflow. |
| `ck_pq_item_disposal` | CHECK | `is_disposed, disposal_reason, disposal_workflow_id, disposal_signature_id, disposed_by, disposed_at` | CHECK (is_disposed = FALSE OR (disposal_reason IS NOT NULL AND length(trim(disposal_reason)) > 0 AND disposal_workflow_id IS NOT NULL AND disposal_signature_id IS NOT NULL AND disposed_by IS NOT NULL AND disposed_at IS NOT NULL)) |
| `rule_pq_item_8` | Business validation | - | Disposal is recorded as is_disposed=TRUE on the revision targeted by the disposal approval and applies to the active status of the whole item_key, and past approval records are preserved. Adding the disposal status, reason and signature metadata is distinct from a revision that modifies the approved test body or steps, and the originally approved content is not changed. |
| `uq_pq_item_current` | UNIQUE | `item_key` | UNIQUE (item_key) WHERE is_current_version=TRUE |
| `rule_pq_item_9` | Business validation | `deleted_at` | deleted_at can only be set on DRAFT revisions with no submission history. If an APPROVED revision exists for the same item_key, the item cannot be deleted, and discontinuing its use is handled by disposal (is_disposed, rule_pq_item_7). |
| `ck_pq_item_source` | CHECK | `source_type` | CHECK (source_type IN ('MANUAL','LIBRARY','SYSTEM_PACKAGE','AI_DRAFT')) |
| `ck_pq_item_protocol_status` | CHECK | `protocol_status` | CHECK (protocol_status IN ('DRAFT','REVIEW','APPROVAL','APPROVED','REJECTED','CANCELLED')) |
| `ck_pq_item_revision_reason` | CHECK | `revision_number, revision_reason` | CHECK (revision_number = 1 OR (revision_reason IS NOT NULL AND length(trim(revision_reason)) > 0)) |

#### Business Rules

The test content is stored in test_description and the acceptance criteria in acceptance_criteria. expected_result is kept to preserve earlier records. The repeating step rows are managed in pq_step, and actual results, signatures and re-execution history in pq_execution.

All revisions of the same item_key belong to the same project. The item numbers approval_number and test_id are kept in subsequent revisions once first assigned. For items whose number is assigned on approval, an unapproved draft allows NULL. A number is not reused for a different logical key in the same project and the same table, and is not reassigned to another item even after disposal. Number issuance and revision creation are serialized with a concurrency lock on the project and the logical item, and the duplication, project-membership and number-retention conditions are validated in the same transaction.

[↑ Back to top](#top)

---

<a id="table-pq_step"></a>
### 58. PQ Test Step (`pq_step`)

| Item | Definition |
|---|---|
| Description | Ordered detailed steps included in a PQ protocol revision |
| Primary Key | `step_id` |
| Main References (FK) | `pq_item_id, created_by, updated_by` |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 954 | Step ID | `step_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Unique identifier of this row | `00000000-0000-0000-0000-000000000001` |
| 955 | Test Revision ID | `pq_item_id` | `uuid` | N | Y | `pq_item.pq_item_id` | Y | - | N | Y | N | Y | References pq_item.pq_item_id | `00000000-0000-0000-0000-000000000001` |
| 956 | Step Order | `step_order` | `integer` | N | N | - | Y | - | N | N | N | Y | Display order of the detailed step on the screen. 1 or greater. | `1` |
| 957 | Step Content | `instruction` | `text` | N | N | - | Y | - | N | N | N | Y | Step body text that is added, edited and deleted on the screen. | - |
| 958 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Created At | `2026-09-01T00:00:00Z` |
| 959 | Created By | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |
| 960 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Updated At | `2026-09-01T00:00:00Z` |
| 961 | Updated By | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `uq_pq_step_1` | UNIQUE | `pq_item_id, step_order` | UNIQUE(pq_item_id, step_order) |
| `rule_pq_step_1` | Business validation | `pq_item_id, step_order` | step_order >= 1 |
| `rule_pq_step_2` | Business validation | - | After the parent protocol has been submitted (REVIEW), the step structure and body are not changed. Modifications after rejection/cancellation and changes after approval are recorded as a new test revision and its child steps. |

#### Business Rules

Step completion status and attached evidence are not design values of this table but per-execution-attempt records in pq_step_execution.

[↑ Back to top](#top)

---

<a id="table-pq_execution"></a>
### 59. PQ Test Execution (`pq_execution`)

| Item | Definition |
|---|---|
| Description | Manages the actual result, judgment, execution signature and result approval for each execution attempt of a PQ test revision |
| Primary Key | `execution_id` |
| Main References (FK) | `pq_item_id, executed_by, execution_signature_id, abort_signature_id, result_workflow_id, created_by, updated_by, system_baseline_id` |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 962 | Execution ID | `execution_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Unique identifier of this row | `00000000-0000-0000-0000-000000000001` |
| 963 | Executed Protocol Revision ID | `pq_item_id` | `uuid` | N | Y | `pq_item.pq_item_id` | Y | - | N | Y | N | Y | References pq_item.pq_item_id | `00000000-0000-0000-0000-000000000001` |
| 964 | Execution Attempt | `attempt_no` | `integer` | N | N | - | Y | `1` | N | N | N | Y | 1 for the first execution, 2 or greater for re-execution. The re-execution count on the screen is attempt_no - 1. | `1` |
| 965 | Result Correction Number | `record_revision` | `integer` | N | N | - | Y | `1` | N | N | N | Y | Sequence number in the correction history of results of the same attempt. Distinct from re-execution. | `1` |
| 966 | Is Current Result Correction | `is_current_revision` | `boolean` | N | N | - | Y | `TRUE` | N | N | N | Y | Whether this is the currently valid result record for the same test revision and attempt. Result correction rows that are being drafted or cancelled are FALSE; the value is switched when the correction is finalized as RECORDED. | `TRUE` |
| 967 | Actual Result | `actual_result` | `text` | N | N | - | N | - | N | N | N | Y | Actual result entered on the screen. Required when registering the judgment result. | - |
| 968 | Execution Judgment | `qualification_result` | `varchar(20)` | N | N | - | N | - | N | N | N | Y | PASS, FAIL, NA (not applicable). Not executed is represented as NULL; distinct from the approval status. | `PASS` |
| 969 | Execution Date | `performed_on` | `date` | N | N | - | N | - | N | N | N | Y | Date (Korean date) on which the result was electronically signed. Set by the server from executed_at and not entered by the user. The completion time of each step is kept in pq_step_execution.confirmed_at. | `2026-09-16` |
| 970 | Executed By | `executed_by` | `uuid` | N | Y | `app_user.user_id` | N | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |
| 971 | Result Recorded At | `executed_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Time the judgment result was registered via electronic signature. | `2026-09-01T00:00:00Z` |
| 972 | Execution Signature ID | `execution_signature_id` | `uuid` | N | Y | `electronic_signature.signature_id` | N | - | N | Y | N | Y | Electronic signature entered when registering the execution result. The password is not stored. | `00000000-0000-0000-0000-000000000001` |
| 973 | Execution Progress Status | `execution_status` | `varchar(20)` | N | N | - | Y | `'IN_PROGRESS'` | N | N | N | Y | IN_PROGRESS (performing steps / entering results), RECORDED (judgment result registered), ABORTED (aborted without registering a result; for a result correction row, cancellation of the in-progress correction). Deviations and final approval are managed separately. | `IN_PROGRESS` |
| 974 | Result Approval Status | `record_status` | `varchar(20)` | N | N | - | Y | `'DRAFT'` | N | N | N | Y | DRAFT (being drafted), REVIEW (under review), APPROVAL (under approval), APPROVED (approved), REJECTED (rejected), CANCELLED (cancelled). Managed independently of the protocol approval status. A correction after rejection/cancellation is handled as a new record_revision of the same attempt_no. | `DRAFT` |
| 975 | Result Approval Workflow | `result_workflow_id` | `uuid` | N | Y | `workflow_instance.workflow_instance_id` | N | - | N | Y | N | Y | Final result review and approval route for this attempt and result correction. | `00000000-0000-0000-0000-000000000001` |
| 976 | Result Approval Version | `approval_version` | `varchar(20)` | N | N | - | N | - | N | N | N | Y | Display version of the finally approved test result. Increased as ver1, ver2 and so on each time a result is finally approved. Distinct from the protocol version. | `ver1` |
| 977 | Deviation Reason | `deviation_reason` | `text` | N | N | - | N | - | N | N | N | Y | Deviation reason as entered at the time the FAIL result was registered. | - |
| 978 | Immediate Action | `immediate_action` | `text` | N | N | - | N | - | N | N | N | Y | Immediate action as entered at the time the FAIL result was registered. | - |
| 979 | Result Correction Reason | `revision_reason` | `text` | N | N | - | N | - | N | N | N | Y | Reason for correcting the result when record_revision is incremented. | - |
| 980 | Abort Reason | `abort_reason` | `text` | N | N | - | N | - | N | N | N | Y | Reason for aborting the execution without registering a result, or for cancelling an in-progress result correction (ABORTED). Required for ABORTED | - |
| 981 | Abort Signature ID | `abort_signature_id` | `uuid` | N | Y | `electronic_signature.signature_id` | N | - | N | Y | N | Y | Electronic signature entered by the assignee after confirming the abort reason when aborting the execution or cancelling a result correction (signature_action=ABORT; the signature target is this execution_id). Distinct from the result registration signature (execution_signature_id); required for ABORTED | `00000000-0000-0000-0000-000000000001` |
| 982 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Created At | `2026-09-01T00:00:00Z` |
| 983 | Created By | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |
| 984 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Updated At | `2026-09-01T00:00:00Z` |
| 985 | Updated By | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |
| 986 | Validation Baseline at Execution | `system_baseline_id` | `uuid` | N | Y | `project_system_baseline.baseline_id` | N | - | N | Y | N | Y | Fixes the project's current baseline at the start of execution. Required before result registration and signing; not overwritten by later changes to the project baseline. | - |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `uq_pq_execution_1` | UNIQUE | `pq_item_id, attempt_no, record_revision` | UNIQUE(pq_item_id, attempt_no, record_revision) |
| `rule_pq_execution_1` | Business validation | `pq_item_id, attempt_no, record_revision, is_current_revision` | attempt_no / record_revision >= 1. At most 1 row with is_current_revision = TRUE per test revision and attempt (enforced by uq_pq_execution_current) |
| `rule_pq_execution_2` | Business validation | `actual_result, qualification_result, performed_on, executed_by, executed_at, execution_signature_id` | Execution is allowed only on an approved protocol. On transition to RECORDED, all steps must be completed, and actual_result / qualification_result / performed_on / executed_by / executed_at / execution_signature_id are required. |
| `rule_pq_execution_3` | Business validation | `qualification_result, deviation_reason, immediate_action` | If qualification_result = FAIL, deviation_reason and immediate_action are required. If there is no unclosed deviation (deviation_status<>'CLOSED') for the same logical test (item_key), a new deviation is created with source_entity_id = this execution_id. If there is an ongoing deviation (a FAIL in a re-execution under an approved action), no new deviation is created; instead, a deviation_action_round with the next round_number is created for that deviation, with failed_execution_id = this execution_id. Deviation status transitions follow rule_deviation_9. |
| `rule_pq_execution_4` | Business validation | - | A re-execution retains the existing results, step completions and evidence, and starts with a new attempt_no. If there is an unclosed deviation for the same logical test, a new attempt_no can be started only as a re-execution for that deviation, and deviation_status must be RERUN_ALLOWED and the rerun_execution_id of the current action round (current_action_round_id) must be empty. While a closure-without-re-execution revision (closure_kind=CLOSE) is submitted (REVIEW/APPROVAL), no re-execution is started, and when a re-execution starts, a closure-without-re-execution revision that has not been submitted (DRAFT) is closed as CANCELLED. A result correction within the same attempt increments record_revision and does not overwrite previous approval records. |
| `rule_pq_execution_5` | Business validation | - | A result approval is submitted after protocol approval and execution result registration (RECORDED), and cannot be submitted while the test has an open deviation. After all deviations are closed, only the last valid result of the test is submitted and approved, and FAIL results of earlier attempts are not approved separately. While a result approval is in progress (REVIEW/APPROVAL), no result correction or new execution of the test is started. Prerequisites on the deviation side follow rule_deviation_4. |
| `ck_pq_execution_baseline` | CHECK | `execution_status, system_baseline_id` | CHECK (execution_status <> 'RECORDED' OR system_baseline_id IS NOT NULL) |
| `rule_pq_execution_6` | Business validation | `qualification_result, record_revision` | Result correction within the same attempt_no (record_revision incremented): if the pre-correction result is a FAIL already linked to a deviation or action round, no new deviation or new round is created even if the corrected result is FAIL; the existing link is kept and the judgment is read from the latest valid correction. If a result that was PASS or NA before correction becomes FAIL through correction, it is handled according to rule_pq_execution_3. Even if a FAIL is corrected to PASS, the linked deviation and any action rounds already created are left as they are, and the deviation is closed through the deviation procedure, e.g. closure without re-execution (rule_deviation_5) after that round is approved. While a completion report approval workflow is in progress, the re-execution result is not corrected. |
| `ck_pq_execution_result` | CHECK | `qualification_result` | CHECK (qualification_result IS NULL OR qualification_result IN ('PASS','FAIL','NA')) |
| `ck_pq_execution_record_status` | CHECK | `record_status` | CHECK (record_status IN ('DRAFT','REVIEW','APPROVAL','APPROVED','REJECTED','CANCELLED')) |
| `rule_pq_execution_7` | Business validation | `qualification_result` | A re-execution result for an unclosed deviation may be registered only as PASS or FAIL (NA not allowed). If the test is judged not applicable during re-execution, abort the re-execution (rule_pq_execution_8), then perform closure without re-execution (rule_deviation_5) and record the justification in the closure reason. |
| `rule_pq_execution_8` | Business validation | `execution_status, abort_reason` | When the initial execution row (record_revision=1) is IN_PROGRESS, it can be aborted (ABORTED) without registering a result. Cancellation of a result correction row (record_revision≥2) follows rule_pq_execution_9. abort_reason and an abort electronic signature (abort_signature_id, signature_action=ABORT) are required, and the person and time of the abort are the signer_id and signed_at of that signature. After the abort, this row and its step executions and evidence are not modified. An ABORTED execution is not subject to result approval, and the next execution starts with a new attempt_no. If the aborted execution is a re-execution for a deviation, the rerun_execution_id link of the current action round and of the deviation is released in the same transaction, and deviation_status remains RERUN_ALLOWED. |
| `rule_pq_execution_9` | Business validation | `record_revision, is_current_revision, execution_status` | A result correction row (record_revision≥2) can be created only when the current valid result of the same attempt_no is RECORDED, and there can be at most 1 in-progress correction row per attempt_no. While the same logical test has a deviation that is not closed, only the results of that deviation's original failed attempt and its re-execution attempts can be corrected. A correction row is created as IN_PROGRESS with is_current_revision=FALSE, and in the meantime the previous row remains the current valid result. In the transaction that finalizes the correction row as RECORDED (correction signature), the correction row is set to TRUE and the previous row to FALSE, and the deviation handling of rule_pq_execution_6 is performed together; if the corrected result is the latest re-execution (same attempt_no) of a deviation that is not closed, deviation.rerun_execution_id is also updated to the correction row. If the linked deviation is already closed (CLOSED), rerun_execution_id is not changed and the result reference at closure is preserved, and if a result that was PASS/NA before the correction becomes FAIL through the correction, it is handled as a new deviation under rule_pq_execution_3. If an in-progress correction is cancelled, the correction row is closed as ABORTED (abort_reason and the abort electronic signature abort_signature_id required) and keeps is_current_revision=FALSE; the previous row, the re-execution link and the deviation status are not changed. To correct again, create the next record_revision. |
| `ck_pq_execution_status` | CHECK | `execution_status` | CHECK (execution_status IN ('IN_PROGRESS','RECORDED','ABORTED')) |
| `ck_pq_execution_abort` | CHECK | `execution_status, abort_reason, abort_signature_id, execution_signature_id` | CHECK (execution_status <> 'ABORTED' OR (abort_reason IS NOT NULL AND abort_signature_id IS NOT NULL AND execution_signature_id IS NULL)) |
| `uq_pq_execution_current` | UNIQUE | `pq_item_id, attempt_no, is_current_revision` | UNIQUE (pq_item_id, attempt_no) WHERE is_current_revision=TRUE |
| `ck_pq_execution_revision_reason` | CHECK | `record_revision, revision_reason` | CHECK (record_revision = 1 OR (revision_reason IS NOT NULL AND length(trim(revision_reason)) > 0)) |

#### Business Rules

Evidence for the test as a whole is linked through evidence_link with the PQ_EXECUTION target. Electronic signatures target this execution_id, and a new signature is obtained after a result correction. Signatures for result registration and correction finalization are linked to execution_signature_id (EXECUTE), and signatures for execution abort and correction cancellation to abort_signature_id (ABORT).

system_baseline_id must belong to the same project as the test. The validity of the protocol approval and prerequisites is validated against the baseline adopted at the start of execution. A re-execution links the baseline current at that time to the new execution record, and the baselines of past executions are kept. A result correction is recorded as a new record_revision of the same logical test and attempt_no and keeps the baseline of the original execution.

[↑ Back to top](#top)

---

<a id="table-pq_step_execution"></a>
### 60. PQ Step Execution (`pq_step_execution`)

| Item | Definition |
|---|---|
| Description | Unit that records step completion status and links step evidence for a PQ execution attempt |
| Primary Key | `step_execution_id` |
| Main References (FK) | `execution_id, step_id, confirmed_by, created_by, updated_by` |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 987 | Step Execution ID | `step_execution_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Unique identifier of this row | `00000000-0000-0000-0000-000000000001` |
| 988 | Execution ID | `execution_id` | `uuid` | N | Y | `pq_execution.execution_id` | Y | - | N | Y | N | Y | References pq_execution.execution_id | `00000000-0000-0000-0000-000000000001` |
| 989 | Step ID | `step_id` | `uuid` | N | Y | `pq_step.step_id` | Y | - | N | Y | N | Y | References pq_step.step_id | `00000000-0000-0000-0000-000000000001` |
| 990 | Step Completed | `is_confirmed` | `boolean` | N | N | - | Y | `FALSE` | N | N | N | Y | Complete/cancel value of the detailed step on the screen. | `FALSE` |
| 991 | Completed By | `confirmed_by` | `uuid` | N | Y | `app_user.user_id` | N | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |
| 992 | Completed At | `confirmed_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Time the step was marked as completed. | `2026-09-01T00:00:00Z` |
| 993 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Created At | `2026-09-01T00:00:00Z` |
| 994 | Created By | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |
| 995 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Updated At | `2026-09-01T00:00:00Z` |
| 996 | Updated By | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `uq_pq_step_execution_1` | UNIQUE | `execution_id, step_id` | UNIQUE(execution_id, step_id) |
| `rule_pq_step_execution_1` | Business validation | `execution_id, step_id` | The step and the execution must belong to the same protocol revision |
| `rule_pq_step_execution_2` | Business validation | `is_confirmed, confirmed_by, confirmed_at` | If is_confirmed = TRUE, confirmed_by and confirmed_at are required. After the result is recorded, completion/cancellation and evidence changes are locked and past records are preserved. |

#### Business Rules

Step attachment files are linked through evidence_link with PQ_STEP_EXECUTION / step_execution_id. On re-execution, new step execution rows are created. When a result correction row is created, the step completion values of the previous valid result are copied to new step execution rows of the correction row, evidence is re-linked with the existing file_id, and the step records of the original row are not changed.

[↑ Back to top](#top)

---

## VSR

<a id="table-vsr_assessment"></a>
### 61. Validation Summary Report (`vsr_assessment`)

| Item | Definition |
|---|---|
| Description | Manages the final validation conclusion and summary report for each project |
| Primary Key | `vsr_id` |
| Main References (FK) | `project_id, created_by, updated_by, workflow_instance_id, approval_signature_id` |
| GxP Criticality | Critical |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 997 | VSR ID | `vsr_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | VSR assessment document identifier (PK) | `00000000-0000-0000-0000-000000000001` |
| 998 | Project ID | `project_id` | `uuid` | N | Y | `validation_project.project_id` | Y | - | N | Y | N | Y | Associated Validation project ID | `00000000-0000-0000-0000-000000000001` |
| 999 | VSR Number | `vsr_no` | `varchar(50)` | N | N | - | Y | - | N | N | N | Y | VSR document number. The same number is kept across revisions. | `VSR-VP-SYS-008-20260422` |
| 1000 | Document Title | `title` | `varchar(255)` | N | N | - | Y | - | N | N | N | Y | Title of the validation summary report | `Validation Summary Report` |
| 1001 | Validation Conclusion | `overall_conclusion` | `varchar(100)` | N | N | - | N | - | N | N | N | Y | Overall validation conclusion. Optional, and distinct from the business approval status. | - |
| 1002 | Conclusion Details | `conclusion_remarks` | `text` | N | N | - | N | - | N | N | N | Y | Detailed explanation and conditions of the validation conclusion. NULL is allowed. | `Final approval possible after the OQ-GMP-02 deviation is resolved` |
| 1003 | Document Display Version | `version` | `varchar(20)` | N | N | - | Y | - | N | N | N | Y | Display version of the VSR assessment document (e.g. v1.0, v1.1) | `v1.0` |
| 1004 | Revision Number | `revision_number` | `integer` | N | N | - | Y | - | N | N | N | Y | Revision number of the VSR assessment document (e.g. 1, 2, 3...) | `1` |
| 1005 | Revision Reason | `revision_reason` | `text` | N | N | - | N | - | N | N | N | Y | Reason for the new creation or revision of the VSR assessment document | `Initial creation` |
| 1006 | Is Current Version | `is_current_version` | `boolean` | N | N | - | Y | `TRUE` | N | Y | N | Y | Whether this is the currently active latest version of the VSR assessment document (TRUE/FALSE) | `TRUE` |
| 1007 | Document Status | `status` | `varchar(20)` | N | N | - | Y | `'DRAFT'` | N | N | N | Y | VSR business confirmation status. DRAFT (being drafted), REVIEW (under review), APPROVAL (under approval), APPROVED (approved), REJECTED (rejected), CANCELLED (cancelled). Modifications after REJECTED or CANCELLED are handled as a new VSR revision. Distinct from the approval status of the separately generated deliverable. | `DRAFT` |
| 1008 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Record creation time (UTC) | `2026-08-26T00:00:00Z` |
| 1009 | Author ID | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | Identifier of the VSR author | `00000000-0000-0000-0000-000000000001` |
| 1010 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Record last update time (UTC) | `2026-08-26T00:00:00Z` |
| 1011 | Updated By ID | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | Identifier of the user who updated the VSR | `00000000-0000-0000-0000-000000000001` |
| 1012 | Deleted At | `deleted_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Soft-deletion time | `2026-09-01T00:00:00Z` |
| 1013 | Source Fingerprint | `source_fingerprint` | `varchar(64)` | N | N | - | Y | - | N | N | N | Y | SHA-256 computed from the project's selected activities and the source revision references and summary values. Used to determine whether re-confirmation is needed when changes occur. | - |
| 1014 | Aggregation Time | `captured_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Time when the current VSR activity summary was generated. | `2026-09-01T00:00:00Z` |
| 1015 | VSR Confirmation Workflow | `workflow_instance_id` | `uuid` | N | Y | `workflow_instance.workflow_instance_id` | N | - | N | Y | N | Y | Request, review and approval route for VSR business confirmation. | `00000000-0000-0000-0000-000000000001` |
| 1016 | VSR Confirmation Signature | `approval_signature_id` | `uuid` | N | Y | `electronic_signature.signature_id` | N | - | N | Y | N | Y | Electronic signature on completion of the final VSR confirmation. | `00000000-0000-0000-0000-000000000001` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `uq_vsr_assessment_1` | UNIQUE | `project_id, vsr_no, revision_number` | UNIQUE(project_id, vsr_no, revision_number) |
| `rule_vsr_assessment_1` | Business validation | `project_id, vsr_no, revision_number` | At most 1 current revision per document (enforced by uq_vsr_assessment_current) |
| `rule_vsr_assessment_2` | Business validation | - | The approved VSR header and its child summary values are preserved. When the source changes, the values are re-aggregated into a new VSR revision as DRAFT and confirmation is obtained. |
| `rule_vsr_assessment_3` | Business validation | - | The VSR aggregates only the execution stages selected in the project and excludes RTM. The VSR's own confirmation is shown in the header and is not stored recursively in the detailed summary. |
| `ck_vsr_assessment_status` | CHECK | `status` | CHECK (status IN ('DRAFT','REVIEW','APPROVAL','APPROVED','REJECTED','CANCELLED')) |
| `uq_vsr_assessment_current` | UNIQUE | `project_id, vsr_no, is_current_version` | UNIQUE (project_id, vsr_no) WHERE is_current_version=TRUE |
| `ck_vsr_assessment_revision_reason` | CHECK | `revision_number, revision_reason` | CHECK (revision_number = 1 OR (revision_reason IS NOT NULL AND length(trim(revision_reason)) > 0)) |

#### Business Rules

This is a record for confirming the source status of the on-screen activity summary. Generation of the report body and PDF, and approval of that document, are managed separately in deliverable_document / deliverable_revision.

[↑ Back to top](#top)

---

<a id="table-vsr_item"></a>
### 62. VSR Activity Summary Item (`vsr_item`)

| Item | Definition |
|---|---|
| Description | Manages a summary of the documents, results, deviations and approval information for each validation activity |
| Primary Key | `vsr_item_id` |
| Main References (FK) | `vsr_id, created_by, updated_by, project_activity_id, document_revision_id` |
| GxP Criticality | Critical |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 1017 | VSR Item ID | `vsr_item_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | VSR activity summary item identifier (PK) | `00000000-0000-0000-0000-000000000001` |
| 1018 | VSR ID | `vsr_id` | `uuid` | N | Y | `vsr_assessment.vsr_id` | Y | - | N | Y | N | Y | Identifier of the parent VSR document | `00000000-0000-0000-0000-000000000001` |
| 1019 | Activity Type | `activity_code` | `varchar(50)` | N | N | - | Y | - | N | N | N | Y | Aggregated activity code: VP, VA, QIA, URS, FDS_GROUP (F&DS on screen), FRA, DQ, IQ, OQ, PQ. RTM excluded; the VSR's own status is shown in the header. | `IQ` |
| 1020 | Document Number | `doc_no` | `varchar(100)` | N | N | - | N | - | N | N | N | Y | Document number of the activity as displayed at aggregation time. NULL if not approved or not generated. | `VP-SYS-008-20260422 · URS` |
| 1021 | Revision No. | `revision_no` | `varchar(20)` | N | N | - | N | - | N | N | N | Y | Source approval version as displayed at aggregation time. NULL if not approved or not generated. Identification of the specific revision is preserved in source_revision_refs. | `ver1` |
| 1022 | Deviation Count | `deviation_info` | `varchar(100)` | N | N | - | N | - | N | N | N | Y | Snapshot of the deviation count and open-item status displayed at aggregation time. Not edited manually on its own. | - |
| 1023 | Conclusion / Status | `item_status` | `varchar(20)` | N | N | - | Y | `'DRAFT'` | N | N | N | Y | Activity approval status at aggregation time: DRAFT (being drafted), REVIEW (under review), APPROVAL (under approval), APPROVED (approved), REJECTED (rejected), CANCELLED (cancelled). Snapshot automatically retrieved from the source business status. | `APPROVED` |
| 1024 | Approver Name | `approver_name` | `varchar(50)` | N | N | - | N | - | N | N | Y | Y | Snapshot of the approver's display name at the time of source approval. | `Gildong Hong` |
| 1025 | Approval Date | `approval_date` | `date` | N | N | - | N | - | N | N | N | Y | Snapshot of the approval date for screen display at the time of source approval. The exact signature time is retrieved from the source record. | `2024-02-20` |
| 1026 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Record creation time (UTC) | `2026-08-26T00:00:00Z` |
| 1027 | Author ID | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | Item author identifier | `00000000-0000-0000-0000-000000000001` |
| 1028 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Record last update time (UTC) | `2026-08-26T00:00:00Z` |
| 1029 | Updated By ID | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | Item updater identifier | `00000000-0000-0000-0000-000000000001` |
| 1030 | Deleted At | `deleted_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Soft-deletion time | `2026-09-01T00:00:00Z` |
| 1031 | Project Activity ID | `project_activity_id` | `uuid` | N | Y | `project_activity.project_activity_id` | Y | - | N | Y | N | Y | Selected activity in the same project as the VSR. | `00000000-0000-0000-0000-000000000001` |
| 1032 | Deliverable Revision ID | `document_revision_id` | `uuid` | N | Y | `deliverable_revision.document_revision_id` | N | - | N | Y | N | Y | Revision referenced when a deliverable document has been generated. For IQ/OQ/PQ it is a revision of a document_type=RECORD document, and for other activities a revision of a STAGE_DELIVERABLE document; the document's project_activity_id must be the same as this row's. May be NULL for stages that have only business item approval. | `00000000-0000-0000-0000-000000000001` |
| 1033 | Source Revision References | `source_revision_refs` | `jsonb` | N | N | - | Y | `'[]'::jsonb` | N | N | N | Y | List of the exact business revisions on which the aggregation is based: [{table_name, record_id, version}]. table_name is the actual table name; IQ/OQ/PQ results use the execution_id of iq_execution / oq_execution / pq_execution, and FDS/DDS use the revision PK fds_spec.fds_id / dds_spec.dds_id. Empty array for unapproved stages. | `[]` |
| 1034 | Source Summary Snapshot | `source_snapshot` | `jsonb` | N | N | - | Y | `'{}'::jsonb` | N | N | Y | Y | The columns / rows of the approval table and the approval information at aggregation time. Together with the source revision references it fixes the displayed values; empty object for unapproved stages. | `{}` |
| 1035 | Activity Source Fingerprint | `source_fingerprint` | `varchar(64)` | N | N | - | N | - | N | N | N | Y | Hash of the source references and snapshot of the stage. NULL if there is no approved source. | - |
| 1036 | Activity Display Order | `sort_order` | `integer` | N | N | - | Y | - | N | N | N | Y | Order of the selected activities in the project. | `1` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `uq_vsr_item_1` | UNIQUE | `vsr_id, project_activity_id` | UNIQUE(vsr_id, project_activity_id) |
| `rule_vsr_item_1` | Business validation | `vsr_id, project_activity_id` | activity_code must match the activity code of project_activity |
| `rule_vsr_item_2` | Business validation | `project_activity_id, document_revision_id` | project_activity_id / document_revision_id / source_revision_refs must point to the same project. The existence, type, revision and approval status of the referenced sources are validated. |
| `rule_vsr_item_3` | Business validation | `item_status` | If item_status = APPROVED, source_revision_refs must not be empty, and the source_snapshot and displayed values at the time of approval are preserved. |
| `rule_vsr_item_4` | Business validation | - | Displayed deviation values are aggregated from the deviation records of the activity. |
| `rule_vsr_item_5` | Business validation | - | Detail rows are not modified after the parent VSR is approved. A new aggregation is recorded as detail rows of a new VSR revision. |
| `ck_vsr_item_status` | CHECK | `item_status` | CHECK (item_status IN ('DRAFT','REVIEW','APPROVAL','APPROVED','REJECTED','CANCELLED')) |
| `rule_vsr_item_6` | Business validation | `document_revision_id, project_activity_id` | The deliverable_document.project_activity_id of document_revision_id must be the same as this row's project_activity_id; IQ/OQ/PQ activities reference only revisions of document_type=RECORD documents, and other activities only revisions of STAGE_DELIVERABLE documents. |

#### Business Rules

source_revision_refs is a polymorphic reference list of actual table names, revision PKs and versions, and is not a physical FK. It uses the same object structure as deliverable_revision.source_refs. Document file revisions and the business confirmation status are not treated as the same thing.

[↑ Back to top](#top)

---

## Workflow

<a id="table-workflow_instance"></a>
### 63. Workflow Instance (`workflow_instance`)

| Item | Definition |
|---|---|
| Description | Manages the progress of the review/approval workflow for each document |
| Primary Key | `workflow_instance_id` |
| Main References (FK) | `requested_by, created_by, updated_by, project_id, workflow_config_id` |
| GxP Criticality | Critical |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 1037 | Workflow Instance ID | `workflow_instance_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Unique identifier of the per-document review/approval workflow | `00000000-0000-0000-0000-000000000001` |
| 1038 | Target Table Name | `target_table_name` | `varchar(100)` | N | N | - | Y | - | N | N | N | Y | Name of the table subject to review/approval. Only the tables allowed for each approval_scope (see the table in the business rules) are permitted. | `fds_spec` |
| 1039 | Target Record ID | `target_record_id` | `uuid` | N | N | - | Y | - | N | N | N | Y | PK of the target table row. As a polymorphic reference it is not an actual FK; the target's existence, project and version are validated together. | `00000000-0000-0000-0000-000000000001` |
| 1040 | Target Document Version | `target_version` | `varchar(100)` | N | N | - | Y | - | N | N | N | Y | Display version or revision number of the approval target. For inventory it corresponds to system_asset.revision_number, and for a closure request to CLOSE-{request_version} | `v1.0` |
| 1041 | Submitter ID | `requested_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | User who submitted the document to the review/approval process | `00000000-0000-0000-0000-000000000001` |
| 1042 | Submission Time | `requested_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Time when the document was submitted to the review/approval process | `2026-08-31T15:00:00Z` |
| 1043 | Workflow Status | `workflow_status` | `varchar(20)` | N | N | - | Y | `'IN_PROGRESS'` | N | N | N | Y | Overall workflow status. IN_PROGRESS, APPROVED, REJECTED, CANCELLED. The instance is created as IN_PROGRESS at submission time and has no DRAFT (being drafted) state | `IN_PROGRESS` |
| 1044 | Current Step Order | `current_step_order` | `integer` | N | N | - | Y | - | N | N | N | Y | Order of the review/approval step currently being processed. On submission, the step_order of the first non-deleted step is stored; it is not fixed to 1 | `1` |
| 1045 | Completed At | `completed_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Time when the workflow ended through final approval, rejection or cancellation | `2026-08-31T17:00:00Z` |
| 1046 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Record creation time (UTC) | `2026-08-31T15:00:00Z` |
| 1047 | Created By ID | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | Creator of the workflow record | `00000000-0000-0000-0000-000000000001` |
| 1048 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Record last update time (UTC) | `2026-08-31T16:00:00Z` |
| 1049 | Updated By ID | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | Last updater of the workflow record | `00000000-0000-0000-0000-000000000001` |
| 1050 | Deleted At | `deleted_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Soft-deletion time | `2026-09-01T00:00:00Z` |
| 1051 | Project ID | `project_id` | `uuid` | N | Y | `validation_project.project_id` | N | - | N | Y | N | Y | Required if the approval workflow is for project work. NULL for non-project approval workflows such as inventory | `00000000-0000-0000-0000-000000000001` |
| 1052 | Approval Scope | `approval_scope` | `varchar(30)` | N | N | - | Y | - | N | N | N | Y | ITEM/PROTOCOL/RESULT/DOCUMENT/INVENTORY/CLOSURE/DISPOSAL/DEVIATION_ACTION/DEVIATION_COMPLETION/DEVIATION_CLOSE | `DOCUMENT` |
| 1053 | Applied Approval Route Config ID | `workflow_config_id` | `uuid` | N | Y | `project_workflow_config.config_id` | N | - | N | Y | N | Y | Project approval route configuration used at submission. NULL for cases such as the inventory's own route | `00000000-0000-0000-0000-000000000001` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `uq_workflow_instance_1` | UNIQUE | `target_table_name, target_record_id, target_version, approval_scope, workflow_status` | UNIQUE (target_table_name, target_record_id, target_version, approval_scope) WHERE workflow_status = 'IN_PROGRESS' |
| `ck_workflow_instance_2` | CHECK | `workflow_status` | CHECK (workflow_status IN ('IN_PROGRESS','APPROVED','REJECTED','CANCELLED')) |
| `ck_workflow_instance_scope` | CHECK | `approval_scope` | CHECK (approval_scope IN ('ITEM','PROTOCOL','RESULT','DOCUMENT','INVENTORY','CLOSURE','DISPOSAL','DEVIATION_ACTION','DEVIATION_COMPLETION','DEVIATION_CLOSE')) |
| `rule_workflow_instance_3` | Business validation | `approval_scope, target_table_name, target_version` | approval_scope and the target_table_name and target_version format must match the per-scope target table in the business rules. |

#### Business Rules

On submission, the configured steps, modes and primary/substitute assignees are copied to workflow_step and workflow_step_assignee. Later changes to the default configuration do not change approval routes already in progress. The author, reviewers, approvers and substitutes must be assigned to distinct active accounts, and for inventory as well it is checked that the author, reviewer and approver are different.

Targets by approval_scope:

| approval_scope | target_table_name | target_version format |
|---|---|---|
| ITEM | vp_plan, qia_module_item, vendor_audit, requirement, fds_spec, dds_spec, dq_item, fra_item, vsr_assessment | version of the target revision |
| PROTOCOL | iq_item, oq_item, pq_item | version of the target test revision |
| RESULT | iq_execution, oq_execution, pq_execution | {attempt_no}-{record_revision} |
| DOCUMENT | deliverable_revision | version of the target document revision |
| INVENTORY | system_asset | system_asset.revision_number |
| CLOSURE | project_closure_request | CLOSE-{request_version} |
| DISPOSAL | vp_plan, qia_module_item, vendor_audit, requirement, fds_spec, dds_spec, dq_item, fra_item, iq_item, oq_item, pq_item | version of the revision to be disposed |
| DEVIATION_ACTION | deviation_action_round | ACTION-{round_number}-{revision_number} |
| DEVIATION_COMPLETION | deviation_completion_revision (closure_kind=COMPLETION) | COMPLETE-{action round}-{revision_number} |
| DEVIATION_CLOSE | deviation_completion_revision (closure_kind=CLOSE) | CLOSE-{action round}-{revision_number} |

Disposal of system_asset and approval route application (CONFIG_APPLY) are handled by electronic signatures in the respective tables, without a workflow.

When a workflow ends as REJECTED or CANCELLED, the approval status of the target revision is switched to the same value (REJECTED/CANCELLED) in the same transaction. Steps and assignments that have not been processed (PENDING/IN_PROGRESS) are closed as SKIPPED in the same transaction. If a disposal approval workflow (DISPOSAL) is rejected or cancelled, the target's approval status is not changed and lifecycle_status stays ACTIVE (for IQ/OQ/PQ test items, is_disposed=FALSE). For a closure request (CLOSURE), project_closure_request.status is switched to the same value. The general rule above is applied to deviation_action_round.approval_status for deviation actions (DEVIATION_ACTION), and to deviation_completion_revision.approval_status for deviation completion reports (DEVIATION_COMPLETION) and closures without re-execution (DEVIATION_CLOSE). Even if either of these two closing approval workflows is rejected or cancelled, deviation_status keeps its previous state (COMPLETION_PENDING or RERUN_ALLOWED), and the signature and approver columns of deviation are not filled. When the system automatically withdraws an in-progress approval of a downstream item because a new revision of an upstream item has been approved, no approval_action is created; the workflow ends as CANCELLED, and the audit trail records SYSTEM_PROCESS/CANCEL with the cause (the upstream revision).

Even for a single test item, PROTOCOL approval and execution RESULT approval are kept separate. The approval scope, target table, PK and version are identified together. The author is recorded through requested_by and the SUBMIT action history.

DEVIATION_ACTION targets the PK of deviation_action_round and ACTION-{round_number}-{revision_number}. DEVIATION_COMPLETION and DEVIATION_CLOSE target the PK of deviation_completion_revision and the COMPLETE- / CLOSE- version. When a rejected or cancelled action or closing report is modified and resubmitted, a new revision and a new workflow are created.

[↑ Back to top](#top)

---

<a id="table-workflow_step"></a>
### 64. Workflow Step (`workflow_step`)

| Item | Definition |
|---|---|
| Description | Manages the processing status and assignees of each step within a workflow |
| Primary Key | `workflow_step_id` |
| Main References (FK) | `workflow_instance_id, created_by, updated_by` |
| GxP Criticality | Critical |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 1054 | Workflow Step ID | `workflow_step_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Unique identifier of the workflow review/approval step. Duplicate (workflow_instance_id, step_order) values are not allowed among rows where deleted_at IS NULL. | `00000000-0000-0000-0000-000000000001` |
| 1055 | Workflow Instance ID | `workflow_instance_id` | `uuid` | N | Y | `workflow_instance.workflow_instance_id` | Y | - | N | Y | N | Y | Identifier of the workflow to which the step belongs | `00000000-0000-0000-0000-000000000001` |
| 1056 | Step Order | `step_order` | `integer` | N | N | - | Y | - | N | Y | N | Y | Review/approval processing order within the same workflow | `1` |
| 1057 | Step Type | `step_type` | `varchar(20)` | N | N | - | Y | - | N | N | N | Y | Processing step type. REVIEW or APPROVE. SUBMIT/CANCEL are not step types; they are recorded as the action_type of the action history | `REVIEW` |
| 1058 | Step Name | `step_name` | `varchar(100)` | N | N | - | Y | - | N | N | N | Y | Review/approval step name displayed on screen | `Quality review` |
| 1059 | Execution Mode | `execution_mode` | `varchar(20)` | N | N | - | Y | `'SERIAL'` | N | N | N | Y | SERIAL=serial, PARALLEL=parallel. Processing order of multiple assignees in the same step | `SERIAL` |
| 1060 | Step Status | `step_status` | `varchar(20)` | N | N | - | Y | `'PENDING'` | N | Y | N | Y | Step status. PENDING, IN_PROGRESS, APPROVED, REJECTED, SKIPPED | `PENDING` |
| 1061 | Due Date | `due_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Scheduled deadline for review/approval processing of this step | `2026-09-02T18:00:00Z` |
| 1062 | Completion Time | `completed_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Time when the step was completed by approval, rejection, etc. | `2026-09-01T10:00:00Z` |
| 1063 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Record creation time (UTC) | `2026-08-31T15:00:00Z` |
| 1064 | Created By ID | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | Creator of the workflow step | `00000000-0000-0000-0000-000000000001` |
| 1065 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Record last update time (UTC) | `2026-08-31T16:00:00Z` |
| 1066 | Updated By ID | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | Last updater of the workflow step | `00000000-0000-0000-0000-000000000001` |
| 1067 | Deleted At | `deleted_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Soft-deletion time | `2026-09-01T00:00:00Z` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `uq_workflow_step_1` | UNIQUE | `workflow_instance_id, step_order, deleted_at` | UNIQUE (workflow_instance_id, step_order) WHERE deleted_at IS NULL |
| `ck_workflow_step_2` | CHECK | `execution_mode` | CHECK (execution_mode IN ('SERIAL','PARALLEL')) |
| `ck_workflow_step_3` | CHECK | `step_order` | CHECK (step_order >= 1) |
| `ck_workflow_step_type` | CHECK | `step_type` | CHECK (step_type IN ('REVIEW','APPROVE')) |
| `ck_workflow_step_status` | CHECK | `step_status` | CHECK (step_status IN ('PENDING','IN_PROGRESS','APPROVED','REJECTED','SKIPPED')) |

#### Business Rules

Primary assignees, substitutes and the assignee order are stored in workflow_step_assignee. step_order is the step order, and execution_mode distinguishes how the assignees within the same step process it.

Even for a parallel step, processing by all designated assignees must be completed before proceeding to the next step. A review step leaves a REVIEW action history record, and an approval step an APPROVE record.

[↑ Back to top](#top)

---

<a id="table-workflow_step_assignee"></a>
### 65. Approval Workflow Step Assignee (`workflow_step_assignee`)

| Item | Definition |
|---|---|
| Description | Multiple primary assignees and substitute assignees of a review/approval step |
| Primary Key | `assignment_id` |
| Main References (FK) | `workflow_step_id, assignee_id, substitute_user_id, created_by, updated_by` |
| GxP Criticality | Critical |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 1068 | Assignment ID | `assignment_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Unique identifier of this row | `00000000-0000-0000-0000-000000000001` |
| 1069 | Approval Step ID | `workflow_step_id` | `uuid` | N | Y | `workflow_step.workflow_step_id` | Y | - | N | Y | N | Y | References workflow_step.workflow_step_id | `00000000-0000-0000-0000-000000000001` |
| 1070 | Primary Assignee ID | `assignee_id` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |
| 1071 | Substitute Assignee ID | `substitute_user_id` | `uuid` | N | Y | `app_user.user_id` | N | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |
| 1072 | Assignee Order | `assignee_order` | `integer` | N | N | - | Y | - | N | N | N | Y | Processing order in a serial step | `1` |
| 1073 | Processing Status | `assignment_status` | `varchar(20)` | N | N | - | Y | `'PENDING'` | N | N | N | Y | PENDING/IN_PROGRESS/APPROVED/REJECTED/SKIPPED | `PENDING` |
| 1074 | Completion Time | `completed_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Completion time value | `2026-09-01T00:00:00Z` |
| 1075 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Creation time value | `2026-09-01T00:00:00Z` |
| 1076 | Created By | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |
| 1077 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Update time value | `2026-09-01T00:00:00Z` |
| 1078 | Updated By | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `uq_workflow_step_assignee_1` | UNIQUE | `workflow_step_id, assignee_order` | UNIQUE (workflow_step_id, assignee_order) |
| `uq_workflow_step_assignee_2` | UNIQUE | `workflow_step_id, assignee_id` | UNIQUE (workflow_step_id, assignee_id) |
| `ck_workflow_step_assignee_3` | CHECK | `assignee_order` | CHECK (assignee_order >= 1) |
| `rule_workflow_step_assignee_4` | Business validation | - | The primary assignee and the substitute assignee cannot be the same. |
| `ck_workflow_step_assignee_status` | CHECK | `assignment_status` | CHECK (assignment_status IN ('PENDING','IN_PROGRESS','APPROVED','REJECTED','SKIPPED')) |

#### Business Rules

The actual actor is recorded in approval_action.actor_id. Either the primary assignee or an authorized substitute assignee processes a given assignment.

In serial mode, an assignment can be processed after the preceding assignment is completed; in parallel mode, any incomplete assignment of the current step can be processed.

[↑ Back to top](#top)

---

<a id="table-approval_action"></a>
### 66. Approval Action History (`approval_action`)

| Item | Definition |
|---|---|
| Description | Manages the actual action history of each step, such as review, approval and rejection |
| Primary Key | `approval_action_id` |
| Main References (FK) | `workflow_step_id, workflow_step_assignee_id, actor_id, signature_id` |
| GxP Criticality | Critical |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 1079 | Approval Action ID | `approval_action_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Unique identifier of the review/approval action history record | `00000000-0000-0000-0000-000000000001` |
| 1080 | Workflow Step ID | `workflow_step_id` | `uuid` | N | Y | `workflow_step.workflow_step_id` | Y | - | N | Y | N | Y | Workflow step to which the action history belongs. SUBMIT is linked to the first non-deleted step, CANCEL to the current step in progress (the first step if not yet started), and REVIEW/APPROVE/REJECT to the step actually processed. If there is no step to attribute it to, no history record is created. | `00000000-0000-0000-0000-000000000001` |
| 1081 | Processing Assignment ID | `workflow_step_assignee_id` | `uuid` | N | Y | `workflow_step_assignee.assignment_id` | N | - | N | Y | N | Y | Assignment for REVIEW/APPROVE/REJECT actions. NULL for SUBMIT/CANCEL | `00000000-0000-0000-0000-000000000001` |
| 1082 | Action Type | `action_type` | `varchar(20)` | N | N | - | Y | - | N | Y | N | Y | Type of action performed. SUBMIT, REVIEW, APPROVE, REJECT, CANCEL | `APPROVE` |
| 1083 | Actor ID | `actor_id` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | User who actually performed the submission, review, approval, rejection or withdrawal | `00000000-0000-0000-0000-000000000001` |
| 1084 | Action Comment | `action_comment` | `text` | N | N | - | N | - | N | N | N | Y | Comment entered during review/approval. For CANCEL, stores the cancellation reason and is required | `No issues found in review` |
| 1085 | Rejection Reason | `rejection_reason` | `text` | N | N | - | N | - | N | N | N | Y | Rejection reason entered for a REJECT action. Required for REJECT | `Evidence files need to be supplemented` |
| 1086 | Electronic Signature ID | `signature_id` | `uuid` | N | Y | `electronic_signature.signature_id` | Y | - | N | Y | N | Y | Electronic signature record linked to the action. Required for every action (rule_approval_action_3); signer_id must be the same as actor_id, and the target table, record and version must match the workflow target. For SUBMIT/REVIEW/APPROVE/REJECT/CANCEL, the signature action must be the same as action_type. | `00000000-0000-0000-0000-000000000001` |
| 1087 | Action Time | `acted_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | Y | N | Y | Time when the submission, review, approval, rejection or withdrawal was actually processed | `2026-09-01T10:00:00Z` |
| 1088 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Record creation time (UTC) | `2026-09-01T10:00:00Z` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `rule_approval_action_1` | Business validation | - | For REVIEW/APPROVE/REJECT, workflow_step_assignee_id is required. For SUBMIT/CANCEL it is NULL. |
| `rule_approval_action_2` | Business validation | - | Only one valid REVIEW/APPROVE/REJECT action record exists per assignment. |
| `rule_approval_action_3` | Business validation | - | SUBMIT/REVIEW/APPROVE/REJECT/CANCEL require an electronic signature. For CANCEL (withdrawal), a user with authoring permission for the target enters the withdrawal reason (action_comment) and their own electronic signature. A system automatic withdrawal creates no action record (workflow_instance business rules). |
| `uq_approval_assignee_action` | UNIQUE | `workflow_step_assignee_id, action_type` | UNIQUE (workflow_step_assignee_id) WHERE action_type IN ('REVIEW','APPROVE','REJECT') |
| `ck_approval_action_type` | CHECK | `action_type` | CHECK (action_type IN ('SUBMIT','REVIEW','APPROVE','REJECT','CANCEL')) |
| `ck_approval_action_reject_reason` | CHECK | `action_type, rejection_reason` | CHECK (action_type <> 'REJECT' OR (rejection_reason IS NOT NULL AND length(trim(rejection_reason)) > 0)) |
| `ck_approval_action_cancel_reason` | CHECK | `action_type, action_comment` | CHECK (action_type <> 'CANCEL' OR (action_comment IS NOT NULL AND length(trim(action_comment)) > 0)) |

#### Business Rules

The workflow_step_id of the assignment and the workflow_step_id of the history record must be the same. For REVIEW/APPROVE/REJECT, the actual actor is the primary assignee or the substitute assignee; for SUBMIT and CANCEL, the actor is a user with authoring permission for the target; in all cases the actor must match the electronic signature's signer_id.

SUBMIT is recorded on the first step, and CANCEL on the current step (the first step if not yet started). The signature's target table, PK, version and action must match workflow_instance and action_type.

A rejection on the same assignment is not overwritten with an approval. On resubmission, a new revision or new request of the target and a new workflow are created, and a terminated workflow is not reused. After locking the target step and assignment, the current progress status, whether it is still unprocessed and the substitute's eligibility are re-checked, and the signature, action history, and step and overall status transitions are saved atomically.

[↑ Back to top](#top)

---

<a id="table-project_workflow_config"></a>
### 67. Project Approval Route Configuration (`project_workflow_config`)

| Item | Definition |
|---|---|
| Description | Project default and per-activity author/review/approval route configuration |
| Primary Key | `config_id` |
| Main References (FK) | `project_id, project_activity_id, applied_signature_id, created_by, updated_by` |
| GxP Criticality | Critical |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 1089 | Approval Route Config ID | `config_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Unique identifier of this row | `00000000-0000-0000-0000-000000000001` |
| 1090 | Project ID | `project_id` | `uuid` | N | Y | `validation_project.project_id` | Y | - | N | Y | N | Y | References validation_project.project_id | `00000000-0000-0000-0000-000000000001` |
| 1091 | Activity ID | `project_activity_id` | `uuid` | N | Y | `project_activity.project_activity_id` | N | - | N | Y | N | Y | Specified for a per-activity configuration. NULL for the project default configuration | `00000000-0000-0000-0000-000000000001` |
| 1092 | Config Version | `config_version` | `integer` | N | N | - | Y | `1` | N | N | N | Y | Configuration version, incremented when it is changed after being applied | `1` |
| 1093 | Route Definition | `route_definition` | `jsonb` | N | N | - | Y | - | N | N | N | Y | Author stage (author_stage), array of review stages (review_stages), array of approval stages (approval_stages). Each stage stores its order, SERIAL/PARALLEL and an array of primary/substitute assignees | - |
| 1094 | Applied | `is_applied` | `boolean` | N | N | - | Y | `FALSE` | N | N | N | Y | Whether this configuration is currently applied. When a new configuration is applied, the previous row is switched to FALSE, and its earlier application signature, time and original content are preserved. | `FALSE` |
| 1095 | Application Signature ID | `applied_signature_id` | `uuid` | N | Y | `electronic_signature.signature_id` | N | - | N | Y | N | Y | References electronic_signature.signature_id | `00000000-0000-0000-0000-000000000001` |
| 1096 | Applied At | `applied_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Application time value | `2026-09-01T00:00:00Z` |
| 1097 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Creation time value | `2026-09-01T00:00:00Z` |
| 1098 | Created By | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |
| 1099 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Update time value | `2026-09-01T00:00:00Z` |
| 1100 | Updated By | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `rule_project_workflow_config_1` | Business validation | - | The project_activity_id of a per-activity configuration must belong to the same project_id. |
| `rule_project_workflow_config_2` | Business validation | `project_id, project_activity_id, config_version` | (project_id, config_version) is unique for project default configurations, and (project_activity_id, config_version) for per-activity configurations. There is at most one currently applied configuration per project / per activity. |
| `rule_project_workflow_config_3` | Business validation | `is_applied` | When is_applied=TRUE, applied_signature_id and applied_at are required. |
| `uq_workflow_config_project_version` | UNIQUE | `project_id, config_version, project_activity_id` | UNIQUE (project_id, config_version) WHERE project_activity_id IS NULL |
| `uq_workflow_config_activity_version` | UNIQUE | `project_activity_id, config_version` | UNIQUE (project_activity_id, config_version) WHERE project_activity_id IS NOT NULL |
| `uq_workflow_config_project_applied` | UNIQUE | `project_id, project_activity_id, is_applied` | UNIQUE (project_id) WHERE project_activity_id IS NULL AND is_applied=TRUE |
| `uq_workflow_config_activity_applied` | UNIQUE | `project_activity_id, is_applied` | UNIQUE (project_activity_id) WHERE project_activity_id IS NOT NULL AND is_applied=TRUE |

#### Business Rules

If a per-activity approval route exists it is used; otherwise the project default approval route is used. No execution stage configuration is created for RTM.

Each stage in route_definition has the structure {step_order, execution_mode, assignees:[{user_id, substitute_user_id, assignee_order}]}. User identifiers inside the JSON are not physical FKs, so existence, permissions and duplicates are checked on save. The author, reviewers, approvers and substitute assignees must be distinct active personal accounts with project permissions.

The author stage designates author candidates. The actual submitter is recorded in workflow_instance.requested_by. For execution, the approval route is copied to workflow_step and workflow_step_assignee.

Switching the applied configuration is performed with the project locked. Clearing the previous is_applied and applying the new configuration are saved in the same transaction. is_applied is a management state and, by design, is not included in the signed original content of CONFIG_APPLY. The already applied route_definition, config_version, signature and application time are not changed, and a per-activity configuration must reference a project_activity of the same project.

[↑ Back to top](#top)

---

## Traceability

<a id="table-traceability_link"></a>
### 68. Common Traceability Link (`traceability_link`)

| Item | Definition |
|---|---|
| Description | Management of links, selected on the screen, between URS, design documents, DQ, FRA and test items, and of the source relationships for the dashboard RTM |
| Primary Key | `traceability_link_id` |
| Main References (FK) | `project_id, created_by, updated_by` |
| GxP Criticality | Critical |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 1101 | Traceability Link ID | `traceability_link_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Unique identifier of a traceability link between URS, FDS, DDS, DQ, FRA, IQ, OQ and PQ items. For non-deleted data, duplicate (project_id, source_entity_type, source_entity_id, target_entity_type, target_entity_id, link_type) combinations are not allowed. | `00000000-0000-0000-0000-000000000001` |
| 1102 | Project ID | `project_id` | `uuid` | N | Y | `validation_project.project_id` | Y | - | N | Y | N | Y | ID of the project to which the traceability link belongs | `00000000-0000-0000-0000-000000000001` |
| 1103 | Source Entity Type | `source_entity_type` | `varchar(50)` | N | N | - | Y | - | N | Y | N | Y | Link target type: REQUIREMENT, FDS_SPEC, DDS_SPEC, DQ_ITEM, FRA_ITEM, IQ_ITEM, OQ_ITEM, PQ_ITEM. Links the PK of a specific revision row of each type. | `REQUIREMENT` |
| 1104 | Source Entity ID | `source_entity_id` | `uuid` | N | N | - | Y | - | N | Y | N | Y | PK of a specific revision row in the table corresponding to the target type. A polymorphic reference, not a physical FK; it must not be replaced with a logical key or display number. | `00000000-0000-0000-0000-000000000001` |
| 1105 | Target Entity Type | `target_entity_type` | `varchar(50)` | N | N | - | Y | - | N | Y | N | Y | Link target type: REQUIREMENT, FDS_SPEC, DDS_SPEC, DQ_ITEM, FRA_ITEM, IQ_ITEM, OQ_ITEM, PQ_ITEM. Links the PK of a specific revision row of each type. | `OQ_ITEM` |
| 1106 | Target Entity ID | `target_entity_id` | `uuid` | N | N | - | Y | - | N | Y | N | Y | PK of a specific revision row in the table corresponding to the target type. A polymorphic reference, not a physical FK; it must not be replaced with a logical key or display number. | `00000000-0000-0000-0000-000000000001` |
| 1107 | Link Type | `link_type` | `varchar(50)` | N | N | - | Y | - | N | Y | N | Y | IMPLEMENTED_BY, ASSESSED_BY, VERIFIED_BY, MITIGATED_BY | `VERIFIED_BY` |
| 1108 | Link Rationale | `link_reason` | `text` | N | N | - | N | - | N | N | N | Y | Business rationale for linking the two deliverable items | `URS requirement verified by IQ test` |
| 1109 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Traceability link creation time (UTC) | `2026-09-01T10:00:00Z` |
| 1110 | Author ID | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | ID of the user who created the traceability link | `00000000-0000-0000-0000-000000000001` |
| 1111 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Traceability link last update time (UTC) | `2026-09-01T10:00:00Z` |
| 1112 | Updated By ID | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | ID of the user who last updated the traceability link | `00000000-0000-0000-0000-000000000001` |
| 1113 | Deleted At | `deleted_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Traceability link soft-deletion time | `2026-09-02T10:00:00Z` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `uq_traceability_link_1` | UNIQUE | `project_id, source_entity_type, source_entity_id, target_entity_type, target_entity_id, link_type` | UNIQUE(project_id, source_entity_type, source_entity_id, target_entity_type, target_entity_id, link_type) WHERE deleted_at IS NULL |
| `rule_traceability_link_2` | Business validation | - | Both ends of a link must belong to the same project and must exist as a registered target type and an actual revision row. |
| `rule_traceability_link_3` | Business validation | - | VERIFIED_BY for REQUIREMENT → IQ_ITEM / OQ_ITEM / PQ_ITEM is the screen relationship that links multiple URS items to a single test. |
| `rule_traceability_link_4` | Business validation | - | FDS_SPEC / DDS_SPEC refer to fds_spec.fds_id / dds_spec.dds_id. |
| `rule_traceability_link_5` | Business validation | - | The dashboard RTM queries the links and the currently valid source and execution statuses. No RTM-specific documents, tests or approval statuses are additionally created. |
| `rule_traceability_link_6` | Business validation | - | When a link is revised, the source relationships of past approval targets are not deleted or overwritten. A new relationship is created for the new revision and past links are preserved. |
| `ck_traceability_link_source_type` | CHECK | `source_entity_type` | CHECK (source_entity_type IN ('REQUIREMENT','FDS_SPEC','DDS_SPEC','DQ_ITEM','FRA_ITEM','IQ_ITEM','OQ_ITEM','PQ_ITEM')) |
| `ck_traceability_link_target_type` | CHECK | `target_entity_type` | CHECK (target_entity_type IN ('REQUIREMENT','FDS_SPEC','DDS_SPEC','DQ_ITEM','FRA_ITEM','IQ_ITEM','OQ_ITEM','PQ_ITEM')) |
| `ck_traceability_link_type` | CHECK | `link_type` | CHECK (link_type IN ('IMPLEMENTED_BY','ASSESSED_BY','VERIFIED_BY','MITIGATED_BY')) |

#### Business Rules

Coverage is aggregated based on whether URS items are linked to tests, and is distinguished from the test PASS ratio or the approved ratio. Direct URS links of FDS/DDS documents are stored only for relationships selected on the file approval screen.

[↑ Back to top](#top)

---

## Deviation

<a id="table-deviation"></a>
### 69. Deviation Management (`deviation`)

| Item | Definition |
|---|---|
| Description | Management of the reason and immediate action following a test FAIL, re-execution, corrective and preventive action, completion report, and closure processing |
| Primary Key | `deviation_id` |
| Main References (FK) | `project_id, approved_by, created_by, updated_by, action_workflow_id, action_signature_id, completion_signature_id, closure_signature_id, current_action_round_id, current_completion_revision_id` |
| GxP Criticality | Critical |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 1114 | Deviation ID | `deviation_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Unique identifier of the deviation | `00000000-0000-0000-0000-000000000001` |
| 1115 | Project ID | `project_id` | `uuid` | N | Y | `validation_project.project_id` | Y | - | N | Y | N | Y | Validation project in which the deviation occurred | `00000000-0000-0000-0000-000000000001` |
| 1116 | Originating Entity Type | `source_entity_type` | `varchar(50)` | N | N | - | Y | - | N | Y | N | Y | Type of the original execution that failed: IQ_EXECUTION, OQ_EXECUTION, PQ_EXECUTION. | `OQ_EXECUTION` |
| 1117 | Originating Entity ID | `source_entity_id` | `uuid` | N | N | - | Y | - | N | Y | N | Y | execution_id in the corresponding execution table. A polymorphic reference pointing to a specific attempt or corrected result; not a physical FK. | `00000000-0000-0000-0000-000000000001` |
| 1118 | Deviation Number | `deviation_no` | `varchar(50)` | N | N | - | Y | - | N | Y | N | Y | Deviation management number within the project. Issued per stage in the format {stage}-DEV-{sequence} (e.g. IQ-DEV-001) | `IQ-DEV-001` |
| 1119 | Deviation Title | `title` | `varchar(200)` | N | N | - | N | - | N | N | N | Y | Report display title built from the test item name and the deviation number. Not a separately required input. | `Expected result mismatch` |
| 1120 | Deviation Reason | `description` | `text` | N | N | - | Y | - | N | N | N | Y | Display summary of the deviation reason from the current action revision. The original failure reason is retrieved from the execution record of source_entity_id. | `Mismatch between expected and actual results during OQ execution` |
| 1121 | Deviation Status | `deviation_status` | `varchar(30)` | N | N | - | Y | `'ACTION_PENDING'` | N | Y | N | Y | ACTION_PENDING (awaiting reason/action approval), RERUN_ALLOWED (re-execution allowed), COMPLETION_PENDING (awaiting completion report), CLOSED (closed). | `ACTION_PENDING` |
| 1122 | Approved At | `approved_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Final signature time of the completion report approval or of the closure processing for which a reason was entered. | `2026-09-03T17:00:00Z` |
| 1123 | Approver ID | `approved_by` | `uuid` | N | Y | `app_user.user_id` | N | - | N | Y | N | Y | User who gave the final signature for the completion report approval or the closure processing. | `00000000-0000-0000-0000-000000000001` |
| 1124 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Deviation creation time (UTC) | `2026-09-01T10:00:00Z` |
| 1125 | Created By ID | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | User who registered the deviation | `00000000-0000-0000-0000-000000000001` |
| 1126 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Deviation last update time (UTC) | `2026-09-01T10:00:00Z` |
| 1127 | Updated By ID | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | User who last updated the deviation | `00000000-0000-0000-0000-000000000001` |
| 1128 | Deleted At | `deleted_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Deviation soft-deletion time | `2026-09-02T10:00:00Z` |
| 1129 | Immediate Action | `immediate_action` | `text` | N | N | - | Y | - | N | N | N | Y | Display summary of the immediate action from the current action revision. The approved original content of each round is preserved in deviation_action_round. | - |
| 1130 | Reason/Action Approval Status | `action_approval_status` | `varchar(20)` | N | N | - | Y | `'DRAFT'` | N | N | N | Y | Summary of the approval status of the current action revision. DRAFT / REVIEW / APPROVAL / APPROVED / REJECTED / CANCELLED. Not edited independently. | `DRAFT` |
| 1131 | Reason/Action Approval Workflow | `action_workflow_id` | `uuid` | N | Y | `workflow_instance.workflow_instance_id` | N | - | N | Y | N | Y | Current approval procedure synchronized from the workflow_instance_id of current_action_round_id. Previous rounds are retrieved from deviation_action_round; this column is not edited independently. | `00000000-0000-0000-0000-000000000001` |
| 1132 | Reason/Action Final Signature | `action_signature_id` | `uuid` | N | Y | `electronic_signature.signature_id` | N | - | N | Y | N | Y | Final approval signature synchronized from the signature_id of the current action round. Past signatures are preserved per round. | `00000000-0000-0000-0000-000000000001` |
| 1133 | Latest Re-execution ID | `rerun_execution_id` | `uuid` | N | N | - | N | - | N | N | N | Y | PK of the valid result revision of the latest re-execution. Must belong to the same logical test and attempt_no as the round's initial re-execution. If the initial execution row of the re-execution is aborted (ABORTED), the link is released; if a result correction is finalized as RECORDED, it is updated to the correction row, except after the deviation is closed (CLOSED). Cancelling a correction that is still being written has no effect. The table is identified by source_entity_type. | `00000000-0000-0000-0000-000000000001` |
| 1134 | Corrective and Preventive Action | `corrective_action` | `text` | N | N | - | N | - | N | N | N | Y | Corrective and preventive action synchronized from the approved completion report revision (deviation_completion_revision). Authoring and editing are done in the revision table; not edited independently. | - |
| 1135 | Completion Report | `completion_report` | `text` | N | N | - | N | - | N | N | N | Y | Completion report synchronized from the approved completion report revision. Authoring and editing are done in the revision table; not edited independently. | - |
| 1136 | Completion Report Approval Signature | `completion_signature_id` | `uuid` | N | Y | `electronic_signature.signature_id` | N | - | N | Y | N | Y | Synchronized from the final approval signature (signature_id) of the approved completion report revision. | `00000000-0000-0000-0000-000000000001` |
| 1137 | Closure Processing Reason | `closure_reason` | `text` | N | N | - | N | - | N | N | N | Y | Closure reason synchronized from the approved closure-without-re-execution revision (closure_kind=CLOSE). Authoring and editing are done in the revision table; not edited independently. | - |
| 1138 | Closure Processing Signature | `closure_signature_id` | `uuid` | N | Y | `electronic_signature.signature_id` | N | - | N | Y | N | Y | Synchronized from the final approval signature of the approved closure-without-re-execution revision. Distinct from the completion report approval. | `00000000-0000-0000-0000-000000000001` |
| 1139 | Current Deviation Action Revision | `current_action_round_id` | `uuid` | N | Y | `deviation_action_round.action_round_id` | N | - | N | Y | N | Y | Current original-content revision in the last action round of this deviation. Required at the end of the transaction that creates the initial failure and the first action draft | - |
| 1140 | Current Closure Report Revision | `current_completion_revision_id` | `uuid` | N | Y | `deviation_completion_revision.completion_revision_id` | N | - | N | Y | N | Y | Current closure report revision of this deviation (is_current_revision=TRUE). NULL before a closure report is written | `00000000-0000-0000-0000-000000000001` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `uq_deviation_1` | UNIQUE | `project_id, deviation_no` | UNIQUE(project_id, deviation_no) |
| `uq_deviation_source` | UNIQUE | `source_entity_type, source_entity_id` | UNIQUE (source_entity_type, source_entity_id) WHERE deleted_at IS NULL |
| `rule_deviation_8` | Business validation | `source_entity_type, source_entity_id, deviation_status` | There is at most 1 deviation that is not closed (deviation_status<>'CLOSED') for the same logical test (item_key). On creation, a lock is taken at the logical-test level and then the check is performed. |
| `ck_deviation_action_approval_status` | CHECK | `action_approval_status` | CHECK (action_approval_status IN ('DRAFT','REVIEW','APPROVAL','APPROVED','REJECTED','CANCELLED')) |
| `rule_deviation_1` | Business validation | `project_id, source_entity_id, rerun_execution_id` | source_entity_id and rerun_execution_id must belong to the same project and the same logical test |
| `rule_deviation_2` | Business validation | - | Transition to RERUN_ALLOWED requires an APPROVED reason/action and action_signature_id. |
| `rule_deviation_3` | Business validation | `source_entity_id, rerun_execution_id, current_action_round_id` | The deviation's original source_entity_id keeps the initial failure record. If the re-execution under an approved action is FAIL, no new deviation is created; instead, the valid result revision of that re-execution is recorded in deviation.rerun_execution_id, a deviation_action_round with the next round_number (failed_execution_id = that re-execution's execution_id) is created, and current_action_round_id is updated to the new round. |
| `rule_deviation_4` | Business validation | `corrective_action, completion_report, completion_signature_id` | After COMPLETION_PENDING, the deviation is closed by the final approval of a completion report revision (closure_kind=COMPLETION), and corrective_action / completion_report / completion_signature_id synchronized from the approved version are required. Immediately before the completion report approval, it is checked that the valid result of the latest re-execution is PASS and that its result registration is complete (execution_status=RECORDED, result electronically signed). The result approval follows the deviation closure (rule_*_execution_5 of each execution table). |
| `rule_deviation_5` | Business validation | `closure_reason, closure_signature_id` | When closing without re-execution, the status must be RERUN_ALLOWED and there must be no re-execution (rerun_execution_id) linked to the current action round; the deviation is closed by the final approval of a closure-without-re-execution revision (closure_kind=CLOSE), and closure_reason / closure_signature_id synchronized from the approved version are required. The two closure paths are kept distinct, and past signatures and results are not deleted. |
| `rule_deviation_6` | Business validation | `approved_by, completion_signature_id, closure_signature_id` | If CLOSED, exactly one of completion_signature_id / closure_signature_id, plus approved_by / approved_at, are required, and they must match the final signer and signature time. |
| `rule_deviation_7` | Business validation | - | The re-execution judgment is retrieved from the qualification_result of rerun_execution_id. The original failure reason and immediate action can be reproduced as of that time from the execution record. |
| `rule_deviation_9` | Business validation | `deviation_status` | deviation_status allows only the following transitions. ACTION_PENDING→RERUN_ALLOWED: final approval of the current action round. RERUN_ALLOWED→ACTION_PENDING: registration of a FAIL re-execution result (in the same transaction as creating the next action round). RERUN_ALLOWED→COMPLETION_PENDING: registration of a PASS re-execution result. RERUN_ALLOWED→CLOSED: approval of closure without re-execution (rule_deviation_5). COMPLETION_PENDING→CLOSED: completion report approval (rule_deviation_4). COMPLETION_PENDING→ACTION_PENDING: correction of the re-execution result to FAIL while no completion report approval workflow is in progress (in the same transaction as creating the next action round). Aborting a re-execution (initial execution row ABORTED) does not change the status (RERUN_ALLOWED is kept), and cancelling a result correction that is still being written does not change the status either. Transitions after CLOSED and any other transitions are not allowed. |
| `rule_deviation_10` | Business validation | `corrective_action, completion_report, closure_reason, current_completion_revision_id` | The original content of the completion report and the closure without re-execution is authored and revised in deviation_completion_revision; the corresponding columns of this table are summaries synchronized from the approved version and are not edited directly. Edits after rejection or cancellation are handled as a new closure report revision. |
| `ck_deviation_source_type` | CHECK | `source_entity_type` | CHECK (source_entity_type IN ('IQ_EXECUTION','OQ_EXECUTION','PQ_EXECUTION')) |
| `ck_deviation_status` | CHECK | `deviation_status` | CHECK (deviation_status IN ('ACTION_PENDING','RERUN_ALLOWED','COMPLETION_PENDING','CLOSED')) |

#### Business Rules

The closing user and closing time are kept consistent with the final electronic signature values.

The initial FAIL registration and the creation of the first action round are processed in a single transaction. current_action_round_id must belong to this deviation and be the row with is_current_revision=TRUE in the last round_number. The current reason, action, approval status, Workflow and signature are synchronized from that row, and past original content is retrieved from the round rows. If the latest re-execution is FAIL, the existing deviation is kept, the next action round is created, and deviation_status is returned to ACTION_PENDING. If the re-execution is PASS, the status transitions to COMPLETION_PENDING.

The approval workflow and signature for the completion report and the closure without re-execution target the PK of deviation_completion_revision and follow the electronic signature version rules. signed_payload fixes the basis action round, the initial failure PK, the exact result revision PK of the latest re-execution, and the completion report or closure reason. Closing by completion report requires the latest re-execution to be PASS. After CLOSED, the reason, action, completion report, signatures and result references are not modified.

[↑ Back to top](#top)

---

<a id="table-deviation_action_round"></a>
### 70. Deviation Action Round (`deviation_action_round`)

| Item | Definition |
|---|---|
| Description | Revision and approval of the original action content per failed execution, and the link to the permitted re-execution |
| Primary Key | `action_round_id` |
| Main References (FK) | `deviation_id, workflow_instance_id, signature_id, created_by, updated_by` |
| GxP Criticality | Critical |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period. Approved original content and past link history are not deleted. |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 1141 | Deviation Action Revision ID | `action_round_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Identifier of a specific original-content revision written within one action round | - |
| 1142 | Deviation ID | `deviation_id` | `uuid` | N | Y | `deviation.deviation_id` | Y | - | N | Y | N | Y | Source deviation | - |
| 1143 | Action Round | `round_number` | `integer` | N | N | - | Y | - | N | N | N | Y | 1 for the initial failure. If the re-execution after approval fails, the next round is created. | `1` |
| 1144 | Original-Content Revision within Round | `revision_number` | `integer` | N | N | - | Y | `1` | N | N | N | Y | Incremented when the content is edited and resubmitted after rejection for the same failure. | `1` |
| 1145 | Is Current Revision in Round | `is_current_revision` | `boolean` | N | N | - | Y | `TRUE` | N | N | N | Y | Only one current authored revision exists per deviation and action round | - |
| 1146 | Failed Execution ID of the Round | `failed_execution_id` | `uuid` | N | N | - | Y | - | N | N | N | Y | Execution PK corresponding to deviation.source_entity_type. For the first round, the initial failure; for later rounds, the failed re-execution of the previous round. A polymorphic reference, not a physical FK | - |
| 1147 | Deviation Reason per Round | `description` | `text` | N | N | - | Y | - | N | N | N | Y | Original reason content subject to approval for that failure | - |
| 1148 | Immediate Action per Round | `immediate_action` | `text` | N | N | - | Y | - | N | N | N | Y | Original content of the action taken for that failure | - |
| 1149 | Action Approval Status | `approval_status` | `varchar(20)` | N | N | - | Y | `'DRAFT'` | N | N | N | Y | DRAFT / REVIEW / APPROVAL / APPROVED / REJECTED / CANCELLED. REJECTED and CANCELLED are terminal states of this original-content revision | - |
| 1150 | Action Approval Procedure | `workflow_instance_id` | `uuid` | N | Y | `workflow_instance.workflow_instance_id` | N | - | N | Y | N | Y | DEVIATION_ACTION approval workflow targeting this action_round_id and ACTION-{round_number}-{revision_number} | - |
| 1151 | Action Final Approval Signature | `signature_id` | `uuid` | N | Y | `electronic_signature.signature_id` | N | - | N | Y | N | Y | Final approval signature of the corresponding original action content revision | - |
| 1152 | Re-execution ID Permitted by Approval | `rerun_execution_id` | `uuid` | N | N | - | N | - | N | N | N | Y | PK of the re-execution started under this approval. The table is identified by source_entity_type. NULL when closed without re-execution, or when the link was released because the re-execution was aborted (ABORTED) | - |
| 1153 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Original-content revision creation time | - |
| 1154 | Author | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | Author of the original action content | - |
| 1155 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Time of draft editing or management status change | - |
| 1156 | Updated By | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | Processing user | - |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `uq_deviation_action_revision` | UNIQUE | `deviation_id, round_number, revision_number` | UNIQUE (deviation_id, round_number, revision_number) |
| `uq_deviation_action_current` | UNIQUE | `deviation_id, round_number, is_current_revision` | UNIQUE (deviation_id, round_number) WHERE is_current_revision=TRUE |
| `uq_deviation_action_approved` | UNIQUE | `deviation_id, round_number, approval_status` | UNIQUE (deviation_id, round_number) WHERE approval_status='APPROVED' |
| `ck_deviation_action_sequence` | CHECK | `round_number, revision_number` | CHECK (round_number >= 1 AND revision_number >= 1) |
| `ck_deviation_action_status` | CHECK | `approval_status` | CHECK (approval_status IN ('DRAFT','REVIEW','APPROVAL','APPROVED','REJECTED','CANCELLED')) |
| `ck_deviation_action_approval` | CHECK | `approval_status, workflow_instance_id, signature_id` | CHECK (approval_status <> 'APPROVED' OR (workflow_instance_id IS NOT NULL AND signature_id IS NOT NULL)) |
| `ck_deviation_action_rerun` | CHECK | `rerun_execution_id, approval_status` | CHECK (rerun_execution_id IS NULL OR approval_status='APPROVED') |
| `rule_deviation_action_chain` | Business validation | `failed_execution_id, rerun_execution_id` | Failures and re-executions belong to the same project, stage and logical test as the deviation. The first failure is the deviation's source_entity_id; a failure in a later round is the re-execution of the immediately preceding approved round, or a corrected result revision belonging to the same protocol and attempt_no as that re-execution, and must be FAIL. Revisions within the same round keep the same failed_execution_id. |

#### Business Rules

The original action content is locked after submission. To change the content after rejection or cancellation, a new revision_number and PK are created under the same round_number, and the previous row, Workflow and signature are preserved. An approved round does not get a new original-content revision. A re-execution FAIL is linked to the next round_number.

The approval Workflow and signature point to this table's exact action_round_id and ACTION-{round_number}-{revision_number}, not to deviation. The original reason/action content and failed_execution_id are included in the signed original content. After approval, the original action content, failure reference, approval status and final signature are not changed. Thereafter, only the initial re-execution link and management metadata such as the updater and update time may be updated. Once first linked, rerun_execution_id is not overwritten with a different attempt. However, if the initial execution row (record_revision=1) of the linked re-execution is ABORTED, the link may be released (NULL) and a new re-execution linked (cancelling a result correction row does not affect the link); the value before release and the aborted execution row are preserved in the Audit Trail and the corresponding execution table.

For REVIEW, APPROVAL and APPROVED, workflow_instance_id is required, and the target, scope and version of the approval Workflow, as well as the final signature and signed original content, must match this action revision.

Re-execution creation locks the deviation and the approved round, checks deviation_status=RERUN_ALLOWED, the approval status, the current round, the absence of an existing re-execution and the absence of a submitted closure-without-re-execution revision, and then processes test execution creation, round linking, cancellation (CANCELLED) of any not-yet-submitted (DRAFT) closure-without-re-execution revision and the deviation summary update in a single transaction. An execution correction uses a new execution PK but keeps the original re-execution link, and the correction lineage is retrieved via the record_revision of the same attempt_no. The determination of the next failure and the completion report explicitly identify the valid result revision as of that point in time.

[↑ Back to top](#top)

---

<a id="table-deviation_completion_revision"></a>
### 71. Deviation Closure Report Revision (`deviation_completion_revision`)

| Item | Definition |
|---|---|
| Description | Revision and approval of the original content of the deviation completion report (corrective and preventive action, completion report) and of the reason for closure without re-execution |
| Primary Key | `completion_revision_id` |
| Main References (FK) | `deviation_id, action_round_id, workflow_instance_id, signature_id, created_by, updated_by` |
| GxP Criticality | Critical |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period. Submitted or approved original content and rejected or cancelled revisions are not deleted. |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 1157 | Closure Report Revision ID | `completion_revision_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Identifier of a specific original-content revision of the closure report | `00000000-0000-0000-0000-000000000001` |
| 1158 | Deviation ID | `deviation_id` | `uuid` | N | Y | `deviation.deviation_id` | Y | - | N | Y | N | Y | Deviation to be closed | `00000000-0000-0000-0000-000000000001` |
| 1159 | Closure Kind | `closure_kind` | `varchar(20)` | N | N | - | Y | - | N | Y | N | Y | COMPLETION=completion report after successful re-execution, CLOSE=closure without re-execution | `COMPLETION` |
| 1160 | Revision Number | `revision_number` | `integer` | N | N | - | Y | `1` | N | N | N | Y | Increments from 1 per deviation. Editing after rejection or cancellation creates a new row with the next number | `1` |
| 1161 | Is Current Revision | `is_current_revision` | `boolean` | N | N | - | Y | `TRUE` | N | Y | N | Y | Whether this is the current closure report revision of the same deviation | `TRUE` |
| 1162 | Basis Action Round | `action_round_id` | `uuid` | N | Y | `deviation_action_round.action_round_id` | Y | - | N | Y | N | Y | Current action round at the time of authoring (deviation.current_action_round_id) | `00000000-0000-0000-0000-000000000001` |
| 1163 | Basis Re-execution Result ID | `rerun_execution_id` | `uuid` | N | N | - | N | - | N | Y | N | Y | PK of the valid re-execution result revision that is the basis for COMPLETION. A polymorphic reference whose table is identified by deviation.source_entity_type; not a physical FK. NULL for CLOSE | `00000000-0000-0000-0000-000000000001` |
| 1164 | Corrective and Preventive Action | `corrective_action` | `text` | N | N | - | N | - | N | N | N | Y | Original corrective and preventive action content for COMPLETION. Required on submission | `Inspected 3 units of the same equipment model; added an alarm threshold item to the installation checklist` |
| 1165 | Completion Report | `completion_report` | `text` | N | N | - | N | - | N | N | N | Y | Original completion report content for COMPLETION. Required on submission | `Alarm threshold setting error. Corrected to 8 degrees and retest passed` |
| 1166 | Closure Reason | `closure_reason` | `text` | N | N | - | N | - | N | N | N | Y | Original content of the reason for closing without re-execution, for CLOSE. Required on submission | - |
| 1167 | Revision Reason | `revision_reason` | `text` | N | N | - | N | - | N | N | N | Y | Reason for rewriting after rejection or cancellation. Required if revision_number ≥ 2 | `Incorporated QA rejection comments` |
| 1168 | Approval Status | `approval_status` | `varchar(20)` | N | N | - | Y | `'DRAFT'` | N | Y | N | Y | DRAFT / REVIEW / APPROVAL / APPROVED / REJECTED / CANCELLED. REJECTED and CANCELLED are terminal states of this revision | `DRAFT` |
| 1169 | Approval Workflow ID | `workflow_instance_id` | `uuid` | N | Y | `workflow_instance.workflow_instance_id` | N | - | N | Y | N | Y | DEVIATION_COMPLETION or DEVIATION_CLOSE approval workflow targeting this revision | `00000000-0000-0000-0000-000000000001` |
| 1170 | Final Approval Signature ID | `signature_id` | `uuid` | N | Y | `electronic_signature.signature_id` | N | - | N | Y | N | Y | Final approval electronic signature of this revision | `00000000-0000-0000-0000-000000000001` |
| 1171 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Original-content revision creation time | `2026-09-03T10:00:00Z` |
| 1172 | Author | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | Closure report author | `00000000-0000-0000-0000-000000000001` |
| 1173 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Time of draft editing or management status change | `2026-09-03T10:00:00Z` |
| 1174 | Updated By | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | Processing user | `00000000-0000-0000-0000-000000000001` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `uq_deviation_completion_revision` | UNIQUE | `deviation_id, revision_number` | UNIQUE (deviation_id, revision_number) |
| `uq_deviation_completion_current` | UNIQUE | `deviation_id, is_current_revision` | UNIQUE (deviation_id) WHERE is_current_revision=TRUE |
| `uq_deviation_completion_approved` | UNIQUE | `deviation_id, approval_status` | UNIQUE (deviation_id) WHERE approval_status='APPROVED' |
| `ck_deviation_completion_sequence` | CHECK | `revision_number` | CHECK (revision_number >= 1) |
| `ck_deviation_completion_kind` | CHECK | `closure_kind` | CHECK (closure_kind IN ('COMPLETION','CLOSE')) |
| `ck_deviation_completion_status` | CHECK | `approval_status` | CHECK (approval_status IN ('DRAFT','REVIEW','APPROVAL','APPROVED','REJECTED','CANCELLED')) |
| `ck_deviation_completion_content` | CHECK | `closure_kind, corrective_action, completion_report, rerun_execution_id, closure_reason` | CHECK ((closure_kind='COMPLETION' AND closure_reason IS NULL) OR (closure_kind='CLOSE' AND corrective_action IS NULL AND completion_report IS NULL AND rerun_execution_id IS NULL)) |
| `ck_deviation_completion_approval` | CHECK | `approval_status, workflow_instance_id, signature_id` | CHECK (approval_status <> 'APPROVED' OR (workflow_instance_id IS NOT NULL AND signature_id IS NOT NULL)) |
| `ck_deviation_completion_revision_reason` | CHECK | `revision_number, revision_reason` | CHECK (revision_number = 1 OR (revision_reason IS NOT NULL AND length(trim(revision_reason)) > 0)) |
| `rule_deviation_completion_submit` | Business validation | `closure_kind, approval_status` | On submission, action_round_id must equal deviation.current_action_round_id. For COMPLETION, deviation_status must be COMPLETION_PENDING, corrective_action, completion_report and rerun_execution_id are required, and rerun_execution_id must be the valid result revision of the latest re-execution. For CLOSE, deviation_status must be RERUN_ALLOWED, there must be no re-execution linked to the current action round, and closure_reason is required. The same status and re-execution conditions are also checked when a CLOSE revision is created. |
| `rule_deviation_completion_lock` | Business validation | `approval_status` | The original content is locked after submission (REVIEW). Editing after rejection or cancellation creates a new row with the next revision_number of the same deviation, and the previous row, Workflow and signature are preserved. At most 1 revision per deviation may be in progress (DRAFT, REVIEW, APPROVAL). |
| `rule_deviation_completion_sync` | Business validation | `approval_status` | In the final approval transaction, the deviation's corrective_action and completion_report or closure_reason, completion_signature_id or closure_signature_id, and approved_by and approved_at are synchronized from this revision, and deviation_status is transitioned to CLOSED (rule_deviation_9). |
| `rule_deviation_completion_reopen` | Business validation | `approval_status` | When deviation_status returns to ACTION_PENDING (rule_deviation_9), any not-yet-submitted DRAFT revision is terminated as CANCELLED. When registering a PASS re-execution result moves the deviation to COMPLETION_PENDING, any not-yet-submitted DRAFT CLOSE revision is terminated as CANCELLED in the same transaction. |

#### Business Rules

The completion report and the closure without re-execution manage original-content revisions in the same way as the deviation action (deviation_action_round). On the screen it appears as "editing" a rejected report, but a new revision row is created in the DB, and the 1st and 2nd original contents can be compared directly in this table.

The approval workflow and electronic signature target this table's completion_revision_id, not deviation, and target_version is COMPLETE-{action round}-{revision_number} or CLOSE-{action round}-{revision_number}. signed_payload fixes the basis action round, the initial failure PK, the basis re-execution result revision PK, and the corrective and preventive action and completion report, or the closure reason.

[↑ Back to top](#top)

---

## Document

<a id="table-deliverable_document"></a>
### 72. Deliverable Document (`deliverable_document`)

| Item | Definition |
|---|---|
| Description | Document number and persistent identification of deliverables per activity |
| Primary Key | `document_id` |
| Main References (FK) | `project_id, project_activity_id, created_by, updated_by` |
| GxP Criticality | Critical |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 1175 | Document ID | `document_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Unique identifier of this row | `00000000-0000-0000-0000-000000000001` |
| 1176 | Project ID | `project_id` | `uuid` | N | Y | `validation_project.project_id` | Y | - | N | Y | N | Y | References validation_project.project_id | `00000000-0000-0000-0000-000000000001` |
| 1177 | Activity ID | `project_activity_id` | `uuid` | N | Y | `project_activity.project_activity_id` | Y | - | N | Y | N | Y | References project_activity.project_activity_id | `00000000-0000-0000-0000-000000000001` |
| 1178 | Document Category | `document_type` | `varchar(30)` | N | N | - | Y | - | N | N | N | Y | STAGE_DELIVERABLE / RECORD / SUMMARY. IQ/OQ/PQ approve the plan (protocol) per test, and no separate protocol document is created | `RECORD` |
| 1179 | Document Number | `document_number` | `varchar(100)` | N | N | - | N | - | N | N | N | Y | Document number on the deliverable screen. NULL allowed before approval. IQ/OQ/PQ result documents use the format {stage}-R-{sequence} (e.g. IQ-R-001) | `OQ-R-001` |
| 1180 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Created At | `2026-09-01T00:00:00Z` |
| 1181 | Created By | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |
| 1182 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Updated At | `2026-09-01T00:00:00Z` |
| 1183 | Updated By | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `rule_deliverable_document_1` | Business validation | - | The document's project_activity_id must belong to the same project_id. RTM is not included as an independent activity / required deliverable. |
| `rule_deliverable_document_2` | Business validation | - | If a document number exists, it is kept unique within the project. |
| `ck_deliverable_document_type` | CHECK | `document_type` | CHECK (document_type IN ('STAGE_DELIVERABLE','RECORD','SUMMARY')) |

[↑ Back to top](#top)

---

<a id="table-deliverable_revision"></a>
### 73. Deliverable Revision (`deliverable_revision`)

| Item | Definition |
|---|---|
| Description | Target of section/body editing, per-version viewing, author signature and document approval |
| Primary Key | `document_revision_id` |
| Main References (FK) | `document_id, workflow_instance_id, approved_by, file_id, created_by, updated_by, system_baseline_id` |
| GxP Criticality | Critical |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 1184 | Document Revision ID | `document_revision_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Unique identifier of this row | `00000000-0000-0000-0000-000000000001` |
| 1185 | Document ID | `document_id` | `uuid` | N | Y | `deliverable_document.document_id` | Y | - | N | Y | N | Y | References deliverable_document.document_id | `00000000-0000-0000-0000-000000000001` |
| 1186 | Document Title | `title` | `varchar(255)` | N | N | - | Y | - | N | N | N | Y | Document Title | `Operational Qualification Result Report` |
| 1187 | Document Display Version | `version` | `varchar(100)` | N | N | - | Y | - | N | N | N | Y | Document display version. Incremented only on final approval (revision rule in section 2) and unique only among approved revisions (uq_deliverable_revision_1_2) | `v1.0` |
| 1188 | Revision Number | `revision_number` | `integer` | N | N | - | Y | - | N | N | N | Y | Revision Number | `1` |
| 1189 | Revision Reason | `revision_reason` | `text` | N | N | - | N | - | N | N | N | Y | Revision Reason | `Test results incorporated` |
| 1190 | Is Latest Working Version | `is_current_version` | `boolean` | N | N | - | Y | `TRUE` | N | N | N | Y | Is Latest Working Version | `TRUE` |
| 1191 | Document Approval Status | `approval_status` | `varchar(20)` | N | N | - | Y | `'DRAFT'` | N | N | N | Y | DRAFT / REVIEW / APPROVAL / APPROVED / REJECTED / CANCELLED. Edits after REJECTED or CANCELLED are handled as a new document revision | `DRAFT` |
| 1192 | Document Approval Workflow ID | `workflow_instance_id` | `uuid` | N | Y | `workflow_instance.workflow_instance_id` | N | - | N | Y | N | Y | References workflow_instance.workflow_instance_id | `00000000-0000-0000-0000-000000000001` |
| 1193 | Basis Business Approval Version | `source_version` | `varchar(100)` | N | N | - | Y | - | N | N | N | Y | Version of the approved data on the screen. Distinct from the document's own version | `v1.0` |
| 1194 | Basis Business Revision List | `source_refs` | `jsonb` | N | N | - | Y | - | N | N | N | Y | Array of [{table_name,record_id,version}]. Fixes the exact revisions of multiple business items and the approved execution attempts | `[{"table_name":"oq_execution","record_id":"00000000-0000-0000-0000-000000000001","version":"1-1"}]` |
| 1195 | Approved Data Table | `approved_table_snapshot` | `jsonb` | N | N | - | Y | - | N | N | N | Y | Columns/rows of the approved data on the screen. {columns:string[],rows:string[][]} | `{"columns":["Item","Result"],"rows":[["OQ-001","Pass"]]}` |
| 1196 | Part 11 Table | `part11_table_snapshot` | `jsonb` | N | N | - | N | - | N | N | N | Y | Part 11 question/answer/judgment table of the QIA deliverable. NULL for other activities | - |
| 1197 | Revision History Table | `revision_table_snapshot` | `jsonb` | N | N | - | Y | - | N | N | N | Y | Revision history columns/rows as of authoring | `{"columns":["Version","Reason"],"rows":[["v1.0","Initial creation"]]}` |
| 1198 | Re-approval Trigger Activity | `reapproval_source_stage` | `varchar(20)` | N | N | - | N | - | N | N | N | Y | Activity code when re-approval is required due to a change in an upstream activity. RTM excluded | `URS` |
| 1199 | Re-approval Reason | `reapproval_reason` | `text` | N | N | - | N | - | N | N | N | Y | Re-approval Reason | `Content re-reviewed due to URS revision` |
| 1200 | Approval Invalidated At | `invalidated_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Approval Invalidated At | `2026-09-01T00:00:00Z` |
| 1201 | Final Approver ID | `approved_by` | `uuid` | N | Y | `app_user.user_id` | N | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |
| 1202 | Final Approved At | `approved_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Final Approved At | `2026-09-01T00:00:00Z` |
| 1203 | PDF File ID | `file_id` | `uuid` | N | Y | `file_asset.file_id` | N | - | N | Y | N | Y | Linked when the generated PDF is stored | `00000000-0000-0000-0000-000000000001` |
| 1204 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Created At | `2026-09-01T00:00:00Z` |
| 1205 | Created By | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |
| 1206 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Updated At | `2026-09-01T00:00:00Z` |
| 1207 | Updated By | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |
| 1208 | Document Validation Target Baseline | `system_baseline_id` | `uuid` | N | Y | `project_system_baseline.baseline_id` | N | - | N | Y | N | Y | Baseline of the same project fixed at document submission. Required on submission and approval. For previous executions, each execution's baseline is displayed alongside. | - |
| 1209 | Original Evaluation Questions & Judgment Rules | `evaluation_definition_snapshot` | `jsonb` | N | N | - | N | - | N | N | N | Y | Array fixing, for each basis evaluation of a QIA/FRA document, the question/rule versions and their actual definitions, inputs and results. NULL for documents unrelated to evaluations | - |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `uq_deliverable_revision_1` | UNIQUE | `document_id, revision_number` | UNIQUE(document_id,revision_number) |
| `uq_deliverable_revision_1_2` | UNIQUE | `document_id, version, approval_status` | UNIQUE (document_id, version) WHERE approval_status = 'APPROVED' |
| `rule_deliverable_revision_1` | Business validation | `document_id, version, revision_number, is_current_version` | At most 1 is_current_version=TRUE per document |
| `rule_deliverable_revision_2` | Business validation | - | Document approval and approval of the basis business items are separate. The exact revision, project and approval status of each source item in source_refs are validated, and source_refs is preserved together with the tables as of that time. |
| `rule_deliverable_revision_3` | Business validation | - | If APPROVED, the document approval workflow history, final approver and time are required. Approved body / tables / basis links are not changed; a new revision is written instead. |
| `rule_deliverable_revision_4` | Business validation | - | Even if the source changes later, past approved versions are not deleted. Current validity is determined separately by invalidated_at and the re-approval reason. |
| `uq_document_current_revision` | UNIQUE | `document_id` | UNIQUE (document_id) WHERE is_current_version=TRUE |
| `ck_deliverable_revision_status` | CHECK | `approval_status` | CHECK (approval_status IN ('DRAFT','REVIEW','APPROVAL','APPROVED','REJECTED','CANCELLED')) |
| `ck_deliverable_revision_revision_reason` | CHECK | `revision_number, revision_reason` | CHECK (revision_number = 1 OR (revision_reason IS NOT NULL AND length(trim(revision_reason)) > 0)) |

#### Business Rules

PDF generation status does not replace document approval status. No deliverable document is created for the VP, and its body and sections are managed only in vp_section.

For IQ/OQ/PQ, source_refs records the corresponding evaluation revision and the exact PKs and versions of all test items and executions included in the document. A result document (RECORD) fixes the complete composition of the evaluation's item_revision_refs when it is submitted, and links the exact attempts and result revisions of the executions belonging to that composition. When only the document is revised, the same evaluation and test references may be reused as is. system_baseline_id and the referenced targets must belong to the same project. If results executed under a different baseline are included, the baseline of those executions and the rationale for the reuse decision are stated in the body.

On document submission and approval, system_baseline_id is required, and for QIA/FRA documents evaluation_definition_snapshot is also required. That copy must allow the results to be recalculated from the inputs and the actual per-version definitions; it must not store only a simple result table. After submission, the body, composition, and question and rule copies are locked, and edits after rejection or cancellation are handled as a new document revision. The generated PDF is linked after file generation but does not change the already-signed business original content, and the PDF file's identity with the original is verified separately using the file_asset hash.

[↑ Back to top](#top)

---

<a id="table-deliverable_section"></a>
### 74. Deliverable Section/Body (`deliverable_section`)

| Item | Definition |
|---|---|
| Description | Sections that are added, edited, deleted and reordered on the document editing screen |
| Primary Key | `section_id` |
| Main References (FK) | `document_revision_id, created_by, updated_by` |
| GxP Criticality | Critical |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 1210 | Section ID | `section_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Unique identifier of this row | `00000000-0000-0000-0000-000000000001` |
| 1211 | Document Revision ID | `document_revision_id` | `uuid` | N | Y | `deliverable_revision.document_revision_id` | Y | - | N | Y | N | Y | References deliverable_revision.document_revision_id | `00000000-0000-0000-0000-000000000001` |
| 1212 | Section Key | `section_key` | `varchar(100)` | N | N | - | Y | - | N | N | N | Y | Section Key | `purpose` |
| 1213 | Section Title | `title` | `varchar(255)` | N | N | - | Y | - | N | N | N | Y | Section Title | `Purpose` |
| 1214 | Body | `content` | `text` | N | N | - | Y | - | N | N | N | Y | Body | `Describes the purpose of this test.` |
| 1215 | Translated Title | `translated_title` | `varchar(255)` | N | N | - | N | - | N | N | N | Y | English translation of the section title. Shown below the original in 'View English version'; NULL before translation | `Purpose` |
| 1216 | Translated Body | `translated_content` | `text` | N | N | - | N | - | N | N | N | Y | English translation of the body. Filled by direct input or by applying an AI translation; re-applying overwrites the previous translation. The original (title, content) is not changed. The translation fields (translated_title, translated_content) are signed together with the original as one deliverable, so they are included in the signed payload (signed_payload); after approval, a translation is corrected in a new revision and approved again, like the original | `Describes the purpose of this test.` |
| 1217 | Display Order | `sort_order` | `integer` | N | N | - | Y | - | N | N | N | Y | Display Order | `1` |
| 1218 | Authoring Source | `source_type` | `varchar(20)` | N | N | - | Y | - | N | N | N | Y | MANUAL / AI / APPROVED / HISTORY / PART11 | `MANUAL` |
| 1219 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Created At | `2026-09-01T00:00:00Z` |
| 1220 | Created By | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |
| 1221 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Updated At | `2026-09-01T00:00:00Z` |
| 1222 | Updated By | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `uq_deliverable_section_1` | UNIQUE | `document_revision_id, section_key` | UNIQUE(document_revision_id,section_key) |
| `uq_deliverable_section_1_2` | UNIQUE | `document_revision_id, sort_order` | UNIQUE(document_revision_id,sort_order) |
| `ck_deliverable_section_sort_order` | CHECK | `sort_order` | CHECK (sort_order >= 1) |
| `rule_deliverable_section_2` | Business validation | - | MANUAL/AI body content can be edited only while the parent document revision is DRAFT, and is locked after submission (REVIEW). Edits after rejection or cancellation are made in a new document revision. APPROVED/HISTORY/PART11 sections are displayed from the corresponding snapshot. Sections of an approved document are not directly modified or deleted. The translation fields (translated_title, translated_content) are also editable only while DRAFT, on the same basis. |
| `ck_deliverable_section_source_type` | CHECK | `source_type` | CHECK (source_type IN ('MANUAL','AI','APPROVED','HISTORY','PART11')) |

[↑ Back to top](#top)

---

## Report

<a id="table-report_generation"></a>
### 75. Report Generation Job (`report_generation`)

| Item | Definition |
|---|---|
| Description | Deliverable, deviation report and audit PDF generation requested on the screen, and download results |
| Primary Key | `report_generation_id` |
| Main References (FK) | `project_id, requested_by, result_file_id, created_by, updated_by, document_revision_id, vp_id, deviation_id` |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Report generation results and execution history are retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 1223 | Report Generation ID | `report_generation_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Unique identifier of the report generation job | `00000000-0000-0000-0000-000000000001` |
| 1224 | Project ID | `project_id` | `uuid` | N | Y | `validation_project.project_id` | N | - | N | Y | N | Y | Linked for a project-level report; NULL allowed for system-wide or organization-level reports | `00000000-0000-0000-0000-000000000001` |
| 1225 | Report Type | `report_type` | `varchar(50)` | N | N | - | Y | - | N | Y | N | Y | DELIVERABLE (deliverable or VP) / DEVIATION (deviation report) / AUDIT_TRAIL (audit export) | `AUDIT_TRAIL` |
| 1226 | Report Name | `report_name` | `varchar(200)` | N | N | - | Y | - | N | N | N | Y | Name of the generated report displayed to users | `August 2026 Audit Trail Report` |
| 1227 | Query Start Date/Time | `period_from` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Start date/time for querying the report's source data. NULL allowed for reports without a query period | `2026-08-01T00:00:00Z` |
| 1228 | Query End Date/Time | `period_to` | `timestamptz` | N | N | - | N | - | N | N | N | Y | End date/time for querying the report's source data. Cannot be earlier than period_from | `2026-08-31T23:59:59Z` |
| 1229 | Query Conditions | `report_parameters` | `jsonb` | N | N | - | N | - | N | N | Y | Y | Export filters selected on the screen, such as period, user, role and menu | `{"action_types":["CREATE","UPDATE"]}` |
| 1230 | Output Format | `output_format` | `varchar(20)` | N | N | - | Y | `'PDF'` | N | Y | N | Y | Output format PDF | `PDF` |
| 1231 | Generation Status | `generation_status` | `varchar(20)` | N | N | - | Y | `'PENDING'` | N | Y | N | Y | PENDING / PROCESSING / COMPLETED / FAILED / CANCELLED | `PENDING` |
| 1232 | Requester ID | `requested_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | User who requested the PDF/export | `00000000-0000-0000-0000-000000000001` |
| 1233 | Requested At | `requested_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | Y | N | Y | Time when the user requested the export | `2026-09-02T15:00:00Z` |
| 1234 | Execution Start Time | `started_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Time when generation started | `2026-09-02T15:00:05Z` |
| 1235 | Execution Completion Time | `completed_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Time when generation success or failure was finalized | `2026-09-02T15:01:30Z` |
| 1236 | Result File ID | `result_file_id` | `uuid` | N | Y | `file_asset.file_id` | N | - | N | Y | N | Y | Linked when the result is stored as a file asset. May be NULL if only a download is performed | `00000000-0000-0000-0000-000000000001` |
| 1237 | Error Code | `error_code` | `varchar(50)` | N | N | - | N | - | N | Y | N | Y | System error code classifying the cause of failure | `REPORT_FILE_CREATE_FAILED` |
| 1238 | Error Message | `error_message` | `text` | N | N | - | N | - | N | N | N | Y | Details of the report generation failure. Sensitive information such as passwords and tokens is not stored | `Error occurred while saving the result file` |
| 1239 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Report generation job record creation time (UTC) | `2026-09-02T15:00:00Z` |
| 1240 | Created By ID | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | User who requested the export. For automatic/batch generation, the user_id of the SYSTEM account is stored | `00000000-0000-0000-0000-000000000001` |
| 1241 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Report generation job last update time (UTC) | `2026-09-02T15:01:30Z` |
| 1242 | Updated By ID | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | User who updated the export processing result. For automatic status updates, the user_id of the SYSTEM account is stored | `00000000-0000-0000-0000-000000000001` |
| 1243 | Deliverable Revision ID | `document_revision_id` | `uuid` | N | Y | `deliverable_revision.document_revision_id` | N | - | N | Y | N | Y | References deliverable_revision.document_revision_id | `00000000-0000-0000-0000-000000000001` |
| 1244 | VP Revision ID | `vp_id` | `uuid` | N | Y | `vp_plan.vp_id` | N | - | N | Y | N | Y | Target VP revision for a VP PDF. Not used together with document_revision_id (rule_report_generation_1) | `00000000-0000-0000-0000-000000000001` |
| 1245 | Deviation ID | `deviation_id` | `uuid` | N | Y | `deviation.deviation_id` | N | - | N | Y | N | Y | Target deviation for a deviation report PDF. Not used together with document_revision_id or vp_id (rule_report_generation_1) | `00000000-0000-0000-0000-000000000001` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `rule_report_generation_1` | Business validation | `report_type, document_revision_id, vp_id, deviation_id` | For DELIVERABLE, exactly one of document_revision_id (deliverable document) and vp_id (VP) is required and must match the project, and deviation_id is NULL. For DEVIATION, deviation_id is required and document_revision_id and vp_id are NULL, and only a closed deviation (deviation_status=CLOSED) of the same project is allowed. For AUDIT_TRAIL, all three are NULL and the query scope is fixed by period/filters. |
| `rule_report_generation_2` | Business validation | `period_from, period_to` | If both period_from and period_to are present, period_from<=period_to. generation_status has no automatic-retry waiting state. |
| `ck_report_generation_type` | CHECK | `report_type` | CHECK (report_type IN ('DELIVERABLE','DEVIATION','AUDIT_TRAIL')) |
| `ck_report_generation_status` | CHECK | `generation_status` | CHECK (generation_status IN ('PENDING','PROCESSING','COMPLETED','FAILED','CANCELLED')) |

#### Business Rules

Body, sections, versions and document approval status are stored in deliverable_revision and deliverable_section (for the VP, vp_plan and vp_section). This table manages only export results. Even when several deviation reports are downloaded as one file, one row is kept per deviation, and REPORT_GENERATE and REPORT_DOWNLOAD are also recorded in the Audit Trail for each row.

[↑ Back to top](#top)

---

## AI

<a id="table-ai_generation_job"></a>
### 76. AI Generation Job (`ai_generation_job`)

| Item | Definition |
|---|---|
| Description | AI draft generation, translation and automatic evaluation requests on the screen, input conditions and progress results |
| Primary Key | `ai_job_id` |
| Main References (FK) | `project_id, requested_by, created_by, updated_by` |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 1246 | AI Job ID | `ai_job_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | AI generation job identifier | `00000000-0000-0000-0000-000000000001` |
| 1247 | Project ID | `project_id` | `uuid` | N | Y | `validation_project.project_id` | N | - | N | Y | N | Y | Project link | `00000000-0000-0000-0000-000000000001` |
| 1248 | Job Type | `job_type` | `varchar(50)` | N | N | - | Y | - | N | Y | N | Y | ITEM_GENERATION=item generation, DOCUMENT_GENERATION=document generation, TRANSLATION=English translation of document sections, EVALUATION=automatic GxP evaluation of a QIA process | `ITEM_GENERATION` |
| 1249 | Target Entity Type | `target_entity_type` | `varchar(50)` | N | N | - | Y | - | N | Y | N | Y | REQUIREMENT / FRA_ITEM / IQ_ITEM / OQ_ITEM / PQ_ITEM / DELIVERABLE_REVISION / VP_PLAN / QIA_PROCESS. VP_PLAN is the VP revision at request time (vp_plan.vp_id), and QIA_PROCESS is the QIA process to evaluate (qia_process.qia_process_id) | `IQ_ITEM` |
| 1250 | Target Entity ID | `target_entity_id` | `uuid` | N | N | - | N | - | N | Y | N | Y | For an existing target, the PK of the corresponding revision. NULL allowed for previews that generate new items | `00000000-0000-0000-0000-000000000001` |
| 1251 | AI Model Name | `model_name` | `varchar(100)` | N | N | - | N | - | N | Y | N | Y | Identifier of the model used for generation. Stored as a fixed version name that includes a date; an alias that points to the latest version is not stored. Recorded when confirmed; NULL is allowed when unconfirmed. | - |
| 1252 | Prompt Version | `prompt_version` | `varchar(100)` | N | N | - | N | - | N | Y | N | Y | Version of the prompt template used by the AI service (an item of the WAS↔AI contract). Required when COMPLETED. A different prompt is not deployed under the same version name | `IQ_ITEM_v2` |
| 1253 | Masked Raw Response | `masked_response` | `text` | N | N | - | N | - | N | N | Y | Y | The raw response returned by the AI service, kept per job in its masked state as is. The mapping table for unmasking is not stored, so it cannot be recreated later. Required when COMPLETED. Classified as sensitive because information not covered by the detection rules may remain. Which one is treated as the original in audits (this value or ai_result_item.content) is pending decision | - |
| 1254 | Input Parameters | `input_parameters` | `jsonb` | N | N | - | Y | - | N | N | Y | Y | Screen inputs: purpose, scope, basis URS, number of items to generate, the sections of the document to generate or translate, or the process to evaluate | `{"purpose":"Access permission verification","scope":"Login","count":3}` |
| 1255 | Generation Status | `generation_status` | `varchar(20)` | N | N | - | Y | `'PENDING'` | N | Y | N | Y | PENDING / PROCESSING / COMPLETED / FAILED / CANCELLED | `PENDING` |
| 1256 | Requester ID | `requested_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | User who requested the generation. For automatic/batch requests, the user_id of the SYSTEM account is stored | `00000000-0000-0000-0000-000000000001` |
| 1257 | Requested At | `requested_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | Y | N | Y | Time the request was received | `2026-09-02T00:00:00Z` |
| 1258 | Execution Start Time | `started_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | AI processing start time | `2026-09-02T00:00:00Z` |
| 1259 | Execution Completion Time | `completed_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | AI processing completion time | `2026-09-02T00:00:00Z` |
| 1260 | Error Code | `error_code` | `varchar(50)` | N | N | - | N | - | N | Y | N | Y | Failure cause code | `LLM_TIMEOUT` |
| 1261 | Error Message | `error_message` | `text` | N | N | - | N | - | N | N | N | Y | Detailed failure message | `Model response timeout` |
| 1262 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Created At | `2026-09-02T00:00:00Z` |
| 1263 | Created By ID | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | Creating user. For automated/batch processing, the user_id of the SYSTEM account is stored | `00000000-0000-0000-0000-000000000001` |
| 1264 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Updated At | `2026-09-02T00:00:00Z` |
| 1265 | Updated By ID | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | Updating user. For automated/batch processing, the user_id of the SYSTEM account is stored | `00000000-0000-0000-0000-000000000001` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `rule_ai_generation_job_1` | Business validation | `target_entity_id` | New items of ITEM_GENERATION allow a NULL target_entity_id before being applied. DOCUMENT_GENERATION is linked to the corresponding document revision. Because the VP keeps its original sections in vp_section, a VP request is linked to the VP revision (VP_PLAN, vp_plan.vp_id). TRANSLATION is linked to the document revision to translate (DELIVERABLE_REVISION or VP_PLAN), and EVALUATION to the QIA process to evaluate (QIA_PROCESS). |
| `rule_ai_generation_job_2` | Business validation | - | Generation completion does not mean approval of business items or document approval. After selection and application, the regular edit/approval procedure is followed. |
| `rule_ai_generation_job_3` | Business validation | `project_id, requested_by` | At job creation, organization.ai_enabled of the reference organization for the determination must be TRUE. The reference organization is the organization to which the project's system belongs if project_id is present, and otherwise the requester's organization. Because the SYSTEM account belongs to the SYSTEM organization (ai_enabled=FALSE), it cannot request AI jobs without a project_id. If FALSE, no PENDING row is created and the generation is rejected. Audit-response bot queries follow the same setting: the question is rejected on the server without being stored, and the in-progress conversation is ended as AI_DISABLED (rule_ai_chat_session_1). When ai_enabled is switched to FALSE, jobs that are already PENDING/PROCESSING are allowed to run to completion. |
| `rule_ai_generation_job_4` | Business validation | `generation_status, prompt_version, masked_response` | Before data is sent to the AI service, the sensitive-information detection result for the outbound data (ai_sensitive_detection) must be stored; if it cannot be stored, the data is not sent. WAS→AI sending happens once per job; per-section/per-item generation and retries are handled inside the AI service, and only the final result or failure is recorded. When COMPLETED, prompt_version and masked_response are stored. |
| `ck_ai_generation_job_type` | CHECK | `job_type` | CHECK (job_type IN ('ITEM_GENERATION','DOCUMENT_GENERATION','TRANSLATION','EVALUATION')) |
| `ck_ai_generation_job_target_type` | CHECK | `target_entity_type` | CHECK (target_entity_type IN ('REQUIREMENT','FRA_ITEM','IQ_ITEM','OQ_ITEM','PQ_ITEM','DELIVERABLE_REVISION','VP_PLAN','QIA_PROCESS')) |
| `ck_ai_generation_job_status` | CHECK | `generation_status` | CHECK (generation_status IN ('PENDING','PROCESSING','COMPLETED','FAILED','CANCELLED')) |

[↑ Back to top](#top)

---

<a id="table-ai_generation_result"></a>
### 77. AI Generation Result (`ai_generation_result`)

| Item | Definition |
|---|---|
| Description | Manages AI generation result sets and their adoption status |
| Primary Key | `ai_result_id` |
| Main References (FK) | `ai_job_id, selected_by, created_by, updated_by` |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 1266 | AI Result ID | `ai_result_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | AI result identifier | `00000000-0000-0000-0000-000000000001` |
| 1267 | AI Job ID | `ai_job_id` | `uuid` | N | Y | `ai_generation_job.ai_job_id` | Y | - | N | Y | N | Y | Parent AI job | `00000000-0000-0000-0000-000000000001` |
| 1268 | Result Title | `result_title` | `varchar(300)` | N | N | - | N | - | N | N | N | Y | Result Title | `OQ test draft` |
| 1269 | Selected | `is_selected` | `boolean` | N | N | - | Y | `FALSE` | N | Y | N | Y | Whether adopted by the user | `TRUE` |
| 1270 | Applied | `is_applied` | `boolean` | N | N | - | Y | `FALSE` | N | Y | N | Y | Whether actually applied to the deliverable | `TRUE` |
| 1271 | Selected By ID | `selected_by` | `uuid` | N | Y | `app_user.user_id` | N | - | N | Y | N | Y | User who adopted it | `00000000-0000-0000-0000-000000000001` |
| 1272 | Selected At | `selected_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Adopted At | `2026-09-02T00:00:00Z` |
| 1273 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Created At | `2026-09-02T00:00:00Z` |
| 1274 | Created By ID | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | Creating user. For automated/batch processing, the user_id of the SYSTEM account is stored | `00000000-0000-0000-0000-000000000001` |
| 1275 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Updated At | `2026-09-02T00:00:00Z` |
| 1276 | Updated By ID | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | Updating user. For automated/batch processing, the user_id of the SYSTEM account is stored | `00000000-0000-0000-0000-000000000001` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `ck_ai_generation_result_selected` | CHECK | `is_selected, selected_by, selected_at` | CHECK (is_selected = FALSE OR (selected_by IS NOT NULL AND selected_at IS NOT NULL)) |

#### Business Rules

This is a bundle of AI results. Per-item selection and application are based on ai_result_item, and is_selected/is_applied are a summary of that bundle.

[↑ Back to top](#top)

---

<a id="table-ai_result_item"></a>
### 78. AI Generation Result Item (`ai_result_item`)

| Item | Definition |
|---|---|
| Description | Manages the details of AI-generated URS/FRA/IQ/OQ/PQ items, document sections, section translations and QIA question answers |
| Primary Key | `ai_result_item_id` |
| Main References (FK) | `ai_result_id, created_by, updated_by` |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 1277 | AI Result Item ID | `ai_result_item_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Result item identifier | `00000000-0000-0000-0000-000000000001` |
| 1278 | AI Result ID | `ai_result_id` | `uuid` | N | Y | `ai_generation_result.ai_result_id` | Y | - | N | Y | N | Y | References the parent result | `00000000-0000-0000-0000-000000000001` |
| 1279 | Item Order | `item_order` | `integer` | N | N | - | Y | `1` | N | Y | N | Y | Result display order | `1` |
| 1280 | Item Type | `item_type` | `varchar(50)` | N | N | - | Y | - | N | Y | N | Y | REQUIREMENT, FRA_SCENARIO, IQ_TEST, OQ_TEST, PQ_TEST, DOCUMENT_SECTION, SECTION_TRANSLATION=section translation (title=translated title, content=translated body), QIA_ANSWER=QIA question answer (title=question number Q1~Q10, content=O or X) | `REQUIREMENT` |
| 1281 | Title | `title` | `varchar(500)` | N | N | - | N | - | N | N | N | Y | Generated item title | `Electronic signature record` |
| 1282 | Body Content | `content` | `text` | N | N | - | Y | - | N | N | N | Y | Draft content generated by AI per test/requirement/risk assessment/section. Stored as the unmasked value; it is the proposal the user first saw and the baseline for the edit history (the masked raw response is ai_generation_job.masked_response) | `Content` |
| 1283 | Judgment Score | `judgment_score` | `numeric(5,2)` | N | N | - | N | - | N | N | N | Y | Judgment score (0~100, %) returned by the AI together with each proposed answer in an automatic evaluation. Required for QIA_ANSWER and NULL for other types | `87.00` |
| 1284 | Target Entity Type | `target_entity_type` | `varchar(50)` | N | N | - | N | - | N | Y | N | Y | Type of the business table it was applied to: REQUIREMENT / FRA_ITEM / IQ_ITEM / OQ_ITEM / PQ_ITEM / DELIVERABLE_SECTION / VP_SECTION / QIA_PROCESS. VP_SECTION is a VP section (vp_section.vp_section_id), and QIA_PROCESS is the QIA process the answers were applied to (qia_process.qia_process_id) | `IQ_ITEM` |
| 1285 | Target Entity ID | `target_entity_id` | `uuid` | N | N | - | N | - | N | Y | N | Y | PK of the revision actually created/modified by applying it. NULL before application | `00000000-0000-0000-0000-000000000001` |
| 1286 | Adopted | `is_selected` | `boolean` | N | N | - | Y | `FALSE` | N | Y | N | Y | Whether adopted by the user | `TRUE` |
| 1287 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Created At | `2026-09-02T00:00:00Z` |
| 1288 | Created By ID | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | Creating user. For automated/batch processing, the user_id of the SYSTEM account is stored | `00000000-0000-0000-0000-000000000001` |
| 1289 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Updated At | `2026-09-02T00:00:00Z` |
| 1290 | Updated By ID | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | Updating user. For automated/batch processing, the user_id of the SYSTEM account is stored | `00000000-0000-0000-0000-000000000001` |
| 1291 | Applied | `is_applied` | `boolean` | N | N | - | Y | `FALSE` | N | N | N | Y | Applied | `FALSE` |
| 1292 | Applied At | `applied_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Applied At | `2026-09-01T00:00:00Z` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `uq_ai_result_item_1` | UNIQUE | `ai_result_id, item_order` | UNIQUE(ai_result_id,item_order) |
| `rule_ai_result_item_1` | Business validation | `ai_result_id, item_order, is_applied` | If is_applied=TRUE, the actual target entity type and PK, and applied_at, are required |
| `rule_ai_result_item_2` | Business validation | - | Per-section document results are linked via DELIVERABLE_SECTION, and per-section VP results via VP_SECTION. They are not applied to items/documents from submission (REVIEW) onward; they are applied only to a DRAFT revision or a new revision. Section translations (SECTION_TRANSLATION) are applied to the translation fields (translated_title, translated_content) of the same section, and re-applying overwrites the previous translation. QIA question answers (QIA_ANSWER) are reflected in q1_val~q10_val of the process when the user applies them. |
| `ck_ai_result_item_type` | CHECK | `item_type` | CHECK (item_type IN ('REQUIREMENT','FRA_SCENARIO','IQ_TEST','OQ_TEST','PQ_TEST','DOCUMENT_SECTION','SECTION_TRANSLATION','QIA_ANSWER')) |
| `ck_ai_result_item_target_type` | CHECK | `target_entity_type` | CHECK (target_entity_type IS NULL OR target_entity_type IN ('REQUIREMENT','FRA_ITEM','IQ_ITEM','OQ_ITEM','PQ_ITEM','DELIVERABLE_SECTION','VP_SECTION','QIA_PROCESS')) |
| `ck_ai_result_item_score` | CHECK | `item_type, judgment_score` | CHECK ((judgment_score IS NULL OR (judgment_score >= 0 AND judgment_score <= 100)) AND (item_type <> 'QIA_ANSWER' OR judgment_score IS NOT NULL)) |

[↑ Back to top](#top)

---

<a id="table-ai_sensitive_detection"></a>
### 79. AI Outbound Data Sensitive-Information Detection Result (`ai_sensitive_detection`)

| Item | Definition |
|---|---|
| Description | Number of detections per type of the sensitive information masked in an AI generation job or an audit-response chatbot question before it is sent to the AI service |
| Primary Key | `detection_id` |
| Main References (FK) | `ai_job_id, chat_message_id, created_by` |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 1293 | Detection ID | `detection_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Detection result row identifier | `00000000-0000-0000-0000-000000000001` |
| 1294 | AI Job ID | `ai_job_id` | `uuid` | N | Y | `ai_generation_job.ai_job_id` | N | - | N | Y | N | Y | AI generation job that sent the checked data. NULL for a chatbot question (ck_ai_sensitive_detection_source) | `00000000-0000-0000-0000-000000000001` |
| 1295 | Chatbot Question Message ID | `chat_message_id` | `uuid` | N | Y | `ai_chat_message.chat_message_id` | N | - | N | Y | N | Y | Audit-response chatbot question (sender_type=USER row) that sent the checked data. NULL for an AI generation job (ck_ai_sensitive_detection_source) | - |
| 1296 | Detection Type | `detection_type` | `varchar(50)` | N | N | - | Y | - | N | Y | N | Y | Values in use (a reference list, not restricted by a CHECK): EMAIL (email), PHONE (phone number), RRN (resident registration number), ORGANIZATION (organization name such as customer, plant, or lab), PERSON (person name). Added to the list when detection items increase | `EMAIL` |
| 1297 | Detected Count | `detected_count` | `integer` | N | N | - | Y | - | N | N | N | Y | Number of detections of the type. A checked type is recorded even with 0 detections | `2` |
| 1298 | Detection Rule Version | `detector_version` | `varchar(100)` | N | N | - | Y | - | N | N | N | Y | Version of the rules used for detection and masking. A different rule set is not deployed under the same version name | `MASK_RULE_v1` |
| 1299 | Detected At | `detected_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | Y | N | Y | Time the detection was performed | `2026-10-16T01:00:00Z` |
| 1300 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Created At | `2026-10-16T01:00:00Z` |
| 1301 | Created By ID | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | Creating user. For automated/batch processing, the user_id of the SYSTEM account is stored | `00000000-0000-0000-0000-000000000001` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `uq_ai_sensitive_detection_type` | UNIQUE | `ai_job_id, detection_type` | UNIQUE (ai_job_id, detection_type) |
| `uq_ai_sensitive_detection_chat_type` | UNIQUE | `chat_message_id, detection_type` | UNIQUE (chat_message_id, detection_type) |
| `ck_ai_sensitive_detection_source` | CHECK | `ai_job_id, chat_message_id` | CHECK ((ai_job_id IS NOT NULL AND chat_message_id IS NULL) OR (ai_job_id IS NULL AND chat_message_id IS NOT NULL)) |
| `ck_ai_sensitive_detection_count` | CHECK | `detected_count` | CHECK (detected_count >= 0) |
| `rule_ai_sensitive_detection_1` | Business validation | - | The actual detected values (email addresses, names, etc.) and the mapping table for unmasking are not stored; only the number per type is stored. |
| `rule_ai_sensitive_detection_2` | Business validation | `ai_job_id, chat_message_id, detection_type, detected_count` | A checked type is recorded as 1 row even with 0 detections. For an AI generation job, storing is finished before the data is sent to the AI service; if it cannot be stored, the data is not sent (rule_ai_generation_job_4). For the audit-response chatbot, the counts by type for the data sent to the AI during one question are collected and stored in the same transaction when that question's answer row is stored or closed (rule_ai_chat_message_3). chat_message_id must be a sender_type=USER row. |
| `rule_ai_sensitive_detection_3` | Business validation | - | Rows are only added and are not updated or deleted. |

#### Business Rules

Data that an AI generation job sends to the AI service (system and project information, deliverables from previous stages) has its sensitive information masked before it is sent, and the result is recorded as 1 row per job × type. Because WAS→AI sending happens once per job, (ai_job_id, detection_type) is unique. Per-section/per-item generation and retries are handled inside the AI service and do not create separate detection rows. If the sending structure changes so that a job sends more than once, a sending sequence column is added. Uploaded files are not used as AI input in the current scope.

For the audit-response chatbot, the previous answers of the same conversation and the lookup responses that the AI service fetched with that question's lookup token are masked before they are sent. The user's question is not masked (rule_ai_chat_message_3). The numbers masked during one question are summed by type and recorded as 1 row per question (sender_type=USER message) × type, so (chat_message_id, detection_type) is unique. Questions that were not sent to the AI (such as questions blocked first by the server) have no detection rows.

[↑ Back to top](#top)

---

<a id="table-ai_chat_session"></a>
### 80. AI Audit-Response Chatbot Conversation (`ai_chat_session`)

| Item | Definition |
|---|---|
| Description | One AI audit-response chatbot conversation that a user opened in one project, and its end history |
| Primary Key | `chat_session_id` |
| Main References (FK) | `project_id, user_id, login_session_id, created_by, updated_by` |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period. Rows are not physically deleted and are ended with ended_at |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 1302 | Conversation ID | `chat_session_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Chatbot conversation identifier. Only the previous messages of the same conversation are sent to the AI service (rule_ai_chat_message_3) | `00000000-0000-0000-0000-000000000001` |
| 1303 | Project ID | `project_id` | `uuid` | N | Y | `validation_project.project_id` | Y | - | N | Y | N | Y | Project in which the conversation was opened. The lookup and answer scope is limited to this project and its system (validation_project.system_id) | `00000000-0000-0000-0000-000000000001` |
| 1304 | User ID | `user_id` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | User who opened the conversation. The conversation and its history are shown only to this user | `00000000-0000-0000-0000-000000000001` |
| 1305 | Login Session ID | `login_session_id` | `uuid` | N | Y | `login_session.session_id` | Y | - | N | Y | N | Y | Login session in which the conversation was opened. The user_id of that session must equal the user_id of this row. When this login ends, the conversation also ends (rule_ai_chat_session_2) | `00000000-0000-0000-0000-000000000001` |
| 1306 | End Time | `ended_at` | `timestamptz` | N | N | - | N | - | N | Y | N | Y | Conversation end time. NULL while in progress | `2026-11-12T01:30:00Z` |
| 1307 | End Reason | `end_reason` | `varchar(20)` | N | N | - | N | - | N | N | N | Y | USER_CLOSED=the user closed the chat, LOGIN_ENDED=the login session ended (logout, idle timeout, maximum session time expired, forced termination, password change, duplicate login), ACCESS_REVOKED=view permission on the project was lost or the project was deleted, AI_DISABLED=AI features of the organization were turned off. NULL while in progress | `USER_CLOSED` |
| 1308 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Conversation start time | `2026-11-12T01:00:00Z` |
| 1309 | Created By ID | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | User who opened the conversation. Equal to user_id (ck_ai_chat_session_creator) | `00000000-0000-0000-0000-000000000001` |
| 1310 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Updated At | `2026-11-12T01:30:00Z` |
| 1311 | Updated By ID | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | User of the request that ended the conversation (the user who closed the chat or logged out, an administrator who deactivated the account, etc.). If a cleanup batch ends it, the user_id of the SYSTEM account is stored | `00000000-0000-0000-0000-000000000001` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `uq_ai_chat_session_open` | UNIQUE | `user_id, project_id, ended_at` | UNIQUE (user_id, project_id) WHERE ended_at IS NULL |
| `ck_ai_chat_session_end_state` | CHECK | `ended_at, end_reason` | CHECK ((ended_at IS NULL) = (end_reason IS NULL)) |
| `ck_ai_chat_session_end_reason` | CHECK | `end_reason` | CHECK (end_reason IS NULL OR end_reason IN ('USER_CLOSED','LOGIN_ENDED','ACCESS_REVOKED','AI_DISABLED')) |
| `ck_ai_chat_session_time` | CHECK | `created_at, ended_at` | CHECK (ended_at IS NULL OR ended_at >= created_at) |
| `ck_ai_chat_session_creator` | CHECK | `user_id, created_by` | CHECK (created_by = user_id) |
| `rule_ai_chat_session_1` | Business validation | `user_id, login_session_id, project_id, ended_at, end_reason` | For each request, the server checks the items below in order. Requests on an existing conversation (question, answer check, close) check ①–⑤; opening a conversation (including resuming it) checks ③–⑤ and is then handled by rule_ai_chat_session_3. ① The requesting user must equal user_id; otherwise only the request is rejected and the conversation is not changed. ② The conversation must be in progress (ended_at IS NULL), login_session_id must equal the request's login session, and project_id must equal the requested project. ③ The login session must be in progress (rule_login_session_3). ④ The project must not be deleted (deleted_at IS NULL) and the user must have view permission on that project (effective permission of access_permission_grant). ⑤ ai_enabled of the reference organization (the same reference as rule_ai_generation_job_3) must be TRUE. If ④ or ⑤ fails, the request is rejected, the in-progress conversation that the user opened in that project is ended as ACCESS_REVOKED or AI_DISABLED, and if the request was a question, the question is not stored. The project's in-progress/closed status is not restricted. |
| `rule_ai_chat_session_2` | Business validation | `login_session_id, ended_at, end_reason` | In the transaction that ends a login_session (LOGOUT, IDLE_TIMEOUT, EXPIRED, FORCED, PASSWORD_CHANGED, DUPLICATE_LOGIN), the in-progress conversations opened with that login are ended together as LOGIN_ENDED, and ended_at equals login_session.ended_at. |
| `rule_ai_chat_session_3` | Business validation | `user_id, project_id, login_session_id` | Opening a conversation is processed after locking the request's login_session row. The login session must be in progress and its user_id must equal the requesting user. If the in-progress conversation of the same user and project belongs to the current login, that conversation and its history are shown so the conversation can continue. If a conversation of a previous login remains (normally already ended by rule_ai_chat_session_2), it is ended as LOGIN_ENDED with that login's ended_at (or the current time if none), and then a new conversation is created. Concurrent open requests are serialized by the lock so that only one conversation is created. |
| `rule_ai_chat_session_4` | Business validation | `ended_at` | An ended conversation is not reopened, and no new questions are stored in it. The screen shows only the requesting user's in-progress conversation and does not show other users' conversations or the history of ended conversations. A screen for viewing past conversations is not in the current scope. |
| `rule_ai_chat_session_5` | Business validation | - | The start of a conversation is recorded in the Audit Trail (menu_code=PROJECT) as CREATE, and the end of a conversation as UPDATE regardless of the end reason. The actor is the user of the request that ended it; if a cleanup batch ends it, it is recorded as SYSTEM_PROCESS. |

#### Business Rules

There is at most one in-progress conversation per user and project. A conversation is bound to the login session; after the chat is closed or the login ends, reconnecting starts a new conversation and the previous history is not shown. To end conversations together with the login, a conditional index (login_session_id) WHERE ended_at IS NULL is kept.

[↑ Back to top](#top)

---

<a id="table-ai_chat_message"></a>
### 81. AI Audit-Response Chatbot Message (`ai_chat_message`)

| Item | Definition |
|---|---|
| Description | One user question or one chatbot answer in a chatbot conversation |
| Primary Key | `chat_message_id` |
| Main References (FK) | `chat_session_id, question_message_id, created_by` |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period. Rows are not updated or deleted |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 1312 | Message ID | `chat_message_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Message identifier | `00000000-0000-0000-0000-000000000001` |
| 1313 | Conversation ID | `chat_session_id` | `uuid` | N | Y | `ai_chat_session.chat_session_id` | Y | - | N | Y | N | Y | Conversation to which the message belongs | `00000000-0000-0000-0000-000000000001` |
| 1314 | Message Number | `message_number` | `integer` | N | N | - | Y | - | N | N | N | Y | Increases from 1 within the conversation. Issued after locking the conversation row | `1` |
| 1315 | Sender Type | `sender_type` | `varchar(10)` | N | N | - | Y | - | N | N | N | Y | USER=user question, BOT=chatbot answer | `USER` |
| 1316 | Question Message ID | `question_message_id` | `uuid` | N | Y | `ai_chat_message.chat_message_id` | N | - | Y | Y | N | Y | Required on BOT rows: the USER row of the same conversation that this answer responds to. One question has one answer. NULL on USER rows | `00000000-0000-0000-0000-000000000001` |
| 1317 | Content | `content` | `text` | N | N | - | Y | - | N | N | Y | N | USER: the text the user entered. BOT: the answer or guidance message shown on screen; an AI answer is stored with customer-name and person-name tokens restored to their original values (email, phone number, and resident registration number tokens are not restored; the masked original is masked_response). Classified as sensitive because it may contain personal information, and not included in Audit JSON | `Tell me the result of test OQ-003` |
| 1318 | Response Type | `response_type` | `varchar(20)` | N | N | - | N | - | N | N | N | Y | BOT only: ANSWER=answer with evidence, REFUSED=guidance for an inappropriate request (profanity, discriminatory or hateful expressions, sensitive-information lookup, permission bypass, etc.), OUT_OF_SCOPE=guidance on the supported question scope, NEED_MORE_INFO=request for more information when evidence is insufficient or the question is unclear, FAILED=processing failure. NULL on USER rows | `ANSWER` |
| 1319 | Response Decided By | `response_source` | `varchar(10)` | N | N | - | N | - | N | N | N | Y | BOT only: AI=answered with the result of the AI service's response, SERVER=decided by the server without using the AI response (blocked before calling the AI, call failure, replacement after a failed evidence check). NULL on USER rows | `AI` |
| 1320 | AI Model Name | `model_name` | `varchar(100)` | N | N | - | N | - | N | N | N | Y | Identifier of the model used when the AI service responded. Same rule as ai_generation_job.model_name (pinned version name including the date; NULL if not confirmed) | - |
| 1321 | Prompt Version | `prompt_version` | `varchar(100)` | N | N | - | N | - | N | N | N | Y | Prompt template version used when the AI service responded (an item of the WAS↔AI contract). Required if an AI response was received. A different prompt is not deployed under the same version name | `AUDIT_CHAT_v1` |
| 1322 | Masked Response Original | `masked_response` | `text` | N | N | - | N | - | N | N | Y | N | Keeps the original response returned by the AI service (including its evidence list) in its masked state. Required if an AI response was received, and also kept for answers the server replaced with other text (rule_ai_chat_message_5). The mapping table for unmasking is not stored. Which value to treat as the original in an audit (this value or content) is pending a decision, as for ai_generation_job.masked_response | - |
| 1323 | Sent Evidence List | `sent_source_refs` | `jsonb` | N | N | - | N | - | N | N | N | Y | BOT only: business rows that the WAS lookup APIs returned to the AI with this question's lookup token. An array of [{entity_type,entity_id,version,revision_number}] whose values use the same format as cited_entity_type, cited_entity_id, cited_version and cited_revision_number of ai_chat_citation. Required if the question was sent to the AI, and an empty array if the AI made no lookup or the lookups found nothing. NULL if the question was not sent to the AI; may be NULL on rows closed as NO_RESPONSE after a server failure following the send. It is the basis of the evidence check (rule_ai_chat_citation_2) | `[{"entity_type":"OQ_EXECUTION","entity_id":"00000000-0000-0000-0000-000000000001","version":"1-1","revision_number":1}]` |
| 1324 | Error Code | `error_code` | `varchar(50)` | N | N | - | N | - | N | N | N | Y | Required if FAILED, otherwise NULL. Examples: AI_ERROR=AI call error, LLM_TIMEOUT=response time exceeded, STREAM_INTERRUPTED=cut off while receiving the answer, NO_RESPONSE=response time limit exceeded without an answer, CITATION_INVALID=evidence check failed, MASKING_FAILED=question not sent because masking failed | `LLM_TIMEOUT` |
| 1325 | Error Message | `error_message` | `text` | N | N | - | N | - | N | N | N | Y | Detailed FAILED message. Secrets and sensitive information are not included | `Model response timed out` |
| 1326 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Time stored | `2026-11-12T01:00:00Z` |
| 1327 | Created By ID | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | Conversation user (the same on BOT rows). For FAILED rows closed by a cleanup batch, the user_id of the SYSTEM account is stored | `00000000-0000-0000-0000-000000000001` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `uq_ai_chat_message_number` | UNIQUE | `chat_session_id, message_number` | UNIQUE (chat_session_id, message_number) |
| `uq_ai_chat_message_answer` | UNIQUE | `question_message_id` | UNIQUE (question_message_id) |
| `ck_ai_chat_message_number` | CHECK | `message_number` | CHECK (message_number >= 1) |
| `ck_ai_chat_message_sender` | CHECK | `sender_type` | CHECK (sender_type IN ('USER','BOT')) |
| `ck_ai_chat_message_response_type` | CHECK | `response_type` | CHECK (response_type IS NULL OR response_type IN ('ANSWER','REFUSED','OUT_OF_SCOPE','NEED_MORE_INFO','FAILED')) |
| `ck_ai_chat_message_source` | CHECK | `response_source` | CHECK (response_source IS NULL OR response_source IN ('AI','SERVER')) |
| `ck_ai_chat_message_fields` | CHECK | `sender_type, question_message_id, response_type, response_source, model_name, prompt_version, masked_response, sent_source_refs, error_code, error_message` | CHECK ((sender_type = 'USER' AND question_message_id IS NULL AND response_type IS NULL AND response_source IS NULL AND model_name IS NULL AND prompt_version IS NULL AND masked_response IS NULL AND sent_source_refs IS NULL AND error_code IS NULL AND error_message IS NULL) OR (sender_type = 'BOT' AND question_message_id IS NOT NULL AND response_type IS NOT NULL AND response_source IS NOT NULL)) |
| `ck_ai_chat_message_failed` | CHECK | `response_type, error_code, error_message` | CHECK (response_type IS NULL OR ((response_type = 'FAILED') = (error_code IS NOT NULL) AND (response_type = 'FAILED' OR error_message IS NULL))) |
| `ck_ai_chat_message_ai_response` | CHECK | `response_source, model_name, prompt_version, masked_response, sent_source_refs` | CHECK ((prompt_version IS NULL) = (masked_response IS NULL) AND (model_name IS NULL OR prompt_version IS NOT NULL) AND (prompt_version IS NULL OR sent_source_refs IS NOT NULL) AND (response_source IS NULL OR response_source <> 'AI' OR prompt_version IS NOT NULL)) |
| `ck_ai_chat_message_answer_source` | CHECK | `response_type, response_source` | CHECK (response_type IS NULL OR ((response_type <> 'ANSWER' OR response_source = 'AI') AND (response_type <> 'FAILED' OR response_source = 'SERVER'))) |
| `rule_ai_chat_message_1` | Business validation | `question_message_id` | question_message_id must be a USER row of the same conversation (chat_session_id). |
| `rule_ai_chat_message_2` | Business validation | `chat_session_id, message_number, sender_type` | A question is stored in a transaction that locks the conversation row, after checking rule_ai_chat_session_1. If there is a question that has passed the response time limit without an answer, it is first closed according to rule_ai_chat_message_6; if a question is still waiting for an answer, the new question is rejected. If it passes, message_number is issued and the USER row is stored. The lock is not held during the AI call. |
| `rule_ai_chat_message_3` | Business validation | `response_type, response_source` | WAS→AI sending of the question happens once per question; retries are handled inside the AI service and only the final result or failure is recorded. WAS sends the question and the previous messages of the same conversation together with a lookup token that is valid only for that question, and the AI service fetches the evidence data it needs for the answer by calling the WAS lookup APIs with this token (rule_ai_chat_message_7). On every lookup, the lookup API checks again the asking user's login session and menu and project permissions, and returns only data of the conversation's project and its system. Deleted rows are not returned, disposed items are returned with their usage status, and for revision-controlled targets the latest working revision (is_current_version) is returned with its approval status (including revisions not yet approved). Only rows that satisfy rule_ai_chat_citation_3 can be stored as evidence. Messages of other conversations are not sent. The content of uploaded files (FDS/DDS originals, VA attachments, evidence, etc.) is not sent in the current scope; only the registered information of the business row is sent. The rows that the lookup APIs returned to the AI are recorded in sent_source_refs of the answer row. The user's question is sent as entered without masking, so personal information written in the question is passed on as is. Previous answers of the same conversation are sent with customer names and person names masked again, and lookup responses are sent with customer names, person names, email addresses, phone numbers, and resident registration numbers masked (except ID and date/time values). Data that cannot be masked is not sent, and if the question could not be sent, it is closed as FAILED (SERVER, error_code=MASKING_FAILED). The numbers of values masked during one question are recorded in ai_sensitive_detection (chat_message_id=this question) (rule_ai_sensitive_detection_2). A question that the server judges to be an inappropriate request before calling the AI is not sent to the AI, and a REFUSED (SERVER) answer is stored. |
| `rule_ai_chat_message_4` | Business validation | `question_message_id, sender_type` | An answer is stored as the BOT row together with its citations (ai_chat_citation) in a transaction that locks the conversation row again. If the question was stored before the conversation ended, the answer row is stored even if the conversation has ended since. Even if the organization's AI features are turned off, answers already being processed are allowed to complete (rule_ai_generation_job_3). |
| `rule_ai_chat_message_5` | Business validation | `response_type, response_source, masked_response` | An ANSWER must have at least 1 citation. If the AI answers without evidence, the AI text is not shown and NEED_MORE_INFO (SERVER) is stored. If any citation fails the rule_ai_chat_citation_2 or rule_ai_chat_citation_3 check, the AI text is not shown and FAILED (SERVER, error_code=CITATION_INVALID) is stored. In both cases the AI response is kept in masked_response. |
| `rule_ai_chat_message_6` | Business validation | `response_type, error_code, created_by` | AI call errors and response timeouts are closed with a FAILED answer row. A question that has passed the response time limit without an answer because of a server failure or similar is closed as FAILED (SERVER, error_code=NO_RESPONSE) by the next request on that conversation (created_by=conversation user) or by a cleanup batch (created_by=SYSTEM account); an AI response arriving after the closure is not stored (uq_ai_chat_message_answer). If the answer is received in parts (streaming), only the completed final answer is stored, and if reception is cut off, FAILED (error_code=STREAM_INTERRUPTED) is stored. |
| `rule_ai_chat_message_7` | Business validation | `chat_session_id` | The lookup token is valid only for one question and is not shared with other users or conversations. It is revoked when the answer stream ends, is cut off, or fails, and is revoked immediately if the asking user's session becomes invalid (logout, expiry, lock, etc.) during a lookup. The number of concurrent and cumulative lookups for one question has an upper limit (an operating setting). The AI service does not store conversation content and receives the previous messages of the same conversation again with each question. For each question, the evidence list returned to the AI, the detection counts, and the unmasking information are kept until that question's answer row is stored or closed, and the unmasking information is not stored in the DB. The message rows in the DB are preserved as audit records. |
| `rule_ai_chat_message_8` | Business validation | `content, masked_response` | Rows are only added and are not updated or deleted. When a row is stored, CREATE is recorded in the Audit Trail (menu_code=PROJECT; SYSTEM_PROCESS if stored by a cleanup batch), and the conversation content (content, masked_response) is not included in Audit JSON (Audit=N). |
| `rule_ai_chat_message_9` | Business validation | - | Answer-check (polling) and stream keep-alive requests do not update login_session.last_seen_at. Only requests the user makes directly (open conversation, question, close) count as activity. |

#### Business Rules

One answer is stored for each question, and no new question is accepted while a question is waiting for an answer. REFUSED, OUT_OF_SCOPE, and server-decided NEED_MORE_INFO and FAILED show guidance messages managed in the server settings, and the message shown is stored in content. The response time limit is managed as an operating setting.

[↑ Back to top](#top)

---

<a id="table-ai_chat_citation"></a>
### 82. AI Audit-Response Chatbot Answer Citation (`ai_chat_citation`)

| Item | Definition |
|---|---|
| Description | Revision, version and location of the business records that a chatbot answer cited as evidence |
| Primary Key | `chat_citation_id` |
| Main References (FK) | `chat_message_id, created_by` |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period. Rows are not updated or deleted |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 1328 | Citation ID | `chat_citation_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Answer citation identifier | `00000000-0000-0000-0000-000000000001` |
| 1329 | Answer Message ID | `chat_message_id` | `uuid` | N | Y | `ai_chat_message.chat_message_id` | Y | - | N | Y | N | Y | Answer that carries the citation (sender_type=BOT, response_type=ANSWER row) | `00000000-0000-0000-0000-000000000001` |
| 1330 | Display Order | `citation_order` | `integer` | N | N | - | Y | - | N | N | N | Y | Display order of the citation within the answer. From 1 | `1` |
| 1331 | Cited Entity Type | `cited_entity_type` | `varchar(50)` | N | N | - | Y | - | N | Y | N | Y | Type of the business record cited as evidence. The allowed types and the rows that can be used as evidence follow the table in the business rules | `DELIVERABLE_REVISION` |
| 1332 | Cited Entity ID | `cited_entity_id` | `uuid` | N | N | - | Y | - | N | Y | N | Y | PK of a specific row of the target type table (the revision row PK for revision-managed targets). A polymorphic reference, so not an actual FK | `00000000-0000-0000-0000-000000000001` |
| 1333 | Cited Version | `cited_version` | `varchar(100)` | N | N | - | N | - | N | N | N | Y | Version of the target at the time of citation. Uses the same format as the approval target version (the target_version format per scope in the workflow_instance business rules); the value per type follows the table in the business rules. NULL only for VALIDATION_PROJECT (ck_ai_chat_citation_version) | `v1.0` |
| 1334 | Cited Revision Number | `cited_revision_number` | `integer` | N | N | - | N | - | N | N | N | Y | Revision number of the target at the time of citation. The value per type follows the table in the business rules; NULL only for VALIDATION_PROJECT (ck_ai_chat_citation_version) | `2` |
| 1335 | Cited Location | `cited_location` | `varchar(500)` | N | N | - | N | - | N | N | N | Y | Location within the target, stored as a display string (e.g. document section '3.2 Access Rights', test step 'Step 3'). Navigation to the target screen uses cited_entity_type and cited_entity_id | `3.2 Access Rights` |
| 1336 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Time stored | `2026-11-12T01:00:00Z` |
| 1337 | Created By ID | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | Equal to created_by of the answer row | `00000000-0000-0000-0000-000000000001` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `uq_ai_chat_citation_order` | UNIQUE | `chat_message_id, citation_order` | UNIQUE (chat_message_id, citation_order) |
| `ck_ai_chat_citation_order` | CHECK | `citation_order` | CHECK (citation_order >= 1) |
| `ck_ai_chat_citation_type` | CHECK | `cited_entity_type` | CHECK (cited_entity_type IN ('VALIDATION_PROJECT','SYSTEM_ASSET_REVISION','VP_PLAN','QIA_MODULE_ITEM','VENDOR_AUDIT','REQUIREMENT','FDS_SPEC','DDS_SPEC','DQ_ITEM','FRA_ITEM','IQ_ITEM','OQ_ITEM','PQ_ITEM','IQ_EXECUTION','OQ_EXECUTION','PQ_EXECUTION','VSR_ASSESSMENT','DEVIATION_ACTION_ROUND','DEVIATION_COMPLETION_REVISION','DELIVERABLE_REVISION')) |
| `ck_ai_chat_citation_version` | CHECK | `cited_entity_type, cited_version, cited_revision_number` | CHECK ((cited_entity_type = 'VALIDATION_PROJECT') = (cited_version IS NULL) AND (cited_version IS NULL) = (cited_revision_number IS NULL)) |
| `ck_ai_chat_citation_revision` | CHECK | `cited_revision_number` | CHECK (cited_revision_number IS NULL OR cited_revision_number >= 1) |
| `rule_ai_chat_citation_1` | Business validation | `chat_message_id` | chat_message_id must be a sender_type=BOT, response_type=ANSWER row and is stored in the same transaction as that answer row (rule_ai_chat_message_4). |
| `rule_ai_chat_citation_2` | Business validation | `cited_entity_type, cited_entity_id, cited_version, cited_revision_number` | The target is an actual row of an allowed type and must be a business record of the conversation's project_id or the system approval history that the project adopted as its current baseline. Deleted targets and records of other projects are not allowed, and the target must appear with the same target and version in sent_source_refs of the answer row (the rows that the lookup APIs returned to the AI for this question). cited_version and cited_revision_number must equal the values of the target row at the time of storing. |
| `rule_ai_chat_citation_3` | Business validation | `cited_entity_type, cited_entity_id` | Only approved and currently valid records are used as evidence; the criteria per type follow the table in the business rules and are checked again at the time of storing. For revision-managed targets, the revision with the highest revision number among the approved revisions of the same logical item is used, and is_current_version (latest working revision) is not used for the judgment. Revisions that are draft, under review, pending approval, rejected or cancelled, disposed items, and document revisions whose approval validity was lost are not used. Exceptions: VALIDATION_PROJECT is not subject to approval or revisions, so the approval condition does not apply. For SYSTEM_ASSET_REVISION, only the approval event the project adopted as its current baseline is used, even if the system has a newer approved revision. A test execution is used only when the currently valid result of the attempt (is_current_revision=TRUE) is approved. |
| `rule_ai_chat_citation_4` | Business validation | - | After storing, this row is not changed even if a new revision of the target is approved or the target is disposed (the evidence as of that time is preserved). The values of VALIDATION_PROJECT at the time of citation are confirmed through the Audit Trail change history of that project row. Rows are only added, and CREATE is recorded in the Audit Trail (menu_code=PROJECT) when stored. |

#### Business Rules

Criteria per cited entity type:

| cited_entity_type | Target Row | Rows That Can Be Used as Evidence | cited_version | cited_revision_number |
|---|---|---|---|---|
| VALIDATION_PROJECT | validation_project.project_id | The row equal to the conversation's project_id. Not subject to approval or revisions | NULL | NULL |
| SYSTEM_ASSET_REVISION | system_asset_revision.system_revision_id | The approval event of the project's current baseline (validation_project.current_system_baseline_id → project_system_baseline.system_revision_id, action_type=APPROVE). Not used if the system is disposed (lifecycle_status=DISPOSED). System information is read from this row's asset_snapshot, not from system_asset. Because it is the baseline the project adopted, inventory menu permission is not required separately | revision_number (as text) | revision_number |
| VP_PLAN · QIA_MODULE_ITEM · VENDOR_AUDIT · REQUIREMENT · FDS_SPEC · DDS_SPEC · DQ_ITEM · FRA_ITEM | Revision row PK of each table | The row with the highest revision_number among the status=APPROVED revisions of the same logical key (vp_key, module_key, audit_key, requirement_key, fds_key, dds_key, dq_item_key, fra_item_key). No revision of the same logical key may be lifecycle_status=DISPOSED | version | revision_number |
| IQ_ITEM · OQ_ITEM · PQ_ITEM | Protocol revision row PK of each test item | The row with the highest revision_number among the protocol_status=APPROVED revisions of the same item_key. No revision of the same item_key may be is_disposed=TRUE | version | revision_number |
| IQ_EXECUTION · OQ_EXECUTION · PQ_EXECUTION | execution_id of each execution table | The test item revision satisfies the IQ_ITEM/OQ_ITEM/PQ_ITEM criteria above, and the row is is_current_revision=TRUE and record_status=APPROVED. Approved results of past attempts can also be used | {attempt_no}-{record_revision} | record_revision |
| VSR_ASSESSMENT | vsr_assessment.vsr_id | The row with the highest revision_number among the status=APPROVED revisions of the same (project_id, vsr_no), with deleted_at IS NULL | version | revision_number |
| DEVIATION_ACTION_ROUND | deviation_action_round.action_round_id | An action round revision with approval_status=APPROVED (1 per round, uq_deviation_action_approved). The deviation must not be deleted | ACTION-{round_number}-{revision_number} | revision_number |
| DEVIATION_COMPLETION_REVISION | deviation_completion_revision.completion_revision_id | A closure report revision with approval_status=APPROVED (1 per deviation, uq_deviation_completion_approved). The deviation must not be deleted | COMPLETE-{action round}-{revision_number} or CLOSE-{action round}-{revision_number} | revision_number |
| DELIVERABLE_REVISION | deliverable_revision.document_revision_id | The row with the highest revision_number among the approval_status=APPROVED revisions of the same document_id, with invalidated_at IS NULL, that is valid under the current-validity judgment of rule_deliverable_revision_4 (invalidated_at and reapproval reason) | version | revision_number |

Sub-items such as sections, test steps and QIA processes use their parent revision as the cited target, with the location written in cited_location. Shared regulations and the library are outside the scope of the conversation's project and its system, so they are not citation targets.

[↑ Back to top](#top)

---

## Regulation

<a id="table-regulatory_source"></a>
### 83. Regulatory Basis Document (`regulatory_source`)

| Item | Definition |
|---|---|
| Description | Document editions of regulations, guidelines and SOPs referenced by URS, FRA and the library |
| Primary Key | `regulatory_source_id` |
| Main References (FK) | `file_id, verified_by, created_by, updated_by` |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 1338 | Regulatory Document ID | `regulatory_source_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Unique identifier of this row | `00000000-0000-0000-0000-000000000001` |
| 1339 | Document Code | `source_code` | `varchar(100)` | N | N | - | Y | - | N | N | N | Y | Document Code | `REF-001` |
| 1340 | Document Type | `source_type` | `varchar(30)` | N | N | - | Y | - | N | N | N | Y | REGULATION / GUIDELINE / INTERNAL_SOP | `GUIDELINE` |
| 1341 | Document Title | `title` | `varchar(255)` | N | N | - | Y | - | N | N | N | Y | Document Title | `Reference document for review` |
| 1342 | Edition/Revision | `edition` | `varchar(100)` | N | N | - | Y | - | N | N | N | Y | Edition/Revision | `Rev.1` |
| 1343 | Issuing Body/Department | `issuing_body` | `varchar(200)` | N | N | - | N | - | N | N | N | Y | Issuing Body/Department | `Quality Assurance Team` |
| 1344 | Publication Date | `published_date` | `date` | N | N | - | N | - | N | Y | N | Y | Date on which the issuing body published this edition. The basis for deciding the latest edition of the same document (rule_regulatory_source_4) | `2022-07-01` |
| 1345 | Source URL | `source_url` | `text` | N | N | - | N | - | N | N | N | Y | Source URL | `https://example.com/reference` |
| 1346 | Original Attachment ID | `file_id` | `uuid` | N | Y | `file_asset.file_id` | N | - | N | Y | N | Y | References file_asset.file_id | `00000000-0000-0000-0000-000000000001` |
| 1347 | Effective From | `effective_from` | `date` | N | N | - | N | - | N | N | N | Y | Effective From | `2026-09-01` |
| 1348 | Effective To | `effective_to` | `date` | N | N | - | N | - | N | N | N | Y | Effective To | `2026-09-01` |
| 1349 | Review Status | `status` | `varchar(20)` | N | N | - | Y | `'DRAFT'` | N | N | N | Y | DRAFT / VERIFIED / RETIRED | `DRAFT` |
| 1350 | Verified By ID | `verified_by` | `uuid` | N | Y | `app_user.user_id` | N | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |
| 1351 | Verified At | `verified_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Verified At | `2026-09-01T00:00:00Z` |
| 1352 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Created At | `2026-09-01T00:00:00Z` |
| 1353 | Created By | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |
| 1354 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Updated At | `2026-09-01T00:00:00Z` |
| 1355 | Updated By | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `uq_regulatory_source_1` | UNIQUE | `source_code, edition` | UNIQUE(source_code,edition) |
| `rule_regulatory_source_1` | Business validation | `source_code, edition` | Editions in other languages are identified by a separate source_code |
| `rule_regulatory_source_2` | Business validation | - | If VERIFIED, the verifier and verification time, plus either a URL or an original attachment, are required. The effective end date cannot be earlier than the effective start date. |
| `rule_regulatory_source_3` | Business validation | - | A new edition is registered as a new row. A document edition referenced by approved work is not deleted or overwritten with new content. |
| `rule_regulatory_source_4` | Business validation | `source_code, published_date` | Among the editions with the same source_code, the row with the latest publication date is the latest edition. The latest edition is not decided by the character order of the edition name (edition). Regulations and guidelines (REGULATION, GUIDELINE) must have a publication date. |
| `ck_regulatory_source_type` | CHECK | `source_type` | CHECK (source_type IN ('REGULATION','GUIDELINE','INTERNAL_SOP')) |
| `ck_regulatory_source_status` | CHECK | `status` | CHECK (status IN ('DRAFT','VERIFIED','RETIRED')) |

#### Business Rules

Regulatory bases are managed as reusable reference data. A manually entered basis is linked after its document edition and clause have been checked, and the verified status is granted only when the verifier and verification time have been recorded.

[↑ Back to top](#top)

---

<a id="table-regulatory_clause"></a>
### 84. Regulatory Clause (`regulatory_clause`)

| Item | Definition |
|---|---|
| Description | Clauses belonging to a regulatory source document edition, with their original text and display summary |
| Primary Key | `regulatory_clause_id` |
| Main References (FK) | `regulatory_source_id, created_by, updated_by` |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 1356 | Clause ID | `regulatory_clause_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Unique identifier of this row | `00000000-0000-0000-0000-000000000001` |
| 1357 | Regulatory Document ID | `regulatory_source_id` | `uuid` | N | Y | `regulatory_source.regulatory_source_id` | Y | - | N | Y | N | Y | References regulatory_source.regulatory_source_id | `00000000-0000-0000-0000-000000000001` |
| 1358 | Clause Code | `clause_code` | `varchar(100)` | N | N | - | Y | - | N | N | N | Y | Clause Code | `4.1` |
| 1359 | Clause Title | `title` | `varchar(255)` | N | N | - | N | - | N | N | N | Y | Clause Title | `Access management` |
| 1360 | Clause Summary | `summary` | `text` | N | N | - | N | - | N | N | N | Y | A one- or two-line description of the clause content. Shown on screen so that users choosing or viewing the basis clause of a requirement can understand it without opening the original. Not used for AI document generation. Optional, but either the original text or the summary must exist (ck_regulatory_clause_text) | `Summary of the requirements applicable to the relevant work` |
| 1361 | Clause Text | `clause_text` | `text` | N | N | - | N | - | N | N | N | Y | Full original text of the clause. Stored per clause (e.g. 11.10) and referenced by the AI when generating documents. For material whose original text cannot be provided for copyright reasons, it may be left empty with only a summary (ck_regulatory_clause_text) | `Persons who use closed systems to create, modify, maintain, or transmit electronic records shall employ procedures and controls ...` |
| 1362 | Original Content Location | `source_locator` | `text` | N | N | - | N | - | N | N | N | Y | Original Content Location | `Chapter 4, Section 1` |
| 1363 | Display Order | `sort_order` | `integer` | N | N | - | Y | - | N | N | N | Y | Display Order | `1` |
| 1364 | In Use | `is_active` | `boolean` | N | N | - | Y | `TRUE` | N | N | N | Y | In Use | `TRUE` |
| 1365 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Created At | `2026-09-01T00:00:00Z` |
| 1366 | Created By | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |
| 1367 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Updated At | `2026-09-01T00:00:00Z` |
| 1368 | Updated By | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `uq_regulatory_clause_1` | UNIQUE | `regulatory_source_id, clause_code` | UNIQUE(regulatory_source_id,clause_code) |
| `ck_regulatory_clause_sort_order` | CHECK | `sort_order` | CHECK (sort_order >= 1) |
| `ck_regulatory_clause_text` | CHECK | `clause_text, summary` | CHECK ((clause_text IS NOT NULL AND length(trim(clause_text)) > 0) OR (summary IS NOT NULL AND length(trim(summary)) > 0)) |
| `rule_regulatory_clause_2` | Business validation | - | New selections use active clauses of a VERIFIED document edition. Even if a clause already used in an approval is deactivated, past references to it are retained. |

[↑ Back to top](#top)

---

<a id="table-requirement_regulation"></a>
### 85. Requirement Regulatory Basis (`requirement_regulation`)

| Item | Definition |
|---|---|
| Description | Multiple links between a business item and its applicable regulatory clauses |
| Primary Key | `requirement_regulation_id` |
| Main References (FK) | `requirement_id, regulatory_clause_id, created_by, updated_by` |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 1369 | Basis Link ID | `requirement_regulation_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Unique identifier of this row | `00000000-0000-0000-0000-000000000001` |
| 1370 | Business Item ID | `requirement_id` | `uuid` | N | Y | `requirement.requirement_id` | Y | - | N | Y | N | Y | References requirement.requirement_id | `00000000-0000-0000-0000-000000000001` |
| 1371 | Regulatory Clause ID | `regulatory_clause_id` | `uuid` | N | Y | `regulatory_clause.regulatory_clause_id` | Y | - | N | Y | N | Y | References regulatory_clause.regulatory_clause_id | `00000000-0000-0000-0000-000000000001` |
| 1372 | Application Rationale | `application_note` | `text` | N | N | - | N | - | N | N | N | Y | Application Rationale | `Applied to access permission requirements` |
| 1373 | Citation Text | `citation_snapshot` | `text` | N | N | - | Y | - | N | N | N | Y | Preserves the document title, edition and clause display as of the time of application | `Reference document for review Rev.1 / 4.1` |
| 1374 | Display Order | `sort_order` | `integer` | N | N | - | Y | - | N | N | N | Y | Display Order | `1` |
| 1375 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Created At | `2026-09-01T00:00:00Z` |
| 1376 | Created By | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |
| 1377 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Updated At | `2026-09-01T00:00:00Z` |
| 1378 | Updated By | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `uq_requirement_regulation_1` | UNIQUE | `requirement_id, regulatory_clause_id` | UNIQUE(requirement_id,regulatory_clause_id) |
| `ck_requirement_regulation_sort_order` | CHECK | `sort_order` | CHECK (sort_order >= 1) |
| `rule_requirement_regulation_2` | Business validation | - | When the business item is approved, the clauses and citation text as of that time are preserved. When an item is applied from the library to a URS, its basis links are also copied, and later template changes are not automatically propagated to existing URSs. |

[↑ Back to top](#top)

---

<a id="table-library_item_regulation"></a>
### 86. Library Regulatory Basis (`library_item_regulation`)

| Item | Definition |
|---|---|
| Description | Multiple links between a library item and its applicable regulatory clauses |
| Primary Key | `library_item_regulation_id` |
| Main References (FK) | `library_id, regulatory_clause_id, created_by, updated_by` |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 1379 | Basis Link ID | `library_item_regulation_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Unique identifier of this row | `00000000-0000-0000-0000-000000000001` |
| 1380 | Library Item ID | `library_id` | `uuid` | N | Y | `library_item.library_id` | Y | - | N | Y | N | Y | References library_item.library_id | `00000000-0000-0000-0000-000000000001` |
| 1381 | Regulatory Clause ID | `regulatory_clause_id` | `uuid` | N | Y | `regulatory_clause.regulatory_clause_id` | Y | - | N | Y | N | Y | References regulatory_clause.regulatory_clause_id | `00000000-0000-0000-0000-000000000001` |
| 1382 | Application Rationale | `application_note` | `text` | N | N | - | N | - | N | N | N | Y | Application Rationale | `Applied to access permission requirements` |
| 1383 | Citation Text | `citation_snapshot` | `text` | N | N | - | Y | - | N | N | N | Y | Preserves the document title, edition and clause display as of the time of application | `Reference document for review Rev.1 / 4.1` |
| 1384 | Display Order | `sort_order` | `integer` | N | N | - | Y | - | N | N | N | Y | Display Order | `1` |
| 1385 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Created At | `2026-09-01T00:00:00Z` |
| 1386 | Created By | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |
| 1387 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Updated At | `2026-09-01T00:00:00Z` |
| 1388 | Updated By | `updated_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | Y | N | Y | References app_user.user_id | `00000000-0000-0000-0000-000000000001` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `uq_library_item_regulation_1` | UNIQUE | `library_id, regulatory_clause_id` | UNIQUE(library_id,regulatory_clause_id) |
| `ck_library_item_regulation_sort_order` | CHECK | `sort_order` | CHECK (sort_order >= 1) |
| `rule_library_item_regulation_2` | Business validation | - | When a library item is applied to a URS, its clause links and citation text are copied to requirement_regulation; later changes to the library item's basis are not automatically propagated to URSs it has already been applied to. |

[↑ Back to top](#top)

---

## Operation

<a id="table-maintenance_window"></a>
### 87. Maintenance Mode History (`maintenance_window`)

| Item | Definition |
|---|---|
| Description | History of notices, starts, ends and cancellations of maintenance mode, which blocks write requests before deployment or infrastructure work |
| Primary Key | `maintenance_window_id` |
| Main References (FK) | `created_by, started_by, ended_by` |
| GxP Criticality | High |
| Audit Target | Y |
| Retention / Deletion | Retained for the auditable period |

#### Column Definitions

> `NN`: Not Null · `UQ`: Unique · `IDX`: Index · `Sensitive`: personal / sensitive information

| No | Logical Name | Physical Name | Type | PK | FK | Reference | NN | Default | UQ | IDX | Sensitive | Audit | Description / Business Rule | Example |
|---:|---|---|---|:---:|:---:|---|:---:|---|:---:|:---:|:---:|:---:|---|---|
| 1389 | Maintenance ID | `maintenance_window_id` | `uuid` | Y | N | - | Y | `gen_random_uuid()` | Y | Y | N | Y | Unique identifier of this row | `00000000-0000-0000-0000-000000000001` |
| 1390 | Status | `status` | `varchar(20)` | N | N | - | Y | - | N | N | N | Y | SCHEDULED=notice, ACTIVE=in maintenance, ENDED=ended, CANCELLED=cancelled. Only one maintenance window can be in progress (SCHEDULED/ACTIVE) per DB (uq_maintenance_window_open) | `SCHEDULED` |
| 1391 | Maintenance Type | `maintenance_type` | `varchar(20)` | N | N | - | Y | - | N | N | N | Y | DEPLOYMENT=deployment, INFRASTRUCTURE=infrastructure work, EMERGENCY=emergency | `DEPLOYMENT` |
| 1392 | Planned Start At | `planned_start_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Announced planned start time of the maintenance | `2026-09-01T13:00:00Z` |
| 1393 | Expected End At | `expected_end_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Expected end time of the maintenance. When entered together with the planned start time, it must be later than the planned start time (ck_maintenance_window_period) | `2026-09-01T15:00:00Z` |
| 1394 | Started At | `started_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Time the maintenance started. Required for ACTIVE/ENDED and NULL for SCHEDULED/CANCELLED (ck_maintenance_window_progress) | `2026-09-01T13:00:00Z` |
| 1395 | Ended At | `ended_at` | `timestamptz` | N | N | - | N | - | N | N | N | Y | Time the maintenance ended or the notice was cancelled. Required for ENDED/CANCELLED and NULL for SCHEDULED/ACTIVE (ck_maintenance_window_progress) | `2026-09-01T14:30:00Z` |
| 1396 | Maintenance Reason | `reason` | `varchar(500)` | N | N | - | Y | - | N | N | N | Y | Reason for the maintenance | `Regular deployment` |
| 1397 | Change Reference | `change_reference` | `varchar(100)` | N | N | - | N | - | N | N | N | Y | Change number linked to the maintenance. Required for ACTIVE/ENDED (ck_maintenance_window_change_reference) | `CHG-2026-001` |
| 1398 | Created By | `created_by` | `uuid` | N | Y | `app_user.user_id` | Y | - | N | N | N | Y | User who registered the maintenance. References app_user.user_id | `00000000-0000-0000-0000-000000000001` |
| 1399 | Started By | `started_by` | `uuid` | N | Y | `app_user.user_id` | N | - | N | N | N | Y | User who started the maintenance. Required for ACTIVE (ck_maintenance_window_progress). References app_user.user_id | `00000000-0000-0000-0000-000000000001` |
| 1400 | Ended By | `ended_by` | `uuid` | N | Y | `app_user.user_id` | N | - | N | N | N | Y | User who ended the maintenance or cancelled the notice. Required for ENDED/CANCELLED (ck_maintenance_window_progress). References app_user.user_id | `00000000-0000-0000-0000-000000000001` |
| 1401 | Created At | `created_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | Y | N | Y | Created At | `2026-09-01T00:00:00Z` |
| 1402 | Updated At | `updated_at` | `timestamptz` | N | N | - | Y | `CURRENT_TIMESTAMP` | N | N | N | Y | Updated At | `2026-09-01T00:00:00Z` |

#### Constraints

| Constraint | Type | Columns | Condition / Rule |
|---|---|---|---|
| `ck_maintenance_window_status` | CHECK | `status` | CHECK (status IN ('SCHEDULED','ACTIVE','ENDED','CANCELLED')) |
| `ck_maintenance_window_type` | CHECK | `maintenance_type` | CHECK (maintenance_type IN ('DEPLOYMENT','INFRASTRUCTURE','EMERGENCY')) |
| `ck_maintenance_window_period` | CHECK | `planned_start_at, expected_end_at` | CHECK (planned_start_at IS NULL OR expected_end_at IS NULL OR expected_end_at > planned_start_at) |
| `ck_maintenance_window_progress` | CHECK | `status, started_at, started_by, ended_at, ended_by` | CHECK ((status = 'SCHEDULED' AND started_at IS NULL AND ended_at IS NULL) OR (status = 'ACTIVE' AND started_at IS NOT NULL AND started_by IS NOT NULL AND ended_at IS NULL) OR (status = 'ENDED' AND started_at IS NOT NULL AND ended_at IS NOT NULL AND ended_by IS NOT NULL) OR (status = 'CANCELLED' AND started_at IS NULL AND ended_at IS NOT NULL AND ended_by IS NOT NULL)) |
| `ck_maintenance_window_change_reference` | CHECK | `status, change_reference` | CHECK (status IN ('SCHEDULED','CANCELLED') OR change_reference IS NOT NULL) |
| `uq_maintenance_window_open` | UNIQUE | `status` | UNIQUE ((TRUE)) WHERE status IN ('SCHEDULED','ACTIVE') |

#### Business Rules

Keeps the history of maintenance-mode notices, starts, ends and cancellations in each customer DB. Only one maintenance window can be in progress (SCHEDULED/ACTIVE) per DB (uq_maintenance_window_open).

Starting a maintenance records started_at and started_by, and ending it or cancelling the notice records ended_at and ended_by. A maintenance can be cancelled (CANCELLED) only before it starts (ck_maintenance_window_progress). The change reference (change_reference) is required for ACTIVE/ENDED (ck_maintenance_window_change_reference).

Every notice, start, end and cancellation is recorded in the Audit Trail: with menu_code=ACCOUNTS when a user processes it, and with SYSTEM_PROCESS when a SYSTEM/BATCH actor processes it (rule_audit_trail_9, ck_audit_trail_10).

[↑ Back to top](#top)

---