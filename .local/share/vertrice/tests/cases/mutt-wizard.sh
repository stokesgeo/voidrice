# Vertrice's mutt-wizard (tests/mutt-wizard.py), one case per test. Stand-ins
# for passage, curl and mbsync; the Tls cases run real curl against a fake
# IMAP server on loopback; the Native cases run the real isync, msmtp,
# neomutt, passage and age where installed, and skip where not.
mutt_wizard_case() {
	command -v python3 >/dev/null 2>&1 || skip 'no python3'
	(
		unset PASSAGE_DIR PASSAGE_IDENTITIES_FILE VERTRICE_MAIL_PASSAGE SSL_CERT_FILE XDG_CONFIG_HOME XDG_DATA_HOME XDG_CACHE_HOME
		PYTHONDONTWRITEBYTECODE=1 python3 "$REPO/.local/share/vertrice/tests/mutt-wizard.py" -v "$1"
	) >"$T/mw-out" 2>&1 || fail "$(tail -n 40 "$T/mw-out")"
	! grep -q 'skipped' "$T/mw-out" || skip "$(sed -n 's/.*skipped //p' "$T/mw-out" | head -n 1)"
}
t_mutt_wizard_mw_add_writes_tls_configuration_and_the_password_only_to_passage() { mutt_wizard_case Mw.test_add_writes_tls_configuration_and_the_password_only_to_passage; }
t_mutt_wizard_mw_second_account_then_removing_the_first_leaves_the_second_whole() { mutt_wizard_case Mw.test_second_account_then_removing_the_first_leaves_the_second_whole; }
t_mutt_wizard_mw_refused_login_writes_no_configuration() { mutt_wizard_case Mw.test_refused_login_writes_no_configuration; }
t_mutt_wizard_mw_saved_password_is_used_without_asking() { mutt_wizard_case Mw.test_saved_password_is_used_without_asking; }
t_mutt_wizard_mw_no_passage_store_stops_before_asking() { mutt_wizard_case Mw.test_no_passage_store_stops_before_asking; }
t_mutt_wizard_mw_oauth_account_reads_its_token_from_pizauth() { mutt_wizard_case Mw.test_oauth_account_reads_its_token_from_pizauth; }
t_mutt_wizard_mw_no_port_gives_plain_imap() { mutt_wizard_case Mw.test_no_port_gives_plain_imap; }
t_mutt_wizard_mw_password_as_an_argument_is_not_taken() { mutt_wizard_case Mw.test_password_as_an_argument_is_not_taken; }
t_mutt_wizard_mw_bridge_certificate_is_trusted_and_pinned() { mutt_wizard_case Mw.test_bridge_certificate_is_trusted_and_pinned; }
t_mutt_wizard_mw_password_in_no_argument_or_environment() { mutt_wizard_case Mw.test_password_in_no_argument_or_environment; }
t_mutt_wizard_tls_trusted_certificate_right_password_adds_the_account() { mutt_wizard_case Tls.test_trusted_certificate_right_password_adds_the_account; }
t_mutt_wizard_tls_trusted_certificate_wrong_password_adds_nothing() { mutt_wizard_case Tls.test_trusted_certificate_wrong_password_adds_nothing; }
t_mutt_wizard_tls_untrusted_certificate_never_gets_the_password() { mutt_wizard_case Tls.test_untrusted_certificate_never_gets_the_password; }
t_mutt_wizard_tls_oauth_token_is_the_xoauth2_login() { mutt_wizard_case Tls.test_oauth_token_is_the_xoauth2_login; }
t_mutt_wizard_tls_isync_signs_in_with_the_token() { mutt_wizard_case Tls.test_isync_signs_in_with_the_token; }
t_mutt_wizard_native_isync_reads_the_generated_configuration() { mutt_wizard_case Native.test_isync_reads_the_generated_configuration; }
t_mutt_wizard_native_msmtp_reads_the_generated_configuration() { mutt_wizard_case Native.test_msmtp_reads_the_generated_configuration; }
t_mutt_wizard_native_msmtp_reads_an_oauth_account() { mutt_wizard_case Native.test_msmtp_reads_an_oauth_account; }
t_mutt_wizard_native_neomutt_reads_the_generated_configuration() { mutt_wizard_case Native.test_neomutt_reads_the_generated_configuration; }
t_mutt_wizard_native_passage_and_age_keep_the_password_the_generated_command_reads() { mutt_wizard_case Native.test_passage_and_age_keep_the_password_the_generated_command_reads; }
t_mutt_wizard_runtime_originals_and_patches_reproduce_the_pinned_runtime() { mutt_wizard_case Runtime.test_originals_and_patches_reproduce_the_pinned_runtime; }
t_mutt_wizard_runtime_scripts_parse() { mutt_wizard_case Runtime.test_scripts_parse; }
t_mutt_wizard_runtime_sync_runs_every_channel_or_the_named_one_without_a_terminal() { mutt_wizard_case Runtime.test_sync_runs_every_channel_or_the_named_one_without_a_terminal; }
t_mutt_wizard_runtime_sync_failure_is_reported() { mutt_wizard_case Runtime.test_sync_failure_is_reported; }
t_mutt_wizard_runtime_openfile_opens_a_copy() { mutt_wizard_case Runtime.test_openfile_opens_a_copy; }
