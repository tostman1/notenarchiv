from types import SimpleNamespace
from uuid import uuid4

from apps.archive import compound_proposal_services as services
from apps.archive import raster_review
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

    monkeypatch.setattr(raster_review.m.OcrPageEvidence.objects, "using", lambda using: Query())
    monkeypatch.setattr(raster_review, "build_rule_set", lambda using: rules)
    groups = services.document_groups(file)
    assert [group.pages for group in groups] == [(0, 1), (5,)]
    assert groups[0].work_id == work
    assert groups[1].work_id is None
    assert all(group.uncertain for group in groups)
    assert "continuation_without_heading" in groups[0].reasons


def test_derivative_never_gets_automatic_source_groups():
    assert services.document_groups(SimpleNamespace(kind="DERIVED")) == []


def test_invalid_newest_instrument_row_cannot_select_runtime(monkeypatch):
    work = uuid4()
    rules = RuleSet("rules", works={"march": [work]})
    file = SimpleNamespace(
        kind="BASE", source_version_id=uuid4(), sha256="a" * 64, source_version=SimpleNamespace(page_info=[{}])
    )
    data = {
        "page": 0,
        "words": [word("March", 1)],
        "rules": rules.version,
        "sha256": file.sha256,
        "display_box": [0, 0, 1, 1],
        "orientation": 0,
        "runtime": "older-valid",
        "profile": {"version": "synthetic"},
    }
    rows = [
        SimpleNamespace(page=0, evidence={**data, "runtime": "invalid-newest", "text_layer": "x" * 16385}),
        SimpleNamespace(page=0, evidence=data),
    ]
    monkeypatch.setattr(raster_review.m.OcrPageEvidence.objects, "using", lambda using: _part_query(rows))
    monkeypatch.setattr(raster_review, "build_rule_set", lambda using: rules)
    groups = services.document_groups(file)
    assert len(groups) == 1
    assert groups[0].work_id == work


def _part_rules():
    work, trombone, part2, part3 = uuid4(), uuid4(), uuid4(), uuid4()
    rules = RuleSet(
        "part-rules",
        works={"march": [work]},
        variants=[{"id": trombone, "name_key": "trombone", "pitch_key": None}],
        parts_by_instrument={
            trombone: [
                {"id": part2, "code": "2", "code_key": "2"},
                {"id": part3, "code": "3", "code_key": "3"},
            ]
        },
        part_instrument={part2: trombone, part3: trombone},
    )
    return rules, work, trombone, part2, part3


def _part_query(rows):
    class Query:
        def filter(self, **kwargs):
            return self

        def order_by(self, *args):
            return self

        def __getitem__(self, item):
            return self

        def iterator(self, *, chunk_size):
            assert chunk_size == 1
            return iter(rows)

    return Query()


def test_missing_db_page_breaks_same_work_different_part_runs(monkeypatch):
    """AR-19: the same work with different explicit parts forms new normal
    groups; a missing analysed page (page 8) is a gap that independently breaks
    the run, yielding four work groups instead of bridging across the hole."""
    rules, work, _trombone, _p2, _p3 = _part_rules()
    file = SimpleNamespace(
        kind="BASE", source_version_id=uuid4(), sha256="a" * 64, source_version=SimpleNamespace(page_info=[{}] * 11)
    )

    def row(page, label):
        # ``label`` is the part label on a heading page or ``None`` for a silent
        # page (no words, no heading).
        words = [word("March", 1), word(label, 2)] if label else []
        return SimpleNamespace(
            page=page,
            evidence={
                "page": page,
                "words": words,
                "rules": rules.version,
                "sha256": file.sha256,
                "display_box": [0, 0, 1, 1],
                "orientation": 0,
                "runtime": "runtime",
                "profile": {"version": "synthetic"},
            },
        )

    # Page 8 has no evidence row at all: a gap, not a blank classification.
    rows = [
        row(0, "Trombone 2"),
        row(1, None),
        row(2, None),
        row(3, "Trombone 3"),
        row(4, None),
        row(5, "Trombone 2"),
        row(6, None),
        row(7, None),
        row(9, "Trombone 3"),
        row(10, None),
    ]
    monkeypatch.setattr(raster_review.m.OcrPageEvidence.objects, "using", lambda using: _part_query(rows))
    monkeypatch.setattr(raster_review, "build_rule_set", lambda using: rules)
    groups = services.document_groups(file)
    assert [group.pages for group in groups] == [(0, 1, 2), (3, 4), (5, 6, 7), (9, 10)]
    assert all(group.work_id == work for group in groups)
    assert all(group.uncertain for group in groups)
    # A different explicit part for the same work is a new normal group, never a
    # merged identity or a conflict.
    assert all(group.conflict is False for group in groups)


def test_cover_hint_propagates_to_following_work_heading_without_explicit_context(monkeypatch):
    """AR-25/SC-06: a leading instrument without a work heading is a cover-level
    hint; a following work heading without an explicit instrument context
    attaches and the group keeps the cover-hint provenance (never a cover class)."""
    rules, work, _trombone, _p2, _p3 = _part_rules()
    file = SimpleNamespace(
        kind="BASE", source_version_id=uuid4(), sha256="a" * 64, source_version=SimpleNamespace(page_info=[{}] * 2)
    )

    def row(page, words):
        return SimpleNamespace(
            page=page,
            evidence={
                "page": page,
                "words": words,
                "rules": rules.version,
                "sha256": file.sha256,
                "display_box": [0, 0, 1, 1],
                "orientation": 0,
                "runtime": "runtime",
                "profile": {"version": "synthetic"},
            },
        )

    # Page 0: an instrument but no work heading -> cover hint. Page 1: the work
    # heading but no explicit instrument context.
    rows = [row(0, [word("Trombone 2", 1)]), row(1, [word("March", 1)])]
    monkeypatch.setattr(raster_review.m.OcrPageEvidence.objects, "using", lambda using: _part_query(rows))
    monkeypatch.setattr(raster_review, "build_rule_set", lambda using: rules)
    groups = services.document_groups(file)
    assert [group.pages for group in groups] == [(0, 1)]
    assert groups[0].work_id == work
    assert groups[0].instrument is not None
    assert groups[0].instrument.provenance == "cover_hint"
    assert groups[0].instrument.label == "Trombone 2"
    assert groups[0].part_labels == ("Trombone 2",)
    # The cover hint never classifies the page as a cover.
    assert groups[0].conflict is False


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

    monkeypatch.setattr(raster_review.m.OcrPageEvidence.objects, "using", lambda using: Query())
    monkeypatch.setattr(raster_review, "build_rule_set", lambda using: RuleSet("rules"))
    assert services.document_groups(file) == []
    assert len(consumed) == 8
