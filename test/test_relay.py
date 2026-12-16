"""python test/test_relay.py  (with src/requirements.txt installed)"""
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "DugLakefsEventListeners"))
os.environ.setdefault("AIRFLOW_USER", "user")
os.environ.setdefault("AIRFLOW_PASSWORD", "password")
import main  # noqa: E402

# what lakeFS POSTs for a post-merge on main
EVENT = {"event_type": "post-merge", "repository_id": "heal-cdes",
         "branch_id": "main", "source_ref": "abc123", "commit_id": "abc123"}


def response(status, body=None):
    r = mock.Mock(status_code=status)
    r.json.return_value = body or {}
    r.raise_for_status.side_effect = (
        main.requests.HTTPError(str(status)) if status >= 400 else None)
    return r


class RelayTest(unittest.TestCase):

    @mock.patch("main.time.sleep")
    @mock.patch("main.requests.post")
    def test_relay_triggers_dag_without_override_keys(self, post, _sleep):
        # token call 500s once (stale api-server DB connection), then works
        post.side_effect = [response(500),
                            response(201, {"access_token": "tok"}),
                            response(200)]

        out = main.app.test_client().post(
            "/relay?dag_id=annotate_and_index", json=EVENT)

        self.assertEqual(out.get_json(), {"status": "OK"})
        url, kwargs = post.call_args.args[0], post.call_args.kwargs
        self.assertTrue(url.endswith("dags/annotate_and_index/dagRuns"))
        self.assertEqual(kwargs["headers"]["Authorization"], "Bearer tok")
        conf = kwargs["json"]["conf"]
        # roger reads these two as a manual input override
        self.assertNotIn("repository_id", conf)
        self.assertNotIn("branch_name", conf)
        self.assertEqual(conf["lakefs_repository_id"], "heal-cdes")
        self.assertEqual(conf["lakefs_branch_id"], "main")
        self.assertEqual(conf["commit_id"], "abc123")


if __name__ == "__main__":
    unittest.main()
