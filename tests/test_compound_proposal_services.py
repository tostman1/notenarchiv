from types import SimpleNamespace
from uuid import uuid4

from apps.archive import compound_proposal_services as services
from apps.archive.recognition import RuleSet
from tests.test_compound_recognition import word


def test_document_grouping_never_bridges_missing_or_selected_analysis(monkeypatch):
    work = uuid4()
    rules = RuleSet("rules", works={"march": [work]})
    file = SimpleNamespace(
        kind="BASE", source_version_id=uuid4(), sha256="a" * 64, source_version=SimpleNamespace(page_info=[{}] * 6)
    )

    def row(page, words, *, box=None, runtime="runtime"):
        return SimpleNamespace(
            page=page,
            evidence={
                "page": page,
                "words": words,
                "rules": rules.version,
                "sha256": file.sha256,
                "display_box": box or [0, 0, 1, 1],
                "orientation": 0,
                "runtime": runtime,
                "profile": {"version": "synthetic"},
            },
        )

    rows = [
        row(5, [word("March", 1)], runtime="invalid-newer"),
        row(5, [], runtime="runtime"),
        row(4, [], runtime="other"),
        row(2, [], box=[0, 0, 0.5, 1]),
        row(1, []),
        row(0, [word("March", 1)]),
    ]
    rows[0].evidence["words"][0]["box"] = [0, 0, 10**400, 10]
    legacy = row(3, [{"text": "March", "box": [0, 0, 10, 10]}])
    rows.insert(1, legacy)
    mismatched_page = row(3, [word("March", 1)])
    mismatched_page.evidence["page"] = 0
    rows.insert(1, mismatched_page)
    stale_rules = row(2, [word("March", 1)])
    stale_rules.evidence["rules"] = "old-rules"
    wrong_hash = row(3, [word("March", 1)])
    wrong_hash.evidence["sha256"] = "b" * 64
    wrong_profile = row(4, [word("March", 1)])
    wrong_profile.evidence["profile"] = {"version": "other"}
    # These valid-shaped rows must neither bridge gaps nor replace a newer page.
    rows.extend([stale_rules, wrong_hash, wrong_profile, row(5, [word("March", 1)])])

    class Query:
        def filter(self, **kwargs):
            assert kwargs == {"source_version_id": file.source_version_id}
            return self

        def order_by(self, *args):
            return self

        def __getitem__(self, item):
            assert item == slice(None, 500)
            return self

        def iterator(self, *, chunk_size):
            assert chunk_size == 1
            return iter(rows)

    monkeypatch.setattr(services.m.OcrPageEvidence.objects, "using", lambda using: Query())
    monkeypatch.setattr(services, "build_rule_set", lambda using: rules)
    groups = services.document_groups(file)
    assert [group.pages for group in groups] == [(0, 1), (5,)]
    assert groups[0].work_id == work
    assert groups[1].work_id is None
    assert all(group.uncertain for group in groups)
    assert "continuation_without_heading" in groups[0].reasons


def test_derivative_never_gets_automatic_source_groups():
    assert services.document_groups(SimpleNamespace(kind="DERIVED")) == []


def test_document_evidence_budget_stops_stream_without_unbounded_materialization(monkeypatch):
    file = SimpleNamespace(kind="BASE", source_version_id=uuid4())
    consumed = []

    class Query:
        def filter(self, **kwargs):
            return self

        def order_by(self, *args):
            return self

        def __getitem__(self, item):
            return self

        def iterator(self, *, chunk_size):
            assert chunk_size == 1
            for page in range(20):
                consumed.append(page)
                yield SimpleNamespace(evidence={"excerpt": "x" * (1024 * 1024)})

    monkeypatch.setattr(services.m.OcrPageEvidence.objects, "using", lambda using: Query())
    monkeypatch.setattr(services, "build_rule_set", lambda using: RuleSet("rules"))
    assert services.document_groups(file) == []
    assert len(consumed) == 8
