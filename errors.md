(.venv) PS D:\MLOps\MLOpsLearnGuard> python -m ruff check --fix src/learnguard tests scripts
All checks passed!
(.venv) PS D:\MLOps\MLOpsLearnGuard> python -m ruff format src/learnguard tests scripts
37 files left unchanged
(.venv) PS D:\MLOps\MLOpsLearnGuard> python -m unittest discover -s tests -v
test_fallback_on_invalid_output_and_timeout (test_advisor.AdvisorTests.test_fallback_on_invalid_output_and_timeout) ... ok
test_openai_adapter_uses_structured_output_and_validator (test_advisor.AdvisorTests.test_openai_adapter_uses_structured_output_and_validator) ... ok
test_prompt_injection_category_is_not_sent_as_data (test_advisor.AdvisorTests.test_prompt_injection_category_is_not_sent_as_data) ... ok
test_provider_disabled_without_explicit_approvals_and_prediction_is_unchanged (test_advisor.AdvisorTests.test_provider_disabled_without_explicit_approvals_and_prediction_is_unchanged) ... ok
test_reject_unknown_reference_and_score_change (test_advisor.AdvisorTests.test_reject_unknown_reference_and_score_change) ... ok
test_auth_and_brief_review_case_audit (test_api.ApiTests.test_auth_and_brief_review_case_audit) ... ok
test_cohort_list_and_summary_endpoint (test_api.ApiTests.test_cohort_list_and_summary_endpoint) ... ok
test_database_incident_and_recovery (test_api.ApiTests.test_database_incident_and_recovery) ... ok
test_enriched_evidence_and_actor_identity (test_api.ApiTests.test_enriched_evidence_and_actor_identity) ... ok
test_idempotency_key_cannot_silently_switch_dataset (test_api.ApiTests.test_idempotency_key_cannot_silently_switch_dataset) ... ok
test_invalid_json_value_rolls_back_import (test_api.ApiTests.test_invalid_json_value_rolls_back_import) ... ok
test_malformed_request_and_idempotency (test_api.ApiTests.test_malformed_request_and_idempotency) ... ok
test_production_requires_distinct_strong_tokens (test_api.ApiTests.test_production_requires_distinct_strong_tokens) ... ok
test_schema_errors_missing_records_and_repeat_policy (test_api.ApiTests.test_schema_errors_missing_records_and_repeat_policy) ... ok
test_audit_event_logged_on_query (test_assistant_api.AssistantApiTests.test_audit_event_logged_on_query)
Verify audit_events table logs assistant threads, queries, responses, and feedback. ... [2026-11-22 18:09:31,704] WARNING in api: assistant fallback triggered without prediction context: HTTPConnectionPool(host='host.docker.internal', port=11434): Max retries exceeded with url: /v1/chat/completions (Caused by NewConnectionError("HTTPConnection(host='host.docker.internal', port=11434): Failed to establish a new connection: [WinError 10061] No connection could be made because the target machine actively refused it"))
ok
test_chat_api_calls_gemini_and_persists_generation_metadata (test_assistant_api.AssistantApiTests.test_chat_api_calls_gemini_and_persists_generation_metadata)
A chat request with a prediction calls Gemini and persists its validated result. ... ok
test_create_and_list_threads (test_assistant_api.AssistantApiTests.test_create_and_list_threads)
Create new assistant thread and retrieve list of threads for advisor. ... ok
test_db_dao_crud_and_cascade (test_assistant_api.AssistantApiTests.test_db_dao_crud_and_cascade)
Verify direct db.py DAO functions and cascade deletion. ... ok
test_post_feedback (test_assistant_api.AssistantApiTests.test_post_feedback)
Submit feedback on assistant response and verify database persistence. ... [2026-11-22 18:09:34,613] WARNING in api: assistant fallback triggered without prediction context: HTTPConnectionPool(host='host.docker.internal', port=11434): Max retries exceeded with url: /v1/chat/completions (Caused by NewConnectionError("HTTPConnection(host='host.docker.internal', port=11434): Failed to establish a new connection: [WinError 10061] No connection could be made because the target machine actively refused it"))
ok
test_post_message_json (test_assistant_api.AssistantApiTests.test_post_message_json)
Post a message and receive standard non-streaming JSON response. ... ok
test_post_message_sse_streaming (test_assistant_api.AssistantApiTests.test_post_message_sse_streaming)
Post a message with Accept: text/event-stream and verify SSE events stream. ... ok
test_unauthenticated_assistant_endpoints (test_assistant_api.AssistantApiTests.test_unauthenticated_assistant_endpoints)
Endpoints return 401 Unauthorized when missing authentication token. ... ok
test_blank_content_is_rejected_without_persisting (test_assistant_api.AssistantMultiTurnTests.test_blank_content_is_rejected_without_persisting) ... ok
test_create_thread_returns_full_contract (test_assistant_api.AssistantMultiTurnTests.test_create_thread_returns_full_contract) ... ok
test_first_turn_prompt_has_no_history (test_assistant_api.AssistantMultiTurnTests.test_first_turn_prompt_has_no_history) ... ok
test_generation_failure_leaves_no_pending_message (test_assistant_api.AssistantMultiTurnTests.test_generation_failure_leaves_no_pending_message) ... ok
test_history_is_capped_at_six_messages (test_assistant_api.AssistantMultiTurnTests.test_history_is_capped_at_six_messages) ... ok
test_history_is_handed_to_the_prompt_engine_when_it_accepts_it (test_assistant_api.AssistantMultiTurnTests.test_history_is_handed_to_the_prompt_engine_when_it_accepts_it) ... ok
test_history_is_scoped_to_the_current_thread (test_assistant_api.AssistantMultiTurnTests.test_history_is_scoped_to_the_current_thread) ... ok
test_messages_endpoint_contract_ordering_and_count (test_assistant_api.AssistantMultiTurnTests.test_messages_endpoint_contract_ordering_and_count) ... ok
test_missing_content_field_is_rejected (test_assistant_api.AssistantMultiTurnTests.test_missing_content_field_is_rejected) ... ok
test_new_thread_has_empty_history (test_assistant_api.AssistantMultiTurnTests.test_new_thread_has_empty_history) ... ok
test_provider_failure_persists_a_safe_reply (test_assistant_api.AssistantMultiTurnTests.test_provider_failure_persists_a_safe_reply) ... ok
test_reloading_messages_keeps_history_stable (test_assistant_api.AssistantMultiTurnTests.test_reloading_messages_keeps_history_stable) ... ok
test_second_turn_includes_first_turn_once (test_assistant_api.AssistantMultiTurnTests.test_second_turn_includes_first_turn_once) ... ok
test_switching_back_to_an_earlier_thread_keeps_its_own_history (test_assistant_api.AssistantMultiTurnTests.test_switching_back_to_an_earlier_thread_keeps_its_own_history) ... ok
test_turn_persistence_keeps_both_sides_in_order (test_assistant_api.AssistantMultiTurnTests.test_turn_persistence_keeps_both_sides_in_order) ... ok
test_matching_module_and_presentation_are_required (test_assistant_api.AssistantPredictionIdentityTests.test_matching_module_and_presentation_are_required) ... ok
test_missing_prediction_never_calls_the_llm_without_context (test_assistant_api.AssistantPredictionIdentityTests.test_missing_prediction_never_calls_the_llm_without_context) ... ok
test_multiple_students_keep_their_own_prediction (test_assistant_api.AssistantPredictionIdentityTests.test_multiple_students_keep_their_own_prediction) ... ok
test_non_ready_prediction_is_not_used_as_context (test_assistant_api.AssistantPredictionIdentityTests.test_non_ready_prediction_is_not_used_as_context) ... ok
test_prediction_matches_student_module_and_presentation (test_assistant_api.AssistantPredictionIdentityTests.test_prediction_matches_student_module_and_presentation) ... ok
test_stored_prediction_identity_is_not_rewritten (test_assistant_api.AssistantPredictionIdentityTests.test_stored_prediction_identity_is_not_rewritten) ... ok
test_student_without_prediction_gets_no_data_message (test_assistant_api.AssistantPredictionIdentityTests.test_student_without_prediction_gets_no_data_message) ... ok
test_thread_identity_is_kept_for_later_turns (test_assistant_api.AssistantPredictionIdentityTests.test_thread_identity_is_kept_for_later_turns) ... ok
test_unknown_student_never_receives_another_students_prediction (test_assistant_api.AssistantPredictionIdentityTests.test_unknown_student_never_receives_another_students_prediction) ... ok
test_admin_feedback_is_allowed (test_assistant_api.AssistantThreadAuthorizationTests.test_admin_feedback_is_allowed) ... ok
test_admin_get_reads_any_thread (test_assistant_api.AssistantThreadAuthorizationTests.test_admin_get_reads_any_thread) ... ok
test_admin_post_is_allowed_on_any_thread (test_assistant_api.AssistantThreadAuthorizationTests.test_admin_post_is_allowed_on_any_thread) ... ok
test_anonymous_get_is_unauthenticated (test_assistant_api.AssistantThreadAuthorizationTests.test_anonymous_get_is_unauthenticated) ... ok
test_non_owner_feedback_is_forbidden_without_side_effects (test_assistant_api.AssistantThreadAuthorizationTests.test_non_owner_feedback_is_forbidden_without_side_effects) ... ok
test_non_owner_get_is_forbidden (test_assistant_api.AssistantThreadAuthorizationTests.test_non_owner_get_is_forbidden) ... ok
test_non_owner_post_is_forbidden_without_side_effects (test_assistant_api.AssistantThreadAuthorizationTests.test_non_owner_post_is_forbidden_without_side_effects) ... ok
test_owner_feedback_is_recorded (test_assistant_api.AssistantThreadAuthorizationTests.test_owner_feedback_is_recorded) ... ok
test_owner_get_returns_history_and_keeps_contract (test_assistant_api.AssistantThreadAuthorizationTests.test_owner_get_returns_history_and_keeps_contract) ... ok
test_owner_post_persists_both_turns (test_assistant_api.AssistantThreadAuthorizationTests.test_owner_post_persists_both_turns) ... ok
test_unknown_resources_return_not_found (test_assistant_api.AssistantThreadAuthorizationTests.test_unknown_resources_return_not_found) ... ok
test_citation_validator_alias_function (test_assistant_llm.TestAssistantLLM.test_citation_validator_alias_function)
Both validate_assistant_response and validate_response_citations work identically. ... ok
test_citation_validator_catches_hallucinated_ids (test_assistant_llm.TestAssistantLLM.test_citation_validator_catches_hallucinated_ids)
Citation validator fails when unknown or hallucinated evidence ID is cited. ... ok
test_citation_validator_catches_unsafe_words (test_assistant_llm.TestAssistantLLM.test_citation_validator_catches_unsafe_words)
Citation validator flags judgmental, psychological, or causal assertions. ... ok
test_citation_validator_valid_ids (test_assistant_llm.TestAssistantLLM.test_citation_validator_valid_ids)
Citation validator passes when all citations match valid evidence IDs. ... ok
test_citation_validator_without_citations (test_assistant_llm.TestAssistantLLM.test_citation_validator_without_citations)
A general guidance statement with no citations and no unsafe terms is valid. ... ok
test_configured_assistant_provider_none_by_default (test_assistant_llm.TestAssistantLLM.test_configured_assistant_provider_none_by_default)
configured_assistant_provider returns None when provider is 'none'. ... ok
test_configured_assistant_provider_requires_keys_when_openai (test_assistant_llm.TestAssistantLLM.test_configured_assistant_provider_requires_keys_when_openai)
configured_assistant_provider returns callable that raises OSError if API key missing. ... ok
test_configured_gemini_assistant_provider_sends_prompts (test_assistant_llm.TestAssistantLLM.test_configured_gemini_assistant_provider_sends_prompts)
Gemini adapter uses configured model/key and returns generated text. ... ok
test_context_builder_missing_risk_score (test_assistant_llm.TestAssistantLLM.test_context_builder_missing_risk_score)
Context builder raises ValueError if risk_score is None. ... ok
test_context_builder_rejects_non_ready (test_assistant_llm.TestAssistantLLM.test_context_builder_rejects_non_ready)
Context builder raises ValueError if status is not READY. ... ok
test_context_builder_valid_prediction (test_assistant_llm.TestAssistantLLM.test_context_builder_valid_prediction)
Context builder extracts all fields, evidence IDs, and SHAP directions accurately. ... ok
test_context_builder_with_cohort_and_history (test_assistant_llm.TestAssistantLLM.test_context_builder_with_cohort_and_history)
Context builder retains cohort stats and intervention history when supplied. ... ok
test_execute_assistant_turn_with_hallucinating_provider_triggers_fallback (test_assistant_llm.TestAssistantLLM.test_execute_assistant_turn_with_hallucinating_provider_triggers_fallback)
execute_assistant_turn falls back to rule_template when provider invents fake evidence IDs. ... ok
test_execute_assistant_turn_with_mock_provider_success (test_assistant_llm.TestAssistantLLM.test_execute_assistant_turn_with_mock_provider_success)
execute_assistant_turn returns LLM response when provider produces valid citations. ... ok
test_execute_assistant_turn_with_none_provider (test_assistant_llm.TestAssistantLLM.test_execute_assistant_turn_with_none_provider)
execute_assistant_turn falls back when no provider is passed. ... ok
test_execute_assistant_turn_with_provider_exception_triggers_fallback (test_assistant_llm.TestAssistantLLM.test_execute_assistant_turn_with_provider_exception_triggers_fallback)
execute_assistant_turn falls back gracefully when provider raises TimeoutError. ... ok
test_execute_assistant_turn_with_unsafe_provider_triggers_fallback (test_assistant_llm.TestAssistantLLM.test_execute_assistant_turn_with_unsafe_provider_triggers_fallback)
execute_assistant_turn falls back when provider uses forbidden words. ... ok
test_fallback_generator_empty_evidence (test_assistant_llm.TestAssistantLLM.test_fallback_generator_empty_evidence)
Fallback generator behaves gracefully when valid_evidence is empty. ... ok
test_fallback_generator_structure (test_assistant_llm.TestAssistantLLM.test_fallback_generator_structure)
Fallback generator returns properly formatted natural Vietnamese paragraphs without technical IDs. ... ok
test_format_feature_signal_differentiates_zero_and_null (test_assistant_llm.TestAssistantLLM.test_format_feature_signal_differentiates_zero_and_null)
Feature formatter cleanly distinguishes 0 values from null/missing data. ... ok
test_gemini_request_error_uses_safe_fallback (test_assistant_llm.TestAssistantLLM.test_gemini_request_error_uses_safe_fallback)
A Gemini transport error does not escape the turn or produce an LLM result. ... ok
test_prompt_builder_contains_system_guardrails (test_assistant_llm.TestAssistantLLM.test_prompt_builder_contains_system_guardrails)
System prompt contains strict non-negotiable guardrails and natural language instructions. ... ok
test_prompt_builder_includes_context_evidence (test_assistant_llm.TestAssistantLLM.test_prompt_builder_includes_context_evidence)
User prompt builder includes student data, risk score, evidence tags, and user query. ... ok
test_prompt_injection_defense_in_prompt (test_assistant_llm.TestAssistantLLM.test_prompt_injection_defense_in_prompt)
User prompt wraps adversarial input inside query block without leaking control. ... ok
test_adapter_without_stream_sends_one_honest_chunk (test_assistant_streaming.AssistantStreamingTests.test_adapter_without_stream_sends_one_honest_chunk) ... ok
test_chunks_are_forwarded_while_the_generator_is_still_blocked (test_assistant_streaming.AssistantStreamingTests.test_chunks_are_forwarded_while_the_generator_is_still_blocked) ... ok
test_client_disconnect_saves_interrupted_reply_and_closes_generator (test_assistant_streaming.AssistantStreamingTests.test_client_disconnect_saves_interrupted_reply_and_closes_generator) ... ok
test_guardrail_violation_is_flagged_at_stream_end (test_assistant_streaming.AssistantStreamingTests.test_guardrail_violation_is_flagged_at_stream_end) ... ok
test_non_streaming_request_still_returns_json (test_assistant_streaming.AssistantStreamingTests.test_non_streaming_request_still_returns_json) ... ok
test_stream_completes_and_persists_every_chunk_in_order (test_assistant_streaming.AssistantStreamingTests.test_stream_completes_and_persists_every_chunk_in_order) ... ok
test_stream_error_emits_error_event_and_saves_the_partial_reply (test_assistant_streaming.AssistantStreamingTests.test_stream_error_emits_error_event_and_saves_the_partial_reply) ... [2026-11-22 18:09:49,032] ERROR in api: assistant stream failed request_id=00ea3101b6604baabd997b5c1c2c2bdd
Traceback (most recent call last):
  File "D:\MLOps\MLOpsLearnGuard\src\learnguard\api.py", line 1345, in event_stream
    for delta in stream:
                 ^^^^^^
  File "D:\MLOps\MLOpsLearnGuard\src\learnguard\api.py", line 1205, in _clean_tag_stream
    for chunk in chunks:
                 ^^^^^^
  File "D:\MLOps\MLOpsLearnGuard\tests\test_assistant_streaming.py", line 229, in generator
    raise RuntimeError("provider died")
RuntimeError: provider died
ok
test_audit_failure_rolls_back_every_review_decision (test_assistant_transactions.AdvisorWriteTransactionTests.test_audit_failure_rolls_back_every_review_decision) ... [2026-11-22 18:09:51,258] ERROR in api: database_error request_id=fe345197b1884fd2ae5aead5c684afcc
[2026-11-22 18:09:51,264] ERROR in api: database_error request_id=e1f72cbeca644aec887827911bb8e790
[2026-11-22 18:09:51,274] ERROR in api: database_error request_id=60ce1d21b87642b2b2fe9ffde1336940
ok
test_case_decision_writes_complete_audit_metadata (test_assistant_transactions.AdvisorWriteTransactionTests.test_case_decision_writes_complete_audit_metadata) ... ok
test_failed_audit_rolls_back_case_decision (test_assistant_transactions.AdvisorWriteTransactionTests.test_failed_audit_rolls_back_case_decision) ... [2026-11-22 18:09:55,721] ERROR in api: database_error request_id=12cbf06490ad4f2da38b61813d6a7bf9
ok
test_failed_audit_rolls_back_review_and_version_bump (test_assistant_transactions.AdvisorWriteTransactionTests.test_failed_audit_rolls_back_review_and_version_bump) ... [2026-11-22 18:09:57,964] ERROR in api: database_error request_id=1bfd0c12a3c241f1ab8e97d77e3c05be
ok
test_successful_review_writes_complete_audit_metadata (test_assistant_transactions.AdvisorWriteTransactionTests.test_successful_review_writes_complete_audit_metadata) ... ok
test_assistant_audit_rows_carry_full_metadata (test_assistant_transactions.AssistantTransactionTests.test_assistant_audit_rows_carry_full_metadata) ... ok
test_audit_failure_in_phase_a_rolls_back_user_and_reserved_reply (test_assistant_transactions.AssistantTransactionTests.test_audit_failure_in_phase_a_rolls_back_user_and_reserved_reply) ... [2026-11-22 18:10:00,622] ERROR in api: database_error request_id=385e78ac3bd34de9bc410bfa6dad5cc7
ok
test_audit_failure_in_phase_b_keeps_the_turn_without_a_partial_reply (test_assistant_transactions.AssistantTransactionTests.test_audit_failure_in_phase_b_keeps_the_turn_without_a_partial_reply) ... [2026-11-22 18:10:00,821] ERROR in api: database_error request_id=822c5b7917ff43ecb17edf7242505e32
ok
test_message_insert_failure_in_phase_a_writes_nothing (test_assistant_transactions.AssistantTransactionTests.test_message_insert_failure_in_phase_a_writes_nothing) ... [2026-11-22 18:10:01,002] ERROR in api: database_error request_id=ef926a0f94ee4563aefa41949a31cd3b
ok
test_missing_reply_placeholder_in_phase_b_keeps_no_partial_assistant_row (test_assistant_transactions.AssistantTransactionTests.test_missing_reply_placeholder_in_phase_b_keeps_no_partial_assistant_row) ... [2026-11-22 18:10:01,189] ERROR in api: database_error request_id=7546121d5c6f44abaf53c6177b23b7a2
ok
test_pending_reply_is_recovered_and_never_replayed_as_history (test_assistant_transactions.AssistantTransactionTests.test_pending_reply_is_recovered_and_never_replayed_as_history) ... [2026-11-22 18:10:01,383] ERROR in api: database_error request_id=72c4f9b41ad6472da3bf7d3b52e1b85d
ok
test_stream_reply_stays_pending_until_the_stream_completes (test_assistant_transactions.AssistantTransactionTests.test_stream_reply_stays_pending_until_the_stream_completes) ... ok
test_unexpected_generation_error_still_persists_a_safe_reply (test_assistant_transactions.AssistantTransactionTests.test_unexpected_generation_error_still_persists_a_safe_reply) ... [2026-11-22 18:10:01,801] ERROR in api: assistant generation failed request_id=8940f508af0043f8b7aa9b9014bd7d31
Traceback (most recent call last):
  File "D:\MLOps\MLOpsLearnGuard\src\learnguard\api.py", line 1742, in send_thread_message
    ) = _generate_assistant_reply(
        ^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "D:\MLOps\MLOpsLearnGuard\src\learnguard\api.py", line 1477, in _generate_assistant_reply
    ctx = assistant_context.build_student_assistant_context(pred_data)
          ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "E:\Anaconda\Lib\unittest\mock.py", line 1139, in __call__
    return self._mock_call(*args, **kwargs)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "E:\Anaconda\Lib\unittest\mock.py", line 1143, in _mock_call
    return self._execute_mock_call(*args, **kwargs)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "E:\Anaconda\Lib\unittest\mock.py", line 1198, in _execute_mock_call
    raise effect
RuntimeError: prompt engine exploded
ok
test_delete_is_rejected_even_for_the_table_owner (test_audit_postgres.AuditImmutabilityTests.test_delete_is_rejected_even_for_the_table_owner) ... skipped 'set LEARNGUARD_TEST_POSTGRES_URL to run PostgreSQL integration tests'
test_immutability_migration_is_rerunnable (test_audit_postgres.AuditImmutabilityTests.test_immutability_migration_is_rerunnable) ... skipped 'set LEARNGUARD_TEST_POSTGRES_URL to run PostgreSQL integration tests'
test_rolled_back_transaction_leaves_no_partial_row (test_audit_postgres.AuditImmutabilityTests.test_rolled_back_transaction_leaves_no_partial_row) ... skipped 'set LEARNGUARD_TEST_POSTGRES_URL to run PostgreSQL integration tests'
test_runtime_role_can_append_but_cannot_bypass_protection (test_audit_postgres.AuditImmutabilityTests.test_runtime_role_can_append_but_cannot_bypass_protection) ... skipped 'set LEARNGUARD_TEST_POSTGRES_URL to run PostgreSQL integration tests'
test_truncate_is_rejected (test_audit_postgres.AuditImmutabilityTests.test_truncate_is_rejected) ... skipped 'set LEARNGUARD_TEST_POSTGRES_URL to run PostgreSQL integration tests'
test_update_is_rejected_even_for_the_table_owner (test_audit_postgres.AuditImmutabilityTests.test_update_is_rejected_even_for_the_table_owner) ... skipped 'set LEARNGUARD_TEST_POSTGRES_URL to run PostgreSQL integration tests'
test_valid_insert_is_accepted_and_readable (test_audit_postgres.AuditImmutabilityTests.test_valid_insert_is_accepted_and_readable) ... skipped 'set LEARNGUARD_TEST_POSTGRES_URL to run PostgreSQL integration tests'
test_delete_is_rejected (test_audit_sqlite.SqliteAuditImmutabilityTests.test_delete_is_rejected) ... ok
test_event_keeps_every_required_field (test_audit_sqlite.SqliteAuditImmutabilityTests.test_event_keeps_every_required_field) ... ok
test_failed_transaction_leaves_no_partial_event (test_audit_sqlite.SqliteAuditImmutabilityTests.test_failed_transaction_leaves_no_partial_event) ... ok
test_update_is_rejected (test_audit_sqlite.SqliteAuditImmutabilityTests.test_update_is_rejected) ... ok
test_future_events_do_not_change_features (test_data.DataTests.test_future_events_do_not_change_features) ... ok
test_notebook_features_and_cutoff (test_data.DataTests.test_notebook_features_and_cutoff) ... ok
test_prepare_manifest (test_data.DataTests.test_prepare_manifest) ... ok
test_snapshot_ids_change_with_raw_source_fingerprint (test_data.DataTests.test_snapshot_ids_change_with_raw_source_fingerprint) ... ok
test_content_digest_ignores_key_order_and_detects_changes (test_dataset_traceability.DatasetIdentityTests.test_content_digest_ignores_key_order_and_detects_changes) ... ok
test_raw_and_manifest_share_one_dataset_identity (test_dataset_traceability.DatasetIdentityTests.test_raw_and_manifest_share_one_dataset_identity) ... ok
test_snapshot_id_changes_with_dataset_fingerprint (test_dataset_traceability.DatasetIdentityTests.test_snapshot_id_changes_with_dataset_fingerprint) ... ok
test_idempotency_key_rejects_a_different_source_dataset (test_dataset_traceability.PredictionTraceTests.test_idempotency_key_rejects_a_different_source_dataset) ... ok
test_run_records_dataset_model_schema_and_cutoff (test_dataset_traceability.PredictionTraceTests.test_run_records_dataset_model_schema_and_cutoff) ... ok
test_model_aliases_share_one_pipeline (test_ml.MlTests.test_model_aliases_share_one_pipeline) ... ok
test_packaged_model_prediction_and_api (test_ml.MlTests.test_packaged_model_prediction_and_api) ... ok
test_prediction_output_json_schema_validation (test_ml.MlTests.test_prediction_output_json_schema_validation) ... ok
test_schema_guard (test_ml.MlTests.test_schema_guard) ... ok
test_expired_wrong_issuer_and_wrong_audience_rejected (test_oidc.OidcTokenTests.test_expired_wrong_issuer_and_wrong_audience_rejected) ... ok
test_signature_tampering_rejected (test_oidc.OidcTokenTests.test_signature_tampering_rejected) ... ok
test_valid_signature_audience_issuer_and_role (test_oidc.OidcTokenTests.test_valid_signature_audience_issuer_and_role) ... ok
test_admin_user_status_change_is_audited_as_verified_subject (test_oidc_api.OidcApiTests.test_admin_user_status_change_is_audited_as_verified_subject) ... ok
test_missing_invalid_and_unprivileged_token_responses (test_oidc_api.OidcApiTests.test_missing_invalid_and_unprivileged_token_responses) ... ok
test_oidc_actor_is_claim_derived_and_revocation_blocks_existing_token (test_oidc_api.OidcApiTests.test_oidc_actor_is_claim_derived_and_revocation_blocks_existing_token) ... ok
test_ignored_insert_and_boolean_aggregate_translate (test_postgres_compat.PostgresCompatibilityTests.test_ignored_insert_and_boolean_aggregate_translate) ... ok
test_postgres_url_detection (test_postgres_compat.PostgresCompatibilityTests.test_postgres_url_detection) ... ok
test_prediction_json_filters_translate_to_postgres (test_postgres_compat.PostgresCompatibilityTests.test_prediction_json_filters_translate_to_postgres) ... ok
test_qmark_bind_translation_and_literals (test_postgres_compat.PostgresCompatibilityTests.test_qmark_bind_translation_and_literals) ... ok
test_qmark_translation_skips_identifiers_and_comments (test_postgres_compat.PostgresCompatibilityTests.test_qmark_translation_skips_identifiers_and_comments) ... ok
test_import_is_idempotent_and_readback_matches_the_dataset (test_postgres_oulad.PostgresOuladTests.test_import_is_idempotent_and_readback_matches_the_dataset) ... skipped 'set LEARNGUARD_TEST_POSTGRES_URL to run PostgreSQL integration tests'
test_registry_records_notebook_schema_and_checksums (test_pretrained.PretrainedModelTests.test_registry_records_notebook_schema_and_checksums) ... ok
test_rejects_incompatible_sklearn_runtime (test_pretrained.PretrainedModelTests.test_rejects_incompatible_sklearn_runtime) ... ok
test_rejects_incomplete_input_and_outcome_fields (test_pretrained.PretrainedModelTests.test_rejects_incomplete_input_and_outcome_fields) ... ok
test_rejects_modified_artifact (test_pretrained.PretrainedModelTests.test_rejects_modified_artifact) ... ok
test_scores_all_four_models_without_claiming_day27_risk (test_pretrained.PretrainedModelTests.test_scores_all_four_models_without_claiming_day27_risk) ... D:\MLOps\MLOpsLearnGuard\.venv\Lib\site-packages\xgboost\core.py:158: UserWarning: [18:10:07] WARNING: C:\buildkite-agent\builds\buildkite-windows-cpu-autoscaling-group-i-08cbc0333d8d4aae1-1\xgboost\xgboost-ci-windows\src\data\../common/error_msg.h:80: If you are loading a serialized model (like pickle in Python, RDS in R) or
configuration generated by an older version of XGBoost, please export the model by calling
`Booster.save_model` from that version first, then load it back in current version. See:

    https://xgboost.readthedocs.io/en/stable/tutorials/saving_model.html

for more details about differences between saving model and serializing.

  warnings.warn(smsg, UserWarning)
ok
test_scores_both_models_without_claiming_day27_risk (test_pretrained.PretrainedModelTests.test_scores_both_models_without_claiming_day27_risk) ... ok

----------------------------------------------------------------------
Ran 143 tests in 40.700s

OK (skipped=8)
(.venv) PS D:\MLOps\MLOpsLearnGuard> 