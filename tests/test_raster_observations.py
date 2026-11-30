from dataclasses import FrozenInstanceError

import pytest

from apps.archive.raster_observations import raster_observation


def evidence(**changes):
    raster = {
        "method": "owned-rgb-v1",
        "width": 10,
        "height": 20,
        "pixel_sha256": "a" * 64,
        "nonwhite_pixels": 0,
        "blank_candidate": True,
    }
    raster.update(changes)
    return {"raster": raster, "text_layer": "", "words": []}


def test_white_raster_is_only_an_immutable_hint():
    result = raster_observation(evidence())
    assert result.blank_candidate and not result.conflict
    with pytest.raises(FrozenInstanceError):
        result.blank_candidate = False


@pytest.mark.parametrize("source", ["text_layer", "words"])
def test_any_text_opposes_white_raster(source):
    data = evidence()
    data[source] = "Synthetic hidden text" if source == "text_layer" else [{"text": "x", "confidence": 0}]
    result = raster_observation(data)
    assert result.blank_candidate and result.conflict


def test_faint_nonwhite_raster_never_becomes_blank():
    assert not raster_observation(evidence(nonwhite_pixels=1, blank_candidate=False)).blank_candidate


@pytest.mark.parametrize(
    "changes",
    [
        {"width": True},
        {"height": 0},
        {"width": 30001},
        {"width": 10000, "height": 10000},
        {"nonwhite_pixels": -1},
        {"nonwhite_pixels": 201},
        {"blank_candidate": 1},
        {"blank_candidate": False},
        {"pixel_sha256": "A" * 64},
        {"pixel_sha256": "a" * 65},
        {"method": "arbitrary-renderer"},
    ],
)
def test_malformed_raster_is_not_a_hint(changes):
    assert raster_observation(evidence(**changes)) is None


@pytest.mark.parametrize("data", [None, [], {}, {"raster": []}])
def test_missing_raster_is_unknown(data):
    assert raster_observation(data) is None


@pytest.mark.parametrize("field,value", [("text_layer", None), ("words", {}), ("text_layer", 1)])
def test_malformed_text_cannot_prove_no_conflict(field, value):
    data = evidence()
    data[field] = value
    assert raster_observation(data) is None
