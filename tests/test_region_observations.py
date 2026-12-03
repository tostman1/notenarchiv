import pytest

from apps.archive.region_observations import region_boxes


def evidence():
    return {
        "profile": {"version": "page-v5"},
        "region_proposals": {
            "method": "explicit-heading-white-gutter-v1",
            "candidates": [
                {"box": box, "uncertain": True, "reason": "white_gutter_with_heading_anchors"}
                for box in [[0, 0, 0.5, 1], [0.5, 0, 1, 1]]
            ],
        },
    }


def test_region_hints_preserve_full_partition_without_identity():
    assert region_boxes(evidence()) == ((0, 0, 0.5, 1), (0.5, 0, 1, 1))


@pytest.mark.parametrize(
    "box", [[0, 0, True, 1], [0, 0, float("nan"), 1], [0, 0, 10**400, 1], [0.1, 0, 0.5, 1], [0, 0, 0.6, 1]]
)
def test_invalid_or_incomplete_partition_abstains(box):
    value = evidence()
    value["region_proposals"]["candidates"][0]["box"] = box
    assert region_boxes(value) == ()


def test_old_profile_and_approved_claims_abstain():
    value = evidence()
    value["profile"]["version"] = "page-v4"
    assert region_boxes(value) == ()
    value = evidence()
    value["region_proposals"]["candidates"][0]["uncertain"] = False
    assert region_boxes(value) == ()
