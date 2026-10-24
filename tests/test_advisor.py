import json
import unittest
from typing import ClassVar
from unittest.mock import Mock, patch

from learnguard.advisor import (
    UNCERTAINTY,
    configured_provider,
    context_from_prediction,
    generate_brief,
    observation_for,
    summary_for,
    validate_candidate,
)


class AdvisorTests(unittest.TestCase):
    prediction: ClassVar[dict] = {
        "prediction_id": "p1",
        "status": "READY",
        "risk_score": 0.7,
        "cutoff_day": 27,
        "model_version": "m1",
        "limitations": ["Limited data"],
        "risk_factors": [
            {
                "evidence_id": "ev1",
                "feature": "vle_clicks_days_0_27",
                "observed_value": 12,
                "shap_value": 0.2,
            }
        ],
    }

    def test_fallback_on_invalid_output_and_timeout(self):
        for provider in [
            lambda _: {"summary": "Invented"},
            lambda _: (_ for _ in ()).throw(TimeoutError()),
        ]:
            brief = generate_brief(self.prediction, provider)
            self.assertEqual(brief.status, "BRIEF_FALLBACK")
            self.assertTrue(brief.requires_human_review)
            self.assertEqual(brief.observations[0]["evidence_refs"], ["ev1"])

    def test_reject_unknown_reference_and_score_change(self):
        context = context_from_prediction(self.prediction)
        candidate = {
            "summary": "Cần xem xét.",
            "observations": [{"text": "LMS activity", "evidence_refs": ["fake"]}],
            "uncertainties": ["Need confirmation"],
            "suggested_support_options": [],
        }
        with self.assertRaises(ValueError):
            validate_candidate(candidate, context)
        candidate["summary"] = summary_for(context)
        candidate["observations"][0] = {
            "text": observation_for(context["evidence"][0]),
            "evidence_refs": ["ev1"],
        }
        candidate["uncertainties"] = [UNCERTAINTY]
        candidate["risk_score"] = 0.1
        with self.assertRaises(ValueError):
            validate_candidate(candidate, context)

    @patch.dict(
        "os.environ",
        {
            "LEARNGUARD_LLM_PROVIDER": "openai",
            "LEARNGUARD_OPENAI_API_KEY": "unit-test-key",
            "LEARNGUARD_OPENAI_MODEL": "unit-test-model",
        },
    )
    @patch("learnguard.advisor.requests.post")
    def test_openai_adapter_uses_structured_output_and_validator(self, post):
        context = context_from_prediction(self.prediction)
        candidate = {
            "summary": summary_for(context),
            "observations": [
                {"text": observation_for(context["evidence"][0]), "evidence_refs": ["ev1"]}
            ],
            "uncertainties": [UNCERTAINTY],
            "suggested_support_options": [],
        }
        response = Mock()
        response.json.return_value = {
            "status": "completed",
            "output": [{"content": [{"type": "output_text", "text": json.dumps(candidate)}]}],
        }
        post.return_value = response
        brief = generate_brief(self.prediction, configured_provider())
        self.assertEqual(brief.status, "BRIEF_VALIDATED")
        request_body = post.call_args.kwargs["json"]
        self.assertFalse(request_body["store"])
        self.assertEqual(request_body["text"]["format"]["type"], "json_schema")


if __name__ == "__main__":
    unittest.main()
