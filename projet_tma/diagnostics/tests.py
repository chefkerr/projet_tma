from django.test import TestCase

from .views_api import _contexte_est_insuffisant, _retirer_statut_contexte


class GroundingVerdictTests(TestCase):
    def test_insufficient_context_is_detected_only_from_exact_first_line(self):
        self.assertTrue(_contexte_est_insuffisant(
            "STATUT: CONTEXTE_INSUFFISANT\n## Diagnostic\nContexte insuffisant"
        ))
        self.assertFalse(_contexte_est_insuffisant(
            "## Diagnostic\nSTATUT: CONTEXTE_INSUFFISANT"
        ))

    def test_confirmed_context_marker_is_not_returned_to_client(self):
        diagnostic = "STATUT: CONTEXTE_CONFIRME\n\n## Diagnostic\nCause confirmée."
        self.assertEqual(
            _retirer_statut_contexte(diagnostic),
            "## Diagnostic\nCause confirmée.",
        )
