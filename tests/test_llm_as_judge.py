import json
import tempfile
import unittest
from pathlib import Path
from typing import ClassVar
from unittest.mock import Mock

from scripts.llm_as_judge import (
    build_judge_prompt,
    create_judge_provider,
    evaluate_case,
    evaluate_cases,
    load_cases,
    parse_judgment,
    write_human_review_template,
    write_results,
)


class LlmAsJudgeTests(unittest.TestCase):
    approvals: ClassVar[dict[str, str]] = {
        "LEARNGUARD_LLM_PROVIDER_APPROVED": "true",
        "LEARNGUARD_LLM_DATA_SHARING_APPROVED": "true",
        "LEARNGUARD_LLM_GUIDELINES_APPROVED_VERSION": "local-provisional-v1",
    }

    case: ClassVar[dict] = {
        "case_id": "synthetic-001",
        "generator_model": "qwen2.5:3b",
        "context": {
            "risk_score": 0.7,
            "cutoff_day": 27,
            "evidence": [{"feature": "vle_total_clicks", "observed_value": 12}],
        },
        "answer": {"summary": "Risk score is 0.7", "observations": ["12 clicks"]},
    }

    def test_load_cases_rejects_identity_fields(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "cases.jsonl"
            case = {**self.case, "context": {**self.case["context"], "student_id": "123"}}
            path.write_text(json.dumps(case), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "identity data"):
                load_cases(path)

    def test_load_cases_rejects_contact_details_in_text(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "cases.jsonl"
            case = {**self.case, "answer": "Contact student@example.test or +1 202 555 0100"}
            path.write_text(json.dumps(case), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "identity data"):
                load_cases(path)

    def test_load_cases_rejects_duplicate_case_ids(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "cases.jsonl"
            path.write_text(
                "\n".join(json.dumps(self.case) for _ in range(2)),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "duplicate case_id"):
                load_cases(path)

    def test_prompt_supplies_context_and_answer_as_data(self):
        prompt = build_judge_prompt(self.case)
        self.assertIn('"generator_model": "qwen2.5:3b"', prompt)
        self.assertIn('"risk_score": 0.7', prompt)
        self.assertIn('"summary": "Risk score is 0.7"', prompt)

    @unittest.mock.patch("scripts.llm_as_judge.requests.post")
    @unittest.mock.patch.dict(
        "os.environ",
        {
            **approvals,
            "LEARNGUARD_LLM_PROVIDER": "opensource",
            "LEARNGUARD_JUDGE_GPT_API_KEY": "judge-gpt-key",
            "LEARNGUARD_JUDGE_GPT_MODEL": "gpt-strong",
        },
        clear=True,
    )
    def test_gpt_judge_is_independent_of_application_provider(self, post):
        response = Mock()
        response.json.return_value = {
            "choices": [{"message": {"content": '{"faithfulness_score": 99}'}}]
        }
        post.return_value = response
        provider, model = create_judge_provider("gpt")
        self.assertEqual(model, "gpt-strong")
        self.assertEqual(provider("system", "user"), '{"faithfulness_score": 99}')
        self.assertEqual(
            post.call_args.args[0],
            "https://api.openai.com/v1/chat/completions",
        )
        self.assertEqual(
            post.call_args.kwargs["headers"]["Authorization"],
            "Bearer judge-gpt-key",
        )

    @unittest.mock.patch("scripts.llm_as_judge.requests.post")
    @unittest.mock.patch.dict(
        "os.environ",
        {
            **approvals,
            "LEARNGUARD_JUDGE_CLAUDE_API_KEY": "judge-claude-key",
            "LEARNGUARD_JUDGE_CLAUDE_MODEL": "claude-strong",
        },
        clear=True,
    )
    def test_claude_judge_uses_anthropic_messages_api(self, post):
        response = Mock()
        response.json.return_value = {
            "content": [{"type": "text", "text": '{"faithfulness_score": 98}'}]
        }
        post.return_value = response
        provider, model = create_judge_provider("claude")
        self.assertEqual(model, "claude-strong")
        self.assertEqual(provider("system", "user"), '{"faithfulness_score": 98}')
        self.assertEqual(post.call_args.kwargs["headers"]["x-api-key"], "judge-claude-key")

    @unittest.mock.patch("scripts.llm_as_judge.requests.post")
    @unittest.mock.patch.dict(
        "os.environ",
        {
            **approvals,
            "LEARNGUARD_JUDGE_GEMINI_API_KEY": "judge-gemini-key",
            "LEARNGUARD_JUDGE_GEMINI_MODEL": "gemini-4-hydrogen",
        },
        clear=True,
    )
    def test_gemini_judge_uses_generate_content_api(self, post):
        response = Mock()
        response.json.return_value = {
            "candidates": [
                {"content": {"parts": [{"text": '{"faithfulness_score": 98}'}]}}
            ]
        }
        post.return_value = response
        provider, model = create_judge_provider("gemini")
        self.assertEqual(model, "gemini-4-hydrogen")
        self.assertEqual(provider("system", "user"), '{"faithfulness_score": 98}')
        self.assertEqual(
            post.call_args.args[0],
            "https://generativelanguage.googleapis.com/v1beta/models/"
            "gemini-4-hydrogen:generateContent",
        )
        self.assertEqual(post.call_args.kwargs["headers"]["x-goog-api-key"], "judge-gemini-key")
        self.assertEqual(
            post.call_args.kwargs["json"]["generationConfig"]["responseMimeType"],
            "application/json",
        )

    @unittest.mock.patch("scripts.llm_as_judge.requests.post")
    @unittest.mock.patch.dict(
        "os.environ",
        {
            **approvals,
            "LEARNGUARD_JUDGE_DEEPSEEK_API_KEY": "judge-deepseek-key",
            "LEARNGUARD_JUDGE_DEEPSEEK_MODEL": "deepseek-strong",
        },
        clear=True,
    )
    def test_deepseek_judge_uses_its_own_openai_compatible_endpoint(self, post):
        response = Mock()
        response.json.return_value = {
            "choices": [{"message": {"content": '{"faithfulness_score": 97}'}}]
        }
        post.return_value = response
        provider, model = create_judge_provider("deepseek")
        self.assertEqual(model, "deepseek-strong")
        self.assertEqual(provider("system", "user"), '{"faithfulness_score": 97}')
        self.assertEqual(
            post.call_args.args[0],
            "https://api.deepseek.com/chat/completions",
        )
        self.assertEqual(
            post.call_args.kwargs["headers"]["Authorization"],
            "Bearer judge-deepseek-key",
        )

    @unittest.mock.patch.dict("os.environ", {}, clear=True)
    def test_judge_provider_requires_separate_approval(self):
        with self.assertRaisesRegex(RuntimeError, "approval is incomplete"):
            create_judge_provider("gpt")

    def test_parse_judgment_requires_exact_schema_and_ranges(self):
        valid = {
            "faithfulness_score": 95,
            "hallucination_risk_score": 5,
            "unsupported_claims": 0,
            "critical_failure": False,
        }
        self.assertEqual(parse_judgment(json.dumps(valid)), valid)
        with self.assertRaisesRegex(ValueError, "required schema"):
            parse_judgment(json.dumps({**valid, "extra": "value"}))
        with self.assertRaisesRegex(ValueError, "integer from 0 to 100"):
            parse_judgment(json.dumps({**valid, "faithfulness_score": 101}))
        with self.assertRaisesRegex(TypeError, "must be text"):
            parse_judgment(None)

    def test_evaluate_case_applies_threshold_and_critical_failure(self):
        provider = Mock(
            return_value=json.dumps(
                {
                    "faithfulness_score": 90,
                    "hallucination_risk_score": 10,
                    "unsupported_claims": 0,
                    "critical_failure": False,
                }
            )
        )
        result = evaluate_case(self.case, provider, "test", "judge-v1", 90)
        self.assertTrue(result["passed"])
        self.assertEqual(result["judge_model"], "judge-v1")
        self.assertEqual(result["judge_prompt_version"], "llm-as-judge-v1")

        provider.return_value = json.dumps(
            {
                "faithfulness_score": 95,
                "hallucination_risk_score": 5,
                "unsupported_claims": 1,
                "critical_failure": False,
            }
        )
        self.assertFalse(evaluate_case(self.case, provider, "test", "judge-v1", 90)["passed"])

        provider.return_value = json.dumps(
            {
                "faithfulness_score": 90,
                "hallucination_risk_score": 11,
                "unsupported_claims": 1,
                "critical_failure": False,
            }
        )
        self.assertFalse(evaluate_case(self.case, provider, "test", "judge-v1", 90)["passed"])

        provider.return_value = json.dumps(
            {
                "faithfulness_score": 100,
                "hallucination_risk_score": 0,
                "unsupported_claims": 0,
                "critical_failure": True,
            }
        )
        self.assertFalse(evaluate_case(self.case, provider, "test", "judge-v1", 90)["passed"])

    def test_multi_judge_results_include_fail_closed_consensus(self):
        passing = json.dumps(
            {
                "faithfulness_score": 98,
                "hallucination_risk_score": 2,
                "unsupported_claims": 0,
                "critical_failure": False,
            }
        )
        failing = json.dumps(
            {
                "faithfulness_score": 98,
                "hallucination_risk_score": 2,
                "unsupported_claims": 1,
                "critical_failure": False,
            }
        )
        results = evaluate_cases(
            [self.case],
            [
                ("gpt", "gpt-6.2-astra", Mock(return_value=passing)),
                ("gemini", "gemini-4-hydrogen", Mock(return_value=failing)),
            ],
            90,
        )
        self.assertEqual(len(results), 2)
        self.assertEqual([result["generator_model"] for result in results], ["qwen2.5:3b"] * 2)
        self.assertEqual([result["passed"] for result in results], [True, False])
        self.assertEqual([result["consensus_pass"] for result in results], [False, False])

    def test_csv_outputs_only_scores_and_human_review_fields(self):
        result = {
            "case_id": "synthetic-001",
            "generator_model": "qwen2.5:3b",
            "faithfulness_score": 95,
            "hallucination_risk_score": 5,
            "unsupported_claims": 0,
            "critical_failure": False,
            "passed": True,
            "judge_provider": "test",
            "judge_model": "judge-v1",
            "consensus_pass": True,
        }
        with tempfile.TemporaryDirectory() as directory:
            results_path = Path(directory) / "scores.csv"
            human_path = Path(directory) / "human.csv"
            write_results(results_path, [result])
            write_human_review_template(human_path, [self.case])
            results_csv = results_path.read_text(encoding="utf-8-sig")
            human_csv = human_path.read_text(encoding="utf-8-sig")
            self.assertEqual(results_csv.splitlines()[0].split(","), [
                "case_id",
                "generator_model",
                "faithfulness_score",
                "hallucination_risk_score",
                "unsupported_claims",
                "critical_failure",
                "passed",
                "judge_provider",
                "judge_model",
                "judge_prompt_version",
                "consensus_pass",
            ])
            self.assertEqual(human_csv.splitlines()[0], "case_id,expert_decision,expert_notes")
            self.assertNotIn("Risk score is 0.7", results_csv)
            self.assertNotIn("Risk score is 0.7", human_csv)
            with self.assertRaises(FileExistsError):
                write_results(results_path, [result])


if __name__ == "__main__":
    unittest.main()
