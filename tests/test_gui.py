import time
from unittest.mock import patch

import ai_tagger
from gui import create_interface, process_single_image


def test_process_single_image_persists_without_api_key(tmp_path):
    image_path = tmp_path / "sample.jpg"
    image_path.write_bytes(b"test")
    model_name = next(iter(ai_tagger.MODELS.keys()))

    with patch("server.load_api_config", return_value=(tmp_path / "out", ["valid-key"])), patch(
        "server.persist_tag_result"
    ) as persist_mock, patch("gui.ai_tagger.model_cache.get", return_value=(object(), object(), 512, "jpg")), patch(
        "gui.ai_tagger.extract_tags_from_image",
        return_value={"general": ["tag1"], "character": [], "rating": []},
    ):
        process_single_image(str(image_path), model_name, 0.35, 0.85, True, False, False, api_key="")

    persist_mock.assert_called_once()


def test_process_single_image_skips_persistence_for_valid_api_key(tmp_path):
    image_path = tmp_path / "sample.jpg"
    image_path.write_bytes(b"test")
    model_name = next(iter(ai_tagger.MODELS.keys()))

    with patch("server.load_api_config", return_value=(tmp_path / "out", ["valid-key"])), patch(
        "server.persist_tag_result"
    ) as persist_mock, patch("gui.ai_tagger.model_cache.get", return_value=(object(), object(), 512, "jpg")), patch(
        "gui.ai_tagger.extract_tags_from_image",
        return_value={"general": ["tag1"], "character": [], "rating": []},
    ):
        process_single_image(str(image_path), model_name, 0.35, 0.85, True, False, False, api_key="valid-key")

    persist_mock.assert_not_called()


def test_process_single_image_reports_real_processing_time(tmp_path):
    image_path = tmp_path / "sample.jpg"
    image_path.write_bytes(b"test")
    model_name = next(iter(ai_tagger.MODELS.keys()))

    def fake_extract(*args, **kwargs):
        time.sleep(0.01)
        return {"general": ["tag1"], "character": [], "rating": []}

    with patch("server.load_api_config", return_value=(tmp_path / "out", [])), patch(
        "server.persist_tag_result"
    ), patch("gui.ai_tagger.model_cache.get", return_value=(object(), object(), 512, "jpg")), patch(
        "gui.ai_tagger.extract_tags_from_image",
        side_effect=fake_extract,
    ):
        status, result = process_single_image(str(image_path), model_name, 0.35, 0.85, True, False, False, api_key="")

    assert result["processing_time_ms"] >= 1
    assert "ms" in status
