"""Safety checks for the Kubernetes files. They run without a cluster, only reading the YAML.

Why test config files? A Job with no memory limit, running as root, or with a pasted API key is
the kind of mistake that is easy to make and expensive later.
"""
from pathlib import Path

import pytest

yaml = pytest.importorskip("yaml")

ROOT = Path(__file__).resolve().parents[2]
K8S_FILES = sorted((ROOT / "k8s").glob("*.yaml"))


def pod_spec(doc):
    """Find the pod description inside a Job or a CronJob."""
    if doc["kind"] == "CronJob":
        return doc["spec"]["jobTemplate"]["spec"]["template"]["spec"]
    return doc["spec"]["template"]["spec"]


def job_spec(doc):
    return doc["spec"]["jobTemplate"]["spec"] if doc["kind"] == "CronJob" else doc["spec"]


def load_all():
    docs = []
    for path in K8S_FILES:
        for doc in yaml.safe_load_all(path.read_text()):
            if doc:
                docs.append((path.name, doc))
    return docs


def test_there_are_manifests_to_check():
    assert len(K8S_FILES) >= 3


@pytest.mark.parametrize("name,doc", load_all(), ids=lambda v: v if isinstance(v, str) else v["metadata"]["name"])
def test_job_is_safe_and_bounded(name, doc):
    assert doc["kind"] in ("Job", "CronJob"), f"{name}: unexpected kind {doc['kind']}"
    job, pod = job_spec(doc), pod_spec(doc)

    assert job["backoffLimit"] == 0, "a failed quality gate is a result, it must not be retried"
    assert job["activeDeadlineSeconds"] > 0, "every Job needs a time limit"
    assert pod["restartPolicy"] == "Never"
    assert pod["securityContext"]["runAsNonRoot"] is True

    for container in pod["containers"]:
        assert ":latest" not in container["image"], "pin an image tag, never :latest"
        assert container["resources"]["limits"]["memory"], "set a memory limit"
        assert container["resources"]["limits"]["cpu"], "set a CPU limit"
        assert container["resources"]["requests"]["memory"], "set a memory request"
        sec = container["securityContext"]
        assert sec["allowPrivilegeEscalation"] is False
        assert sec["readOnlyRootFilesystem"] is True
        assert sec["capabilities"]["drop"] == ["ALL"]


@pytest.mark.parametrize("name,doc", load_all(), ids=lambda v: v if isinstance(v, str) else v["metadata"]["name"])
def test_secrets_come_from_a_secret_never_from_the_file(name, doc):
    for container in pod_spec(doc)["containers"]:
        for env in container.get("env", []):
            assert "value" not in env, f"{name}: env {env['name']} has a literal value"
            assert "secretKeyRef" in env["valueFrom"]


def test_the_cronjob_never_runs_two_at_once():
    cron = [doc for _, doc in load_all() if doc["kind"] == "CronJob"]
    assert cron, "expected one CronJob"
    assert all(doc["spec"]["concurrencyPolicy"] == "Forbid" for doc in cron)


def test_the_files_in_the_repo_contain_no_api_key():
    for path in list(K8S_FILES) + list((ROOT / "helm").rglob("*")):
        if path.is_file():
            text = path.read_text()
            assert "AIza" not in text, f"{path} looks like it contains a Google API key"


def test_helm_chart_files_are_valid_yaml():
    chart = yaml.safe_load((ROOT / "helm/rag-eval/Chart.yaml").read_text())
    values = yaml.safe_load((ROOT / "helm/rag-eval/values.yaml").read_text())
    assert chart["name"] == "rag-eval" and chart["apiVersion"] == "v2"
    assert values["embedder"] in ("hash", "gemini")
    assert values["schedule"] == "", "the default should be a one-off Job, not a CronJob"
    assert values["retrievalOnly"] is True, "the default run must be the cheap offline one"


def test_docker_image_does_not_run_as_root_and_ignores_secrets():
    dockerfile = (ROOT / "Dockerfile.evals").read_text()
    assert "USER 10001" in dockerfile
    assert "ENTRYPOINT" in dockerfile
    ignored = (ROOT / ".dockerignore").read_text().splitlines()
    assert ".env" in ignored, ".env must never be copied into an image"
    assert ".rag_cache" in ignored
