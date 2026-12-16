# Synthetic HOME/identity/store only; native curl parser/bad-CA loopback proof,
# mocked enrollment connections, native parsers/passage/age. No provider access.
mutt_wizard_case() {
	[ -x /usr/local/bin/python3 ] || skip 'python3 not installed'
	[ -x /usr/local/bin/mbsync ] || skip 'native isync parser not installed'
	[ -x /usr/local/bin/msmtp ] || skip 'native msmtp parser not installed'
	[ -x /usr/local/bin/neomutt ] || skip 'native neomutt parser not installed'
	[ -x /usr/local/bin/age ] && [ -x /usr/local/bin/bash ] || skip 'real passage fixture requires age and bash'
	# Drop harness Git/worktree and credential-store variables before fixtures.
	# Individual tests deliberately add selected variables back where relevant.
	(
		unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_COMMON_DIR
		unset PASSAGE_DIR PASSAGE_IDENTITIES_FILE PASSAGE_RECIPIENTS PASSAGE_RECIPIENTS_FILE PASSAGE_AGE VERTRICE_MAIL_PASSAGE
		# Optional private short root avoids native agent socket path limits
		# under the runner's deeply nested TMPDIR, including HOME-filesystem runs.
		TMPDIR="${MW_FIXTURE_TMPDIR:-${TMPDIR:-/tmp}}" PYTHONDONTWRITEBYTECODE=1 \
			/usr/local/bin/python3 "$REPO/.local/share/vertrice/tests/mutt-wizard.py" "$@"
	) >"$T/mw-out" 2>&1 || fail "$(cat "$T/mw-out")"
}
# One real-keyring test per watchdog. No timeout exemptions or shared fixture state.
t_mutt_wizard_build() { mutt_wizard_case Overlay.test_build_and_continuity; }
t_mutt_wizard_curl_parser() { mutt_wizard_case Overlay.test_real_curl_parser; }
t_mutt_wizard_curl_bad_ca() { mutt_wizard_case Overlay.test_real_curl_bad_ca_never_authenticates; }
# Five exact consent variants, each retaining the same cancellation/edit/
# credential-preservation assertions. Full standalone method still runs all.
t_mutt_wizard_endpoint_tls() { MW_ENDPOINT_ANSWER= mutt_wizard_case Overlay.test_endpoint_choices_and_tls_preservation; }
t_mutt_wizard_endpoint_tls_y() { MW_ENDPOINT_ANSWER=y mutt_wizard_case Overlay.test_endpoint_choices_and_tls_preservation; }
t_mutt_wizard_endpoint_tls_Y() { MW_ENDPOINT_ANSWER=Y mutt_wizard_case Overlay.test_endpoint_choices_and_tls_preservation; }
t_mutt_wizard_endpoint_tls_yes() { MW_ENDPOINT_ANSWER=yes mutt_wizard_case Overlay.test_endpoint_choices_and_tls_preservation; }
t_mutt_wizard_endpoint_tls_mixed() { MW_ENDPOINT_ANSWER=YeS mutt_wizard_case Overlay.test_endpoint_choices_and_tls_preservation; }
t_mutt_wizard_endpoint_tty() { mutt_wizard_case Overlay.test_root_endpoint_real_tty; }
t_mutt_wizard_namespace_endpoint_tty() { mutt_wizard_case Overlay.test_namespace_endpoint_real_tty; }
t_mutt_wizard_resume_tty() { mutt_wizard_case Overlay.test_resume_real_tty_enter; }
t_mutt_wizard_native() { mutt_wizard_case Overlay.test_new_A_then_B_native_parsers_foreign_preserved; }
t_mutt_wizard_resume() { mutt_wizard_case Overlay.test_checkpoint_next_invocation_resume; }
t_mutt_wizard_archive() { mutt_wizard_case Overlay.test_committed_archive_gap; }
t_mutt_wizard_retry() { mutt_wizard_case Overlay.test_parser_and_write_retry_immediate; }
t_mutt_wizard_auth_retry() { mutt_wizard_case Overlay.test_invalid_only_staged_and_correct_retry; }
t_mutt_wizard_git() { mutt_wizard_case Overlay.test_inherited_git_variables_cleared; }
t_mutt_wizard_stage() { mutt_wizard_case Overlay.test_stage_outside_git_required; }
t_mutt_wizard_marker() { mutt_wizard_case Overlay.test_marker_failure_restores_A_before_resume_B; }
t_mutt_wizard_collision() { mutt_wizard_case Overlay.test_credential_collision; }
t_mutt_wizard_binding_collision() { mutt_wizard_case Overlay.test_binding_collision_more_than_nine; }
t_mutt_wizard_edits() { mutt_wizard_case Overlay.test_external_edit_guard_and_symlink; }
t_mutt_wizard_published_edits() { mutt_wizard_case Overlay.test_published_external_edit_retained; }
t_mutt_wizard_symlink() { mutt_wizard_case Overlay.test_late_symlink; }
t_mutt_wizard_legacy() { mutt_wizard_case Overlay.test_legacy_refused; }
t_mutt_wizard_reuse() { mutt_wizard_case Overlay.test_reuse_never_overwritten; }
t_mutt_wizard_removal() { mutt_wizard_case Overlay.test_removal_refused; }
t_mutt_wizard_selectors() { mutt_wizard_case Overlay.test_multidigit_binding; }
t_mutt_wizard_tenth() { mutt_wizard_case Overlay.test_tenth_account_selector; }
t_mutt_wizard_ctrl_c_insert() { mutt_wizard_case Overlay.test_ctrl_c_insert; }
t_mutt_wizard_ctrl_c_readback() { mutt_wizard_case Overlay.test_ctrl_c_readback; }
t_mutt_wizard_ctrl_c_gap() { mutt_wizard_case Overlay.test_ctrl_c_link_phase_gap; }
t_mutt_wizard_ctrl_c_publish() { mutt_wizard_case Overlay.test_ctrl_c_publication; }
# Longer A/B/C end-to-end sequence remains in standalone qualification.
# Keep runner cases independent under the unchanged per-case watchdog.
t_mutt_wizard_edit_native() { mutt_wizard_case Overlay.test_lifecycle_edit_native_metadata_preserved; }
t_mutt_wizard_generated_alias() { mutt_wizard_case Overlay.test_lifecycle_generated_alias_name_edit; }
t_mutt_wizard_ambiguous_alias() { mutt_wizard_case Overlay.test_lifecycle_ambiguous_self_alias_refused; }
t_mutt_wizard_eof_refusal() { mutt_wizard_case Overlay.test_lifecycle_eof_reader_comment; }
t_mutt_wizard_default_retry() { mutt_wizard_case Overlay.test_lifecycle_default_retry; }
t_mutt_wizard_remove_last() { mutt_wizard_case Overlay.test_lifecycle_last_failure_resume; }
t_mutt_wizard_remove_marker() { mutt_wizard_case Overlay.test_lifecycle_remove_marker_failure; }
t_mutt_wizard_remove_checkpoint() { mutt_wizard_case Overlay.test_lifecycle_remove_postcommit_phase_failure; }
t_mutt_wizard_remove_archive() { mutt_wizard_case Overlay.test_lifecycle_remove_postcommit_archive_failure; }
t_mutt_wizard_remove_conflict() { mutt_wizard_case Overlay.test_lifecycle_remove_foreign_account_conflict; }
t_mutt_wizard_remove_symlink() { mutt_wizard_case Overlay.test_lifecycle_remove_symlink_refusal; }
t_mutt_wizard_remove_unsafe() { mutt_wizard_case Overlay.test_lifecycle_remove_unsafe_reader_no_evaluation; }
t_mutt_wizard_remove_smtp() { mutt_wizard_case Overlay.test_lifecycle_smtp_blocked; }
t_mutt_wizard_remove_ctrl_c() { mutt_wizard_case Overlay.test_lifecycle_remove_delete_ctrl_c; }
t_mutt_wizard_edit_ctrl_c() { mutt_wizard_case Overlay.test_lifecycle_edit_account_ctrl_c; }
t_mutt_wizard_writer_lock() { mutt_wizard_case Overlay.test_lifecycle_writer_lock; }
t_mutt_wizard_remove_committed_ctrl_c() { mutt_wizard_case Overlay.test_lifecycle_remove_committed_ctrl_c; }
# Native subtree opt-in; each uses only a disposable two-recipient keyring.
t_mutt_wizard_namespace() { mutt_wizard_case Overlay.test_namespace_native_recipients_and_next_invocation; }
t_mutt_wizard_namespace_overrides() { mutt_wizard_case Overlay.test_namespace_conflicting_overrides; }
t_mutt_wizard_namespace_paths() { mutt_wizard_case Overlay.test_namespace_unsafe_policy; }
t_mutt_wizard_namespace_changed() { mutt_wizard_case Overlay.test_namespace_policy_change_and_resume_refused; }
t_mutt_wizard_namespace_resume() { mutt_wizard_case Overlay.test_namespace_resume_collision_and_retry; }
t_mutt_wizard_namespace_unknown() { mutt_wizard_case Overlay.test_namespace_unrecognized_legacy_refused; }
t_mutt_wizard_namespace_store() { mutt_wizard_case Overlay.test_namespace_nondefault_active_store; }
t_mutt_wizard_namespace_fallback() { mutt_wizard_case Overlay.test_namespace_without_policy_keeps_root; }
t_mutt_wizard_namespace_absent() { mutt_wizard_case Overlay.test_namespace_absent_store_not_initialized; }
# Longer namespace A/B/C lifecycle is standalone, as for the root A/B/C case.
# Core repair receipts: native inherited argv/env tracing (including the old
# external printf positive control), exact generated high-port verified TLS,
# literal names, staged retry and atomic-lock SIGKILL recovery.
t_mutt_wizard_core_exec() { mutt_wizard_case Overlay.test_core_native_exec_observer; }
t_mutt_wizard_core_tls() { mutt_wizard_case Overlay.test_core_native_tls_exec_coverage; }
t_mutt_wizard_core_literal() { mutt_wizard_case Overlay.test_core_literal_names_and_plus_default; }
t_mutt_wizard_core_retry() { mutt_wizard_case Overlay.test_core_staged_network_retry_does_not_reinsert; }
t_mutt_wizard_core_sigkill() { mutt_wizard_case Overlay.test_core_sigkill_after_atomic_lock_link; }
# Historical 3de91 executable reconstruction, never owner pending/store data.
t_mutt_wizard_old_consent_resume() { skip 'historical executable not shipped; private Git history excluded'; }
t_mutt_wizard_old_password_resume() { skip 'historical executable not shipped; private Git history excluded'; }
t_mutt_wizard_old_saved_resume() { skip 'historical executable not shipped; private Git history excluded'; }
t_mutt_wizard_old_printf_edit() { skip 'historical executable not shipped; private Git history excluded'; }
t_mutt_wizard_profile_native() { mutt_wizard_case Overlay.test_afterrepair_generated_profile_native; }
# Sending: neomutt through msmtp, the secret from passage by passwordeval,
# against a loopback TLS SMTP fixture; ports and the bridge's pinned cert.
t_mutt_wizard_send() { mutt_wizard_case Overlay.test_neomutt_sends_through_msmtp_with_the_passage_secret; }
t_mutt_wizard_send_ports() { mutt_wizard_case Overlay.test_sending_port_and_bridge_pin; }

# The rest of Overlay, one case each. tests/mail-wiring.py fails when a test
# method is neither a case here nor listed there as standalone.
t_mutt_wizard_afterrepair_html_whitelist_exact() { mutt_wizard_case Overlay.test_afterrepair_html_whitelist_exact; }
t_mutt_wizard_core_cancel_does_not_block_other_account() { mutt_wizard_case Overlay.test_core_cancel_does_not_block_other_account; }
t_mutt_wizard_core_empty_password_archive() { mutt_wizard_case Overlay.test_core_empty_password_archive; }
t_mutt_wizard_core_google_grouping_generic_spaces_and_utf8_paths() { mutt_wizard_case Overlay.test_core_google_grouping_generic_spaces_and_utf8_paths; }
t_mutt_wizard_core_pending_other_account_leaveaside_and_resume() { mutt_wizard_case Overlay.test_core_pending_other_account_leaveaside_and_resume; }
t_mutt_wizard_core_policy_changed_restart_in_flow() { mutt_wizard_case Overlay.test_core_policy_changed_restart_in_flow; }
t_mutt_wizard_core_prevalidation_and_custom_tls_port() { mutt_wizard_case Overlay.test_core_prevalidation_and_custom_tls_port; }
t_mutt_wizard_core_stale_and_live_writer_identity() { mutt_wizard_case Overlay.test_core_stale_and_live_writer_identity; }
t_mutt_wizard_core_static_failure_categories() { mutt_wizard_case Overlay.test_core_static_failure_categories; }
t_mutt_wizard_core_wrong_existing_password_replaced_after_verify() { mutt_wizard_case Overlay.test_core_wrong_existing_password_replaced_after_verify; }
t_mutt_wizard_ctrl_c_committed_marker() { mutt_wizard_case Overlay.test_ctrl_c_committed_marker; }
t_mutt_wizard_ctrl_c_initial_record() { mutt_wizard_case Overlay.test_ctrl_c_initial_record; }
t_mutt_wizard_ctrl_c_initial_snapshot() { mutt_wizard_case Overlay.test_ctrl_c_initial_snapshot; }
t_mutt_wizard_ctrl_c_ready_publication() { mutt_wizard_case Overlay.test_ctrl_c_ready_publication; }
t_mutt_wizard_effective_suffix_smtp_refusal() { mutt_wizard_case Overlay.test_effective_suffix_smtp_refusal; }
t_mutt_wizard_first_inbox_selected_account_and_recovery_choices() { mutt_wizard_case Overlay.test_first_inbox_selected_account_and_recovery_choices; }
t_mutt_wizard_generated_configs_parse_clean_with_native_tools() { mutt_wizard_case Overlay.test_generated_configs_parse_clean_with_native_tools; }
t_mutt_wizard_google_normalization_is_endpoint_bound_and_exact_utf8() { mutt_wizard_case Overlay.test_google_normalization_is_endpoint_bound_and_exact_utf8; }
t_mutt_wizard_initial_snapshot_error() { mutt_wizard_case Overlay.test_initial_snapshot_error; }
t_mutt_wizard_lifecycle_cancel_and_no_credential_access() { mutt_wizard_case Overlay.test_lifecycle_cancel_and_no_credential_access; }
t_mutt_wizard_lifecycle_edit_account_after_error() { mutt_wizard_case Overlay.test_lifecycle_edit_account_after_error; }
t_mutt_wizard_lifecycle_edit_account_before_error() { mutt_wizard_case Overlay.test_lifecycle_edit_account_before_error; }
t_mutt_wizard_lifecycle_edit_failed_auth_unchanged() { mutt_wizard_case Overlay.test_lifecycle_edit_failed_auth_unchanged; }
t_mutt_wizard_lifecycle_edit_missing_pass_no_repair() { mutt_wizard_case Overlay.test_lifecycle_edit_missing_pass_no_repair; }
t_mutt_wizard_lifecycle_edit_msmtp_after_error() { mutt_wizard_case Overlay.test_lifecycle_edit_msmtp_after_error; }
t_mutt_wizard_lifecycle_edit_msmtp_before_error() { mutt_wizard_case Overlay.test_lifecycle_edit_msmtp_before_error; }
t_mutt_wizard_lifecycle_edit_msmtp_ctrl_c() { mutt_wizard_case Overlay.test_lifecycle_edit_msmtp_ctrl_c; }
t_mutt_wizard_lifecycle_edit_reader_after_error() { mutt_wizard_case Overlay.test_lifecycle_edit_reader_after_error; }
t_mutt_wizard_lifecycle_edit_reader_before_error() { mutt_wizard_case Overlay.test_lifecycle_edit_reader_before_error; }
t_mutt_wizard_lifecycle_edit_reader_ctrl_c() { mutt_wizard_case Overlay.test_lifecycle_edit_reader_ctrl_c; }
t_mutt_wizard_lifecycle_edit_sync_after_error() { mutt_wizard_case Overlay.test_lifecycle_edit_sync_after_error; }
t_mutt_wizard_lifecycle_edit_sync_before_error() { mutt_wizard_case Overlay.test_lifecycle_edit_sync_before_error; }
t_mutt_wizard_lifecycle_edit_sync_ctrl_c() { mutt_wizard_case Overlay.test_lifecycle_edit_sync_ctrl_c; }
t_mutt_wizard_lifecycle_email_metacharacters() { mutt_wizard_case Overlay.test_lifecycle_email_metacharacters; }
t_mutt_wizard_lifecycle_eof_account_comment() { mutt_wizard_case Overlay.test_lifecycle_eof_account_comment; }
t_mutt_wizard_lifecycle_eof_account_setting() { mutt_wizard_case Overlay.test_lifecycle_eof_account_setting; }
t_mutt_wizard_lifecycle_eof_msmtp_comment() { mutt_wizard_case Overlay.test_lifecycle_eof_msmtp_comment; }
t_mutt_wizard_lifecycle_eof_msmtp_setting() { mutt_wizard_case Overlay.test_lifecycle_eof_msmtp_setting; }
t_mutt_wizard_lifecycle_eof_reader_setting() { mutt_wizard_case Overlay.test_lifecycle_eof_reader_setting; }
t_mutt_wizard_lifecycle_eof_sync_comment() { mutt_wizard_case Overlay.test_lifecycle_eof_sync_comment; }
t_mutt_wizard_lifecycle_eof_sync_setting() { mutt_wizard_case Overlay.test_lifecycle_eof_sync_setting; }
t_mutt_wizard_lifecycle_foreign_reference_refused() { mutt_wizard_case Overlay.test_lifecycle_foreign_reference_refused; }
t_mutt_wizard_lifecycle_middle_preserves_other_default() { mutt_wizard_case Overlay.test_lifecycle_middle_preserves_other_default; }
t_mutt_wizard_lifecycle_peer_invalid_add() { mutt_wizard_case Overlay.test_lifecycle_peer_invalid_add; }
t_mutt_wizard_lifecycle_peer_invalid_default() { mutt_wizard_case Overlay.test_lifecycle_peer_invalid_default; }
t_mutt_wizard_lifecycle_peer_invalid_edit() { mutt_wizard_case Overlay.test_lifecycle_peer_invalid_edit; }
t_mutt_wizard_lifecycle_peer_invalid_remove() { mutt_wizard_case Overlay.test_lifecycle_peer_invalid_remove; }
t_mutt_wizard_lifecycle_remove_delete_after_error() { mutt_wizard_case Overlay.test_lifecycle_remove_delete_after_error; }
t_mutt_wizard_lifecycle_remove_delete_before_error() { mutt_wizard_case Overlay.test_lifecycle_remove_delete_before_error; }
t_mutt_wizard_lifecycle_remove_msmtp_after_error() { mutt_wizard_case Overlay.test_lifecycle_remove_msmtp_after_error; }
t_mutt_wizard_lifecycle_remove_msmtp_before_error() { mutt_wizard_case Overlay.test_lifecycle_remove_msmtp_before_error; }
t_mutt_wizard_lifecycle_remove_msmtp_ctrl_c() { mutt_wizard_case Overlay.test_lifecycle_remove_msmtp_ctrl_c; }
t_mutt_wizard_lifecycle_remove_reader_after_error() { mutt_wizard_case Overlay.test_lifecycle_remove_reader_after_error; }
t_mutt_wizard_lifecycle_remove_reader_before_error() { mutt_wizard_case Overlay.test_lifecycle_remove_reader_before_error; }
t_mutt_wizard_lifecycle_remove_reader_ctrl_c() { mutt_wizard_case Overlay.test_lifecycle_remove_reader_ctrl_c; }
t_mutt_wizard_lifecycle_remove_sync_after_error() { mutt_wizard_case Overlay.test_lifecycle_remove_sync_after_error; }
t_mutt_wizard_lifecycle_remove_sync_before_error() { mutt_wizard_case Overlay.test_lifecycle_remove_sync_before_error; }
t_mutt_wizard_lifecycle_remove_sync_ctrl_c() { mutt_wizard_case Overlay.test_lifecycle_remove_sync_ctrl_c; }
t_mutt_wizard_lifecycle_tenth_default_remove_aliases() { mutt_wizard_case Overlay.test_lifecycle_tenth_default_remove_aliases; }
t_mutt_wizard_lifecycle_unknown_unsafe_and_foreign_blocks() { mutt_wizard_case Overlay.test_lifecycle_unknown_unsafe_and_foreign_blocks; }
t_mutt_wizard_mail_add_answers_drive_a_first_download() { mutt_wizard_case Overlay.test_mail_add_answers_drive_a_first_download; }
t_mutt_wizard_multidigit_single_alias_reserves_original() { mutt_wizard_case Overlay.test_multidigit_single_alias_reserves_original; }
t_mutt_wizard_postcommit_failures_resume_next_account() { mutt_wizard_case Overlay.test_postcommit_failures_resume_next_account; }
t_mutt_wizard_selector_caret_j_bind_pager() { mutt_wizard_case Overlay.test_selector_caret_j_bind_pager; }
t_mutt_wizard_selector_caret_j_macro_index() { mutt_wizard_case Overlay.test_selector_caret_j_macro_index; }
t_mutt_wizard_selector_caret_j_macro_pager_index() { mutt_wizard_case Overlay.test_selector_caret_j_macro_pager_index; }
t_mutt_wizard_selector_caret_m_bind_pager() { mutt_wizard_case Overlay.test_selector_caret_m_bind_pager; }
t_mutt_wizard_selector_caret_m_macro_index() { mutt_wizard_case Overlay.test_selector_caret_m_macro_index; }
t_mutt_wizard_selector_caret_m_macro_pager_index() { mutt_wizard_case Overlay.test_selector_caret_m_macro_pager_index; }
t_mutt_wizard_selector_cr_bind_pager() { mutt_wizard_case Overlay.test_selector_cr_bind_pager; }
t_mutt_wizard_selector_cr_macro_index() { mutt_wizard_case Overlay.test_selector_cr_macro_index; }
t_mutt_wizard_selector_cr_macro_pager_index() { mutt_wizard_case Overlay.test_selector_cr_macro_pager_index; }
t_mutt_wizard_selector_generic_menu_fallback() { mutt_wizard_case Overlay.test_selector_generic_menu_fallback; }
t_mutt_wizard_selector_lower_enter_bind_pager() { mutt_wizard_case Overlay.test_selector_lower_enter_bind_pager; }
t_mutt_wizard_selector_lower_enter_macro_index() { mutt_wizard_case Overlay.test_selector_lower_enter_macro_index; }
t_mutt_wizard_selector_lower_enter_macro_pager_index() { mutt_wizard_case Overlay.test_selector_lower_enter_macro_pager_index; }
t_mutt_wizard_selector_mixed_bind_pager() { mutt_wizard_case Overlay.test_selector_mixed_bind_pager; }
t_mutt_wizard_selector_mixed_macro_index() { mutt_wizard_case Overlay.test_selector_mixed_macro_index; }
t_mutt_wizard_selector_mixed_macro_pager_index() { mutt_wizard_case Overlay.test_selector_mixed_macro_pager_index; }
t_mutt_wizard_selector_mixed_return_bind_pager() { mutt_wizard_case Overlay.test_selector_mixed_return_bind_pager; }
t_mutt_wizard_selector_mixed_return_macro_index() { mutt_wizard_case Overlay.test_selector_mixed_return_macro_index; }
t_mutt_wizard_selector_mixed_return_macro_pager_index() { mutt_wizard_case Overlay.test_selector_mixed_return_macro_pager_index; }
t_mutt_wizard_selector_nonenter_suffix_bind_pager() { mutt_wizard_case Overlay.test_selector_nonenter_suffix_bind_pager; }
t_mutt_wizard_selector_nonenter_suffix_macro_index() { mutt_wizard_case Overlay.test_selector_nonenter_suffix_macro_index; }
t_mutt_wizard_selector_nonenter_suffix_macro_pager_index() { mutt_wizard_case Overlay.test_selector_nonenter_suffix_macro_pager_index; }
t_mutt_wizard_selector_plain_ascii_other_menu() { mutt_wizard_case Overlay.test_selector_plain_ascii_other_menu; }
t_mutt_wizard_selector_return_bind_pager() { mutt_wizard_case Overlay.test_selector_return_bind_pager; }
t_mutt_wizard_selector_return_macro_index() { mutt_wizard_case Overlay.test_selector_return_macro_index; }
t_mutt_wizard_selector_return_macro_pager_index() { mutt_wizard_case Overlay.test_selector_return_macro_pager_index; }
t_mutt_wizard_selector_unsupported_keys_no_evaluation() { mutt_wizard_case Overlay.test_selector_unsupported_keys_no_evaluation; }
t_mutt_wizard_selector_upper_bind_pager() { mutt_wizard_case Overlay.test_selector_upper_bind_pager; }
t_mutt_wizard_selector_upper_cr_bind_pager() { mutt_wizard_case Overlay.test_selector_upper_cr_bind_pager; }
t_mutt_wizard_selector_upper_cr_macro_index() { mutt_wizard_case Overlay.test_selector_upper_cr_macro_index; }
t_mutt_wizard_selector_upper_cr_macro_pager_index() { mutt_wizard_case Overlay.test_selector_upper_cr_macro_pager_index; }
t_mutt_wizard_selector_upper_macro_index() { mutt_wizard_case Overlay.test_selector_upper_macro_index; }
t_mutt_wizard_selector_upper_macro_pager_index() { mutt_wizard_case Overlay.test_selector_upper_macro_pager_index; }
t_mutt_wizard_static_whitelist_no_evaluation() { mutt_wizard_case Overlay.test_static_whitelist_no_evaluation; }
t_mutt_wizard_sync_binds_reviewed_live_configuration() { mutt_wizard_case Overlay.test_sync_binds_reviewed_live_configuration; }
t_mutt_wizard_sync_refuses_legacy_secret_producer_before_execution() { mutt_wizard_case Overlay.test_sync_refuses_legacy_secret_producer_before_execution; }
t_mutt_wizard_terminal_paste_reader_restore_reject_and_cancel() { mutt_wizard_case Overlay.test_terminal_paste_reader_restore_reject_and_cancel; }
t_mutt_wizard_whitespace_bind_carriage_return() { mutt_wizard_case Overlay.test_whitespace_bind_carriage_return; }
t_mutt_wizard_whitespace_bind_formfeed() { mutt_wizard_case Overlay.test_whitespace_bind_formfeed; }
t_mutt_wizard_whitespace_bind_mixed() { mutt_wizard_case Overlay.test_whitespace_bind_mixed; }
t_mutt_wizard_whitespace_bind_space() { mutt_wizard_case Overlay.test_whitespace_bind_space; }
t_mutt_wizard_whitespace_bind_tab() { mutt_wizard_case Overlay.test_whitespace_bind_tab; }
t_mutt_wizard_whitespace_bind_vertical_tab() { mutt_wizard_case Overlay.test_whitespace_bind_vertical_tab; }
t_mutt_wizard_whitespace_macro_carriage_return() { mutt_wizard_case Overlay.test_whitespace_macro_carriage_return; }
t_mutt_wizard_whitespace_macro_formfeed() { mutt_wizard_case Overlay.test_whitespace_macro_formfeed; }
t_mutt_wizard_whitespace_macro_mixed() { mutt_wizard_case Overlay.test_whitespace_macro_mixed; }
t_mutt_wizard_whitespace_macro_space() { mutt_wizard_case Overlay.test_whitespace_macro_space; }
t_mutt_wizard_whitespace_macro_tab() { mutt_wizard_case Overlay.test_whitespace_macro_tab; }
t_mutt_wizard_whitespace_macro_vertical_tab() { mutt_wizard_case Overlay.test_whitespace_macro_vertical_tab; }
