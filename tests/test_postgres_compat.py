import unittest

from learnguard.db import _postgres_url, _PostgresConnection


class PostgresCompatibilityTests(unittest.TestCase):
    def test_postgres_url_detection(self):
        self.assertTrue(_postgres_url("postgresql+psycopg://user:pass@host/db"))
        self.assertTrue(_postgres_url("postgresql://user:pass@host/db"))
        self.assertFalse(_postgres_url("learnguard.db"))

    def test_qmark_bind_translation_and_literals(self):
        sql, params = _PostgresConnection._sql_and_params(
            "SELECT '?' AS literal, value FROM t WHERE id=? AND tag='what?'", ("id-1",)
        )
        self.assertIn("id=:p0", sql)
        self.assertIn("'?' AS literal", sql)
        self.assertIn("'what?'", sql)
        self.assertEqual(params, {"p0": "id-1"})

    def test_qmark_translation_skips_identifiers_and_comments(self):
        sql, params = _PostgresConnection._sql_and_params(
            'SELECT "?" FROM t -- ? is a comment\nWHERE id=? /* ? */', ("id-1",)
        )
        self.assertIn('"?"', sql)
        self.assertIn("-- ? is a comment", sql)
        self.assertIn("/* ? */", sql)
        self.assertIn("id=:p0", sql)
        self.assertEqual(params, {"p0": "id-1"})

    def test_prediction_json_filters_translate_to_postgres(self):
        sql, _ = _PostgresConnection._sql_and_params(
            "SELECT prediction_id FROM risk_predictions r "
            "WHERE json_extract(r.payload_json, '$.predicted_label')=1 "
            "AND json_extract(r.payload_json, '$.student_key.id_student') LIKE ? "
            "ORDER BY json_extract(r.payload_json, '$.risk_score') DESC",
            ("%123%",),
        )
        self.assertNotIn("json_extract", sql)
        self.assertIn("(r.payload_json::jsonb #>> '{predicted_label}')::integer=1", sql)
        self.assertIn("r.payload_json::jsonb #>> '{student_key,id_student}'", sql)
        self.assertIn("(r.payload_json::jsonb #>> '{risk_score}')::double precision DESC", sql)

    def test_ignored_insert_and_boolean_aggregate_translate(self):
        sql, params = _PostgresConnection._sql_and_params(
            "INSERT OR IGNORE INTO model_versions VALUES (?, ?)", ("model-v1", "{}")
        )
        self.assertTrue(sql.endswith("ON CONFLICT DO NOTHING"))
        self.assertEqual(params, {"p0": "model-v1", "p1": "{}"})
        sql, _ = _PostgresConnection._sql_and_params(
            "INSERT INTO advisor_briefs VALUES (?, ?)", ("brief-1", "prediction-1")
        )
        self.assertNotIn("ON CONFLICT", sql)
        sql, _ = _PostgresConnection._sql_and_params(
            "SELECT MAX(is_demo) FROM risk_predictions", ()
        )
        self.assertEqual(sql, "SELECT MAX(is_demo) FROM risk_predictions")


if __name__ == "__main__":
    unittest.main()
